"""Предпросмотр отдельного архива перед безопасным копированием."""
from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QDialog, QDialogButtonBox, QLabel, QLineEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
)

from ..archive import ArchivePlan, apply_archive_plan


class ArchivePreviewDialog(QDialog):
    def __init__(self, plan: ArchivePlan, parent=None):
        super().__init__(parent)
        self.plan = plan
        self.setWindowTitle("Предпросмотр разбора архива")
        self.resize(820, 560)
        layout = QVBoxLayout(self)
        summary = QLabel(
            f"Файлов: {len(plan.items)} · к копированию: {len(plan.copies)} · "
            f"точных дублей: {len(plan.duplicates)}\\n"
            f"Исходная папка останется без изменений. Результат: {plan.destination_root}"
        )
        summary.setWordWrap(True)
        layout.addWidget(summary)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Фильтр по имени, папке, типу или дате")
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self._filter_rows)
        layout.addWidget(self.filter)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Файл из архива", "Тип", "Дата", "План"])
        self.tree.setColumnWidth(0, 300)
        self.tree.setColumnWidth(1, 120)
        self.tree.setColumnWidth(2, 95)
        for item in plan.items:
            if item.duplicate_of:
                action = f"Дубликат содержимого: {item.duplicate_of.relative_to(plan.source_root)}"
            else:
                action = f"Копировать → {item.destination.relative_to(plan.destination_root)}"
            row = QTreeWidgetItem([
                str(item.relative_source), item.kind, item.date_group, action,
            ])
            if item.duplicate_of:
                row.setForeground(3, Qt.gray)
            self.tree.addTopLevelItem(row)
        layout.addWidget(self.tree, 1)
        self.rows = [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
        self.buttons = QDialogButtonBox()
        self.apply_button = self.buttons.addButton("Применить план", QDialogButtonBox.AcceptRole)
        self.cancel_button = self.buttons.addButton("Отмена", QDialogButtonBox.RejectRole)
        self.apply_button.clicked.connect(self._apply)
        self.cancel_button.clicked.connect(self.reject)
        layout.addWidget(self.buttons)

    def _filter_rows(self, text: str) -> None:
        query = text.casefold().strip()
        for row in self.rows:
            row.setHidden(bool(query) and not any(
                query in row.text(column).casefold() for column in range(row.columnCount())
            ))

    def _apply(self) -> None:
        try:
            self.copied = apply_archive_plan(self.plan)
        except (OSError, RuntimeError) as error:
            self.findChild(QLabel).setText(f"Не удалось завершить копирование: {error}")
            return
        self.accept()
