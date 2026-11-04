"""The Transform section of the right panel. Each radio row is one operation; one Apply runs the chosen one."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)


def _field(text="0", width=64):
    edit = QLineEdit(text)
    edit.setFixedWidth(width)
    return edit


class TransformPanel(QWidget):
    def __init__(self, project, on_change, parent=None):
        super().__init__(parent)
        self.project = project
        self._on_change = on_change
        self.setMinimumWidth(300)

        title = QLabel("Transform selection")
        title.setStyleSheet("font-weight: 600;")

        self.mode_buttons = QButtonGroup(self)
        self._radios = {}

        self.move_fields = [_field() for _ in range(3)]
        self.rotate_axis = QComboBox()
        self.rotate_axis.addItems(["X", "Y", "Z"])
        self.rotate_axis.setCurrentText("Z")
        self.rotate_degrees = _field("0")
        self.scale_factor = _field("1")
        self.scale_uniform = QCheckBox("Uniform")
        self.scale_uniform.setChecked(True)
        self.scale_axes = [_field("1", 56) for _ in range(3)]
        self.scale_uniform.toggled.connect(self._sync_scale_fields)

        layout = QVBoxLayout(self)
        layout.addWidget(title)
        layout.addLayout(self._row("move", "Move", self.move_fields, label_axes=True))
        layout.addLayout(self._row("rotate", "Rotate", [self.rotate_axis, self.rotate_degrees, QLabel("deg")]))
        layout.addLayout(self._row("scale", "Scale", [self.scale_factor, self.scale_uniform]))
        self._scale_axis_row = QHBoxLayout()
        for label, edit in zip("XYZ", self.scale_axes):
            self._scale_axis_row.addWidget(QLabel(label))
            self._scale_axis_row.addWidget(edit)
        self._scale_axis_row.addStretch(1)
        self._scale_axis_widgets = [self._scale_axis_row]
        layout.addLayout(self._scale_axis_row)

        self.transform_group = QCheckBox("Transform group")
        self.transform_group.setChecked(project.transform_groups)
        self.transform_group.toggled.connect(self._set_transform_groups)
        layout.addWidget(self.transform_group)

        self.status = QLabel("")
        self.status.setStyleSheet("color: #a03030;")
        layout.addWidget(self.status)

        self.apply_button = QPushButton("Apply")
        self.apply_button.clicked.connect(self.apply)
        layout.addWidget(self.apply_button, alignment=Qt.AlignLeft)
        layout.addStretch(1)

        self.set_mode("move")
        self._sync_scale_fields(self.scale_uniform.isChecked())
        self.update_enabled()

    def _row(self, mode, label, widgets, label_axes=False):
        radio = QRadioButton(label)
        self.mode_buttons.addButton(radio)
        self._radios[mode] = radio
        row = QHBoxLayout()
        row.addWidget(radio)
        if label_axes:
            for axis, edit in zip("XYZ", widgets):
                row.addWidget(QLabel(axis))
                row.addWidget(edit)
        else:
            for widget in widgets:
                row.addWidget(widget)
        row.addStretch(1)
        return row

    # ---- state -------------------------------------------------------------

    def mode(self):
        for mode, radio in self._radios.items():
            if radio.isChecked():
                return mode
        return None

    def set_mode(self, mode):
        self._radios[mode].setChecked(True)

    def _sync_scale_fields(self, uniform):
        for edit in self.scale_axes:
            edit.setVisible(not uniform)
        for i in range(self._scale_axis_row.count()):
            item = self._scale_axis_row.itemAt(i)
            if item.widget() is not None and item.widget() not in self.scale_axes:
                item.widget().setVisible(not uniform)

    def _set_transform_groups(self, checked):
        self.project.transform_groups = checked

    def update_enabled(self):
        self.apply_button.setEnabled(bool(self.project.selection))

    # ---- apply -------------------------------------------------------------

    def apply(self):
        try:
            mode = self.mode()
            if mode == "move":
                x, y, z = (float(edit.text() or 0) for edit in self.move_fields)
                self.project.translate(x=x, y=y, z=z)
            elif mode == "rotate":
                degrees = float(self.rotate_degrees.text() or 0)
                self.project.rotate(self.rotate_axis.currentText().lower(), degrees)
            elif mode == "scale":
                if self.scale_uniform.isChecked():
                    self.project.scale(factor=float(self.scale_factor.text() or 1))
                else:
                    x, y, z = (float(edit.text() or 1) for edit in self.scale_axes)
                    self.project.scale(x=x, y=y, z=z)
        except ValueError as error:
            self.status.setText(str(error) if "nothing" in str(error) else "Enter numbers only.")
            return
        self.status.setText("")
        self._on_change()
