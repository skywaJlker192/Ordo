"""Быстрый поиск файлов и конвертация через LibreOffice."""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PyQt5.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtCore import QUrl
from PyQt5.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout, QWidget,
)

from .. import paths
from ..paths import expand
from .theme import C


def office_converter() -> Optional[str]:
    """Путь к LibreOffice, который обеспечивает конвертацию документов."""
    found = shutil.which("soffice") or shutil.which("soffice.exe")
    if found:
        return found
    if __import__("sys").platform == "win32":
        for candidate in (
            Path(__import__("os").environ.get("PROGRAMFILES", "C:/Program Files"))
            / "LibreOffice/program/soffice.exe",
            Path(__import__("os").environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)"))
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
            for current, dirs, names in __import__("os").walk(self.root, followlinks=False):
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
    """Поиск подстроки в именах в выбранной папке, запуск и конвертация."""

    def __init__(self, roots: List[Path], parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("Быстрый поиск файлов")
        self.resize(820, 560)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Найди файл по части имени. Поиск начинается от двух символов."))
        scope = QHBoxLayout()
        self.roots = QComboBox()
        self._root_paths: List[Path] = []
        for root in roots:
            root = Path(root).expanduser()
            if root.is_dir() and root not in self._root_paths:
                self._root_paths.append(root)
                self.roots.addItem(str(root))
        scope.addWidget(QLabel("Искать в"))
        scope.addWidget(self.roots, 1)
        add = QPushButton("Добавить папку…")
        add.clicked.connect(self._add_root)
        scope.addWidget(add)
        layout.addLayout(scope)

        self.query = QLineEdit()
        self.query.setPlaceholderText("Например: проверка или report")
        self.query.setClearButtonEnabled(True)
        self.query.textChanged.connect(self._schedule_search)
        layout.addWidget(self.query)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Имя и расположение", "Тип", "Размер"])
        self.tree.setColumnWidth(0, 520)
        self.tree.itemDoubleClicked.connect(lambda *_: self._open_selected())
        layout.addWidget(self.tree, 1)
        self.status = QLabel("Выбери папку и введи минимум два символа.")
        layout.addWidget(self.status)

        actions = QHBoxLayout()
        self.open_button = QPushButton("Открыть")
        self.convert_button = QPushButton("Конвертировать…")
        self.open_button.clicked.connect(self._open_selected)
        self.convert_button.clicked.connect(self._convert_selected)
        self.open_button.setEnabled(False)
        self.convert_button.setEnabled(False)
        actions.addWidget(self.open_button)
        actions.addWidget(self.convert_button)
        actions.addStretch(1)
        close = QPushButton("Закрыть")
        close.clicked.connect(self.reject)
        actions.addWidget(close)
        layout.addLayout(actions)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._search)
        self.roots.currentIndexChanged.connect(self._schedule_search)
        self._workers: List[_SearchWorker] = []

    def _add_root(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Выбери папку для поиска")
        if chosen:
            root = Path(chosen)
            if root not in self._root_paths:
                self._root_paths.append(root)
                self.roots.addItem(str(root))
            self.roots.setCurrentIndex(self._root_paths.index(root))

    def _schedule_search(self, *_args) -> None:
        self._timer.start()

    def _search(self) -> None:
        query = self.query.text().strip()
        index = self.roots.currentIndex()
        self.tree.clear()
        self.open_button.setEnabled(False)
        self.convert_button.setEnabled(False)
        if len(query) < 2:
            self.status.setText("Введи минимум два символа.")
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
            item = QTreeWidgetItem([str(path), path.suffix.lower().lstrip(".") or "без типа", size_text])
            item.setData(0, Qt.UserRole, str(path))
            self.tree.addTopLevelItem(item)
        self.status.setText(
            f"Найдено: {len(paths_found)}" + (" (показаны первые 300)" if len(paths_found) >= 300 else "")
        )
        self.open_button.setEnabled(bool(paths_found))
        self.convert_button.setEnabled(bool(paths_found))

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
