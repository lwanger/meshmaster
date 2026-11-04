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

from meshmaster.widgets import field_with_reset


def _field(text, width=64):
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

        self.move_fields = [_field("0") for _ in range(3)]
        self.move_resets = []
        move_wrapped = []
        for edit in self.move_fields:
            wrapped, button = field_with_reset(edit, "0")
            move_wrapped.append(wrapped)
            self.move_resets.append(button)

        self.rotate_axis = QComboBox()
        self.rotate_axis.addItems(["X", "Y", "Z"])
        self.rotate_axis.setCurrentText("Z")
        self.rotate_degrees = _field("0")
        self.rotate_wrapped, self.rotate_reset = field_with_reset(self.rotate_degrees, "0")

        self.scale_factor = _field("1")
        self.scale_wrapped, self.scale_reset = field_with_reset(self.scale_factor, "1")
        self.scale_uniform = QCheckBox("Uniform")
        self.scale_uniform.setChecked(True)
        self.scale_axes = [_field("1", 56) for _ in range(3)]
        self._scale_axis_wrapped = []
        self.scale_axis_resets = []
        for edit in self.scale_axes:
            wrapped, button = field_with_reset(edit, "1")
            self._scale_axis_wrapped.append(wrapped)
            self.scale_axis_resets.append(button)
        self.scale_uniform.toggled.connect(self._sync_scale_fields)

        layout = QVBoxLayout(self)
        layout.addWidget(title)
        layout.addLayout(self._move_row(move_wrapped))
        layout.addLayout(self._row("rotate", "Rotate", [self.rotate_axis, self.rotate_wrapped, QLabel("deg")]))
        layout.addLayout(self._row("scale", "Scale", [self.scale_wrapped, self.scale_uniform]))
        self._scale_axis_row = QHBoxLayout()
        self._scale_axis_row.addSpacing(60)
        self._scale_axis_labels = []
        for label, wrapped in zip("XYZ", self._scale_axis_wrapped):
            axis_label = QLabel(label)
            self._scale_axis_labels.append(axis_label)
            self._scale_axis_row.addWidget(axis_label)
            self._scale_axis_row.addWidget(wrapped)
        self._scale_axis_row.addStretch(1)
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

        self.set_mode("move")
        self._sync_scale_fields(self.scale_uniform.isChecked())
        self.update_enabled()

    def _move_row(self, wrapped):
        radio = QRadioButton("Move")
        self.mode_buttons.addButton(radio)
        self._radios["move"] = radio
        row = QHBoxLayout()
        row.addWidget(radio)
        for axis, widget in zip("XYZ", wrapped):
            row.addWidget(QLabel(axis))
            row.addWidget(widget)
        row.addStretch(1)
        return row

    def _row(self, mode, label, widgets):
        radio = QRadioButton(label)
        self.mode_buttons.addButton(radio)
        self._radios[mode] = radio
        row = QHBoxLayout()
        row.addWidget(radio)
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
        for widget in self._scale_axis_wrapped + self._scale_axis_labels:
            widget.setVisible(not uniform)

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
