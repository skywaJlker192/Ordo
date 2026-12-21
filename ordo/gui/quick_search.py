"""Быстрый поиск файлов и конвертация через LibreOffice."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PyQt5.QtCore import Qt, QThread, QTimer, QSettings, pyqtSignal
from PyQt5.QtGui import QDesktopServices, QGuiApplication
from PyQt5.QtCore import QUrl
from PyQt5.QtGui import QCursor, QColor
from PyQt5.QtWidgets import QGraphicsDropShadowEffect
from PyQt5.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from .. import paths
from ..paths import expand


def office_converter() -> Optional[str]:
    """Путь к LibreOffice, который обеспечивает конвертацию документов."""
    found = shutil.which("soffice") or shutil.which("soffice.exe")
    if found:
        return found
    if sys.platform == "win32":
        for candidate in (
            Path(os.environ.get("PROGRAMFILES", "C:/Program Files"))
            / "LibreOffice/program/soffice.exe",
            Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)"))
            / "LibreOffice/program/soffice.exe",
        ):
            if candidate.is_file():
                return str(candidate)
    return None


_FORMATS: Dict[str, Tuple[str, ...]] = {
    **{ext: ("pdf", "docx", "odt", "rtf", "txt", "html")
       for ext in ("doc", "docx", "odt", "rtf", "txt", "html", "htm")},
    **{ext: ("pdf", "xlsx", "ods", "csv")
       for ext in ("xls", "xlsx", "xlsm", "ods", "csv")},
    **{ext: ("pdf", "pptx", "odp")
       for ext in ("ppt", "pptx", "pptm", "odp")},
    **{ext: ("pdf",) for ext in ("png", "jpg", "jpeg", "bmp", "tif", "tiff")},
    "pdf": ("docx", "odt", "txt", "html"),
}


def conversion_formats(path: Path) -> Tuple[str, ...]:
    source_ext = path.suffix.lower().lstrip(".")
    return tuple(fmt for fmt in _FORMATS.get(source_ext, ()) if fmt != source_ext)


class _SearchWorker(QThread):
    results_ready = pyqtSignal(str, object)

    def __init__(self, query: str, root: Path, parent=None):
        super().__init__(parent)
        self.query, self.root = query.casefold(), root

    def run(self) -> None:
        found: List[Path] = []
        ignored = {".git", ".venv", "venv", "node_modules", "__pycache__", "$recycle.bin"}
        try:
            for current, dirs, names in os.walk(self.root, followlinks=False):
                dirs[:] = [name for name in dirs if name.casefold() not in ignored and not name.startswith(".")]
                if self.isInterruptionRequested():
                    return
                for name in names:
                    if self.isInterruptionRequested():
                        return
                    if self.query in name.casefold():
                        found.append(Path(current) / name)
                        if len(found) >= 300:
                            self.results_ready.emit(self.query, found)
                            return
        except OSError:
            pass
        self.results_ready.emit(self.query, found)


class _ConvertWorker(QThread):
    completed = pyqtSignal(bool, str)

    def __init__(self, source: Path, target_format: str, executable: str, parent=None):
        super().__init__(parent)
        self.source, self.target_format, self.executable = source, target_format, executable

    def run(self) -> None:
        with tempfile.TemporaryDirectory(prefix="ordo-convert-") as tmp:
            try:
                result = subprocess.run(
                    [self.executable, "--headless", "--convert-to", self.target_format,
                     "--outdir", tmp, str(self.source)],
                    capture_output=True, text=True, timeout=180,
                )
                converted = Path(tmp) / f"{self.source.stem}.{self.target_format}"
                if result.returncode != 0 or not converted.is_file():
                    detail = (result.stderr or result.stdout or "LibreOffice не создал выходной файл").strip()
                    self.completed.emit(False, detail[-600:])
                    return
                destination = self.source.with_suffix(f".{self.target_format}")
                index = 1
                while destination.exists():
                    destination = self.source.with_name(
                        f"{self.source.stem} ({index}).{self.target_format}"
                    )
                    index += 1
                shutil.copy2(converted, destination)
                self.completed.emit(True, str(destination))
            except (OSError, subprocess.SubprocessError) as error:
                self.completed.emit(False, str(error))


class _ConversionDialog(QDialog):
    def __init__(self, source: Path, parent=None):
        super().__init__(parent)
        self.source = source
        self.setWindowTitle("Конвертация файла")
        self.resize(520, 190)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Исходный файл: {source.name}"))
        layout.addWidget(QLabel("Новый файл будет сохранён рядом с оригиналом. Оригинал останется без изменений."))
        row = QHBoxLayout()
        row.addWidget(QLabel("Формат"))
        self.formats = QComboBox()
        self.formats.addItems(conversion_formats(source))
        row.addWidget(self.formats, 1)
        layout.addLayout(row)
        self.status = QLabel("Конвертация выполняется через LibreOffice.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.buttons = QDialogButtonBox()
        self.convert_button = self.buttons.addButton("Конвертировать", QDialogButtonBox.AcceptRole)
        self.cancel_button = self.buttons.addButton("Отмена", QDialogButtonBox.RejectRole)
        self.convert_button.clicked.connect(self._convert)
        self.cancel_button.clicked.connect(self.reject)
        layout.addWidget(self.buttons)
        self.worker: Optional[_ConvertWorker] = None

    def _convert(self) -> None:
        executable = office_converter()
        if not executable:
            QMessageBox.warning(
                self, "Нужен LibreOffice",
                "Для конвертации установи LibreOffice. Ordo не меняет оригинал и не загружает файлы в интернет.",
            )
            return
        self.convert_button.setEnabled(False)
        self.cancel_button.setEnabled(False)
        self.status.setText("Конвертирую… Это может занять некоторое время.")
        self.worker = _ConvertWorker(self.source, self.formats.currentText(), executable, self)
        self.worker.completed.connect(self._finished)
        self.worker.start()

    def _finished(self, ok: bool, message: str) -> None:
        self.status.setText(f"Готово: {message}" if ok else f"Не удалось конвертировать: {message}")
        self.convert_button.setText("Готово" if ok else "Повторить")
        self.convert_button.setEnabled(True)
        self.cancel_button.setText("Закрыть")
        self.cancel_button.setEnabled(True)
        if ok:
            self.convert_button.clicked.disconnect(self._convert)
            self.convert_button.clicked.connect(self.accept)


class QuickSearchDialog(QDialog):
    """Компактная поисковая панель поверх рабочего стола."""

    def __init__(self, roots: List[Path], parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("Быстрый поиск файлов")
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(760, 500)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(34)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 150))
        self.setGraphicsEffect(shadow)
        self.setStyleSheet("""
            QDialog { background:#191a18; color:#f3f0e9; border:1px solid #49433a;
                border-radius:16px; font-family:"Segoe UI"; font-size:13px; }
            QLabel { color:#e8e4dc; }
            QLabel#eyebrow { color:#d9975d; font-size:11px; font-weight:700; }
            QLabel#hint { color:#99968e; font-size:11px; }
            QLineEdit,QComboBox { background:#252622; color:#f5f2eb; border:1px solid #393a35;
                border-radius:9px; padding:10px 12px; }
            QLineEdit { font-size:16px; }
            QLineEdit:focus,QComboBox:focus { border:1px solid #d9975d; }
            QPushButton { background:#292a26; color:#f2eee7; border:1px solid #41413b;
                border-radius:8px; padding:8px 13px; }
            QPushButton:hover { background:#363630; border-color:#62594c; }
            QPushButton:disabled { color:#716f69; background:#232420; }
            QPushButton#primary { background:#bd8050; color:#171714; border-color:#d49461; font-weight:700; }
            QPushButton#primary:hover { background:#d0925e; }
            QPushButton#close { background:transparent; border:0; color:#aaa69d; font-size:19px; padding:2px 8px; }
            QPushButton#close:hover { color:#fff; background:#343530; }
            QTreeWidget { background:#20211e; alternate-background-color:#242520; border:1px solid #34352f;
                border-radius:10px; outline:0; padding:4px; color:#e9e6de; }
            QTreeWidget::item { height:34px; border-bottom:1px solid #2e2f2a; }
            QTreeWidget::item:selected { background:#403327; color:#fff; }
            QHeaderView::section { background:#20211e; color:#aaa69d; border:0; padding:7px; font-weight:600; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 16, 22, 18)
        layout.setSpacing(12)

        heading = QHBoxLayout()
        brand = QVBoxLayout()
        brand.setSpacing(2)
        eyebrow = QLabel("ORDO  /  БЫСТРЫЙ ПОИСК")
        eyebrow.setObjectName("eyebrow")
        brand.addWidget(eyebrow)
        subtitle = QLabel("Найди файл, открой его или подготовь копию в другом формате")
        subtitle.setObjectName("hint")
        brand.addWidget(subtitle)
        heading.addLayout(brand, 1)
        close = QPushButton("×")
        close.setObjectName("close")
        close.setFixedSize(34, 30)
        close.setToolTip("Закрыть (Esc)")
        close.clicked.connect(self.reject)
        heading.addWidget(close, 0, Qt.AlignTop)
        layout.addLayout(heading)

        self.query = QLineEdit()
        self.query.setPlaceholderText("Начни вводить имя файла…")
        self.query.setClearButtonEnabled(True)
        self.query.textChanged.connect(self._schedule_search)
        layout.addWidget(self.query)

        scope = QHBoxLayout()
        scope.setSpacing(8)
        self.roots = QComboBox()
        self._root_paths: List[Path] = []
        self._search_settings = QSettings("Ordo", "Ordo")
        saved_roots = self._search_settings.value("quick_search/extra_roots", [], type=list) or []
        self._base_root_keys = {
            os.path.normcase(os.path.abspath(str(Path(root).expanduser())))
            for root in roots
        }
        for root in [*roots, *(Path(value) for value in saved_roots)]:
            root = Path(root).expanduser()
            key = os.path.normcase(os.path.abspath(str(root)))
            if root.is_dir() and all(
                os.path.normcase(os.path.abspath(str(existing))) != key
                for existing in self._root_paths
            ):
                self._root_paths.append(root)
                self.roots.addItem(str(root))
        scope.addWidget(QLabel("ПАПКА"))
        scope.addWidget(self.roots, 1)
        add = QPushButton("Добавить папку…")
        add.clicked.connect(self._add_root)
        scope.addWidget(add)
        layout.addLayout(scope)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Имя и расположение", "Тип", "Размер"])
        self.tree.setColumnWidth(0, 470)
        self.tree.setAlternatingRowColors(True)
        self.tree.setRootIsDecorated(False)
        self.tree.setUniformRowHeights(True)
        self.tree.itemDoubleClicked.connect(lambda *_: self._open_selected())
        layout.addWidget(self.tree, 1)

        footer = QHBoxLayout()
        self.status = QLabel("Введи минимум два символа для поиска.")
        self.status.setObjectName("hint")
        footer.addWidget(self.status, 1)
        self.open_button = QPushButton("Открыть")
        self.open_button.setToolTip("Открыть выбранный файл (Enter)")
        self.convert_button = QPushButton("Конвертировать…")
        self.convert_button.setObjectName("primary")
        self.open_button.clicked.connect(self._open_selected)
        self.convert_button.clicked.connect(self._convert_selected)
        self.open_button.setEnabled(False)
        self.convert_button.setEnabled(False)
        footer.addWidget(self.open_button)
        footer.addWidget(self.convert_button)
        layout.addLayout(footer)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._search)
        self.roots.currentIndexChanged.connect(self._schedule_search)
        self._workers: List[_SearchWorker] = []

    def showEvent(self, event) -> None:
        super().showEvent(event)
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        if screen:
            area = screen.availableGeometry()
            self.move(area.x() + (area.width() - self.width()) // 2,
                      area.y() + (area.height() - self.height()) // 2)
        self.query.setFocus(Qt.ActiveWindowFocusReason)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape:
            self.reject()
            return
        if event.key() == Qt.Key_Down and self.tree.topLevelItemCount():
            self.tree.setFocus()
            if not self.tree.currentItem():
                self.tree.setCurrentItem(self.tree.topLevelItem(0))
            event.accept()
            return
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            if event.modifiers() & Qt.ControlModifier:
                self._convert_selected()
            elif self.tree.hasFocus() or self.tree.currentItem():
                self._open_selected()
            elif self.tree.topLevelItemCount():
                self.tree.setCurrentItem(self.tree.topLevelItem(0))
                self._open_selected()
            event.accept()
            return
        super().keyPressEvent(event)

    def _add_root(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Выбери папку для поиска")
        if chosen:
            root = Path(chosen)
            root_key = os.path.normcase(os.path.abspath(str(root)))
            existing_index = next(
                (i for i, existing in enumerate(self._root_paths)
                 if os.path.normcase(os.path.abspath(str(existing))) == root_key),
                None,
            )
            if existing_index is None:
                self._root_paths.append(root)
                self.roots.addItem(str(root))
                existing_index = len(self._root_paths) - 1
                self._save_extra_roots()
            self.roots.setCurrentIndex(existing_index)

    def _save_extra_roots(self) -> None:
        extra_roots = [
            str(root) for root in self._root_paths
            if os.path.normcase(os.path.abspath(str(root))) not in self._base_root_keys
            and root.is_dir()
        ]
        self._search_settings.setValue("quick_search/extra_roots", extra_roots)
        self._search_settings.sync()

    def _schedule_search(self, *_args) -> None:
        self._timer.start()

    def _search(self) -> None:
        query = self.query.text().strip()
        index = self.roots.currentIndex()
        self.tree.clear()
        self.open_button.setEnabled(False)
        self.convert_button.setEnabled(False)
        if len(query) < 2:
            self.status.setText("Введи минимум два символа для поиска.")
            return
        if index < 0:
            self.status.setText("Добавь папку для поиска.")
            return
        for worker in self._workers:
            worker.requestInterruption()
        root = self._root_paths[index]
        self.status.setText(f"Ищу в {root}…")
        worker = _SearchWorker(query, root, self)
        self._workers.append(worker)
        worker.results_ready.connect(self._show_results)
        worker.finished.connect(lambda w=worker: self._workers.remove(w) if w in self._workers else None)
        worker.start()

    def _show_results(self, query: str, paths_found: List[Path]) -> None:
        if query != self.query.text().strip().casefold():
            return
        self.tree.clear()
        for path in paths_found:
            try:
                size = path.stat().st_size
                size_text = f"{size / 1048576:.1f} МБ" if size >= 1048576 else f"{size / 1024:.0f} КБ"
            except OSError:
                size_text = "—"
            item = QTreeWidgetItem([path.name, path.suffix.lower().lstrip(".") or "без типа", size_text])
            item.setData(0, Qt.UserRole, str(path))
            item.setToolTip(0, str(path))
            item.setToolTip(1, str(path.parent))
            self.tree.addTopLevelItem(item)
        self.status.setText(f"Найдено: {len(paths_found)}" +
                            (" (показаны первые 300)" if len(paths_found) >= 300 else ""))
        self.open_button.setEnabled(bool(paths_found))
        self.convert_button.setEnabled(bool(paths_found))
        if paths_found:
            self.tree.setCurrentItem(self.tree.topLevelItem(0))

    def _selected_path(self) -> Optional[Path]:
        items = self.tree.selectedItems()
        return Path(items[0].data(0, Qt.UserRole)) if items else None

    def _open_selected(self) -> None:
        path = self._selected_path()
        if path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _convert_selected(self) -> None:
        path = self._selected_path()
        if not path:
            QMessageBox.information(self, "Выбери файл", "Сначала выбери файл в списке.")
            return
        if not conversion_formats(path):
            QMessageBox.information(self, "Формат не поддерживается",
                                    "Для этого типа пока нет настроенного набора форматов.")
            return
        dialog = _ConversionDialog(path, self)
        dialog.exec_()
