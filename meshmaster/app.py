"""The MeshMaster window. All operations go through the Project; this file only shows state and forwards clicks."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QAction, QColor, QIcon, QKeySequence, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QSplitter,
    QToolButton,
    QVBoxLayout,
    QWidget,
)


def eye_icon(visible, color=QColor("#3d4450")):
    """An open eye when visible, an eye with a slash when hidden."""
    pixmap = QPixmap(18, 18)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(QPen(color, 1.6))
    painter.setBrush(Qt.NoBrush)
    painter.drawEllipse(QRectF(2, 5, 14, 8))
    if visible:
        painter.setBrush(color)
        painter.drawEllipse(QPointF(9, 9), 2.2, 2.2)
    else:
        painter.drawLine(QPointF(3, 15), QPointF(15, 3))
    painter.end()
    return QIcon(pixmap)


class ModelRow(QWidget):
    """One line of the model list: selection checkbox, name, and eye."""

    def __init__(self, name, selected, visible):
        super().__init__()
        self.check = QCheckBox()
        self.check.setChecked(selected)
        self.label = QLabel(name)
        self.eye = QToolButton()
        self.eye.setCheckable(True)
        self.eye.setAutoRaise(True)
        self.eye.setToolTip("Hide or show this model")
        self.eye.setAccessibleName(f"Show {name}")
        self.set_visible(visible)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.addWidget(self.check)
        layout.addWidget(self.label, 1)
        layout.addWidget(self.eye)

    def set_visible(self, visible):
        self.eye.setChecked(visible)
        self.eye.setIcon(eye_icon(visible))


class MainWindow(QMainWindow):
    def __init__(self, project):
        super().__init__()
        self.project = project
        self._syncing = False
        self.setWindowTitle("MeshMaster")

        self.select_all_box = QCheckBox("Models")
        self.select_all_box.setTristate(True)
        self.select_all_box.clicked.connect(self._toggle_all)

        self.all_eye = QToolButton()
        self.all_eye.setCheckable(True)
        self.all_eye.setAutoRaise(True)
        self.all_eye.setToolTip("Hide all or show all models")
        self.all_eye.setAccessibleName("Hide or show all models")
        self.all_eye.clicked.connect(self._toggle_all_visible)

        header = QHBoxLayout()
        header.addWidget(self.select_all_box, 1)
        header.addWidget(self.all_eye)

        self.model_list = QListWidget()
        self._rows = []

        side = QWidget()
        layout = QVBoxLayout(side)
        layout.addLayout(header)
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
        return [row.label.text() for row in self._rows]

    def row_checked_states(self):
        return [row.check.isChecked() for row in self._rows]

    def row_eye_open_states(self):
        return [row.eye.isChecked() for row in self._rows]

    def row_eye(self, index):
        return self._rows[index].eye

    def set_row_checked(self, index, checked):
        self._rows[index].check.setChecked(checked)

    def refresh(self):
        self._syncing = True
        try:
            self.model_list.clear()
            self._rows = []
            selected = {id(m) for m in self.project.selection}
            for model in self.project.models:
                row = ModelRow(model.name, id(model) in selected, not model.hidden)
                row.check.toggled.connect(self._on_row_toggled)
                row.eye.clicked.connect(lambda checked, m=model: self._on_row_eye(m, checked))
                item = QListWidgetItem()
                item.setSizeHint(row.sizeHint())
                self.model_list.addItem(item)
                self.model_list.setItemWidget(item, row)
                self._rows.append(row)
            self._sync_headers()
        finally:
            self._syncing = False

    def _sync_headers(self):
        selected = sum(1 for row in self._rows if row.check.isChecked())
        if selected == 0:
            state = Qt.Unchecked
        elif selected == len(self._rows):
            state = Qt.Checked
        else:
            state = Qt.PartiallyChecked
        self.select_all_box.setCheckState(state)
        any_visible = any(not m.hidden for m in self.project.models)
        self.all_eye.setChecked(any_visible)
        self.all_eye.setIcon(eye_icon(any_visible))

    def _on_row_toggled(self, _checked):
        if self._syncing:
            return
        checked = [m for m, row in zip(self.project.models, self._rows) if row.check.isChecked()]
        self.project.select(checked)
        self._sync_headers()

    def _on_row_eye(self, model, visible):
        if visible:
            self.project.show(model)
        else:
            self.project.hide(model)
        self.refresh()

    def _toggle_all_visible(self):
        any_visible = any(not m.hidden for m in self.project.models)
        for model in self.project.models:
            if any_visible:
                self.project.hide(model)
            else:
                self.project.show(model)
        self.refresh()

    def _toggle_all(self):
        if self.project.selection and len(self.project.selection) == len(self.project.models):
            self.project.select([])
        else:
            self.project.select_all()
        self.refresh()
