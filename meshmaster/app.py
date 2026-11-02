"""The MeshMaster window. All operations go through the Project; this file only shows state and forwards clicks."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QSplitter,
    QVBoxLayout,
    QWidget,
)


class MainWindow(QMainWindow):
    def __init__(self, project):
        super().__init__()
        self.project = project
        self._syncing = False
        self.setWindowTitle("MeshMaster")

        self.select_all_box = QCheckBox("Models")
        self.select_all_box.setTristate(True)
        self.select_all_box.clicked.connect(self._toggle_all)

        self.model_list = QListWidget()
        self.model_list.itemChanged.connect(self._on_item_changed)

        side = QWidget()
        layout = QVBoxLayout(side)
        layout.addWidget(self.select_all_box)
        layout.addWidget(self.model_list)
        layout.addWidget(QLabel("Click a row to select it. Ctrl-click adds to the selection."))

        viewport = QLabel("3D viewport (next slice)")
        viewport.setAlignment(Qt.AlignCenter)

        splitter = QSplitter()
        splitter.addWidget(side)
        splitter.addWidget(viewport)
        self.setCentralWidget(splitter)

        self._build_menus()
        self.refresh()

    def _build_menus(self):
        edit = self.menuBar().addMenu("Edit")
        self.undo_action = QAction("Undo", self, shortcut=QKeySequence.Undo, triggered=self._undo)
        self.redo_action = QAction("Redo", self, shortcut=QKeySequence.Redo, triggered=self._redo)
        self.select_all_action = QAction("Select all", self, shortcut="Ctrl+A", triggered=self._select_all)
        self.select_none_action = QAction("Select none", self, triggered=self._select_none)
        for action in (self.undo_action, self.redo_action, self.select_all_action, self.select_none_action):
            edit.addAction(action)
            self.addAction(action)

    def _undo(self):
        self.project.undo()
        self.refresh()

    def _redo(self):
        self.project.redo()
        self.refresh()

    def _select_all(self):
        self.project.select_all()
        self.refresh()

    def _select_none(self):
        self.project.select([])
        self.refresh()

    def model_rows(self):
        return [self.model_list.item(i).text() for i in range(self.model_list.count())]

    def row_checked_states(self):
        return [self.model_list.item(i).checkState() == Qt.Checked for i in range(self.model_list.count())]

    def set_row_checked(self, row, checked):
        self.model_list.item(row).setCheckState(Qt.Checked if checked else Qt.Unchecked)

    def refresh(self):
        self._syncing = True
        try:
            self.model_list.clear()
            selected = {id(m) for m in self.project.selection}
            for model in self.project.models:
                text = model.name + ("  (hidden)" if model.hidden else "")
                item = QListWidgetItem(text)
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Checked if id(model) in selected else Qt.Unchecked)
                self.model_list.addItem(item)
            self._sync_select_all()
        finally:
            self._syncing = False

    def _sync_select_all(self):
        count = len(self.project.selection)
        if count == 0:
            state = Qt.Unchecked
        elif count == len(self.project.models):
            state = Qt.Checked
        else:
            state = Qt.PartiallyChecked
        self.select_all_box.setCheckState(state)

    def _on_item_changed(self, item):
        if self._syncing:
            return
        checked = [
            m for i, m in enumerate(self.project.models)
            if self.model_list.item(i).checkState() == Qt.Checked
        ]
        self.project.select(checked)
        self._sync_select_all()

    def _toggle_all(self):
        if self.project.selection and len(self.project.selection) == len(self.project.models):
            self.project.select([])
        else:
            self.project.select_all()
        self.refresh()
