"""The dialog for managing the saved camera views of a project: rename, delete and reorder."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout


class ManageViewsDialog(QDialog):
    def __init__(self, project, parent=None):
        super().__init__(parent)
        self.project = project
        self.setWindowTitle("Saved views")
        self.setMinimumWidth(320)
        self.list = QListWidget()
        self.list.itemChanged.connect(self._item_edited)
        self.rename_button = QPushButton("Rename")
        self.delete_button = QPushButton("Delete")
        self.up_button = QPushButton("Move up")
        self.down_button = QPushButton("Move down")
        self.close_button = QPushButton("Close")
        self.rename_button.clicked.connect(lambda c=False: self.begin_rename())
        self.delete_button.clicked.connect(lambda c=False: self.delete_current())
        self.up_button.clicked.connect(lambda c=False: self.move_current(-1))
        self.down_button.clicked.connect(lambda c=False: self.move_current(1))
        self.close_button.clicked.connect(self.accept)
        buttons = QVBoxLayout()
        for button in (self.rename_button, self.delete_button, self.up_button, self.down_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        buttons.addWidget(self.close_button)
        layout = QHBoxLayout(self)
        layout.addWidget(self.list, 1)
        layout.addLayout(buttons)
        self.list.currentRowChanged.connect(lambda row: self._update_buttons())
        self.reload(0)

    def reload(self, select=None):
        """Show the project's views again, with row `select` (or the current one) chosen."""
        row = self.list.currentRow() if select is None else select
        self.list.blockSignals(True)
        self.list.clear()
        for view in self.project.views:
            item = QListWidgetItem(view.name)
            item.setFlags(item.flags() | Qt.ItemIsEditable)
            self.list.addItem(item)
        self.list.blockSignals(False)
        if self.project.views:
            self.list.setCurrentRow(max(0, min(row, len(self.project.views) - 1)))
        self._update_buttons()

    def names(self):
        return [self.list.item(i).text() for i in range(self.list.count())]

    def _update_buttons(self):
        row, count = self.list.currentRow(), self.list.count()
        self.rename_button.setEnabled(row >= 0)
        self.delete_button.setEnabled(row >= 0)
        self.up_button.setEnabled(row > 0)
        self.down_button.setEnabled(0 <= row < count - 1)

    def begin_rename(self):
        if self.list.currentItem() is not None:
            self.list.editItem(self.list.currentItem())

    def rename_row(self, row, name):
        """Give the view in row `row` a new name. An empty name changes nothing."""
        if name.strip():
            self.project.rename_view(row, name)
        self.reload(row)

    def _item_edited(self, item):
        self.rename_row(self.list.row(item), item.text())

    def delete_current(self):
        row = self.list.currentRow()
        if row >= 0:
            self.project.delete_view(row)
            self.reload(row)

    def move_current(self, step):
        row = self.list.currentRow()
        if row >= 0:
            self.project.move_view(row, row + step)
            self.reload(max(0, min(row + step, len(self.project.views) - 1)))
