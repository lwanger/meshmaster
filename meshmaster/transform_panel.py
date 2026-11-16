"""The page for the Move, Rotate and Scale tools. The tool sets the mode; the page shows only that mode's fields."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from meshmaster import theme
from meshmaster.widgets import FieldEdit, reset_button


def _field(text, width=52):
    edit = FieldEdit(text)
    edit.setFixedWidth(width)
    return edit


class TransformPanel(QWidget):
    def __init__(self, project, on_change, parent=None):
        super().__init__(parent)
        self.project = project
        self._on_change = on_change
        self.setMinimumWidth(300)

        self.title = QLabel("Transform selection")
        self.title.setStyleSheet(theme.title_style())

        self.mode_buttons = QButtonGroup(self)
        self._radios = {}
        self._mode_widgets = {"move": [], "rotate": [], "scale": []}

        self.move_fields = [_field("0") for _ in range(3)]
        self.move_reset = reset_button(self._reset_move, "Reset x, y and z to 0")

        self.rotate_axis = QComboBox()
        self.rotate_axis.addItems(["X", "Y", "Z"])
        self.rotate_axis.setCurrentText("Z")
        self.rotate_degrees = _field("0")
        self.rotate_reset = reset_button(lambda: self.rotate_degrees.setText("0"), "Reset rotation to 0")

        self.scale_factor = _field("1")
        self.scale_uniform = QCheckBox("Uniform")
        self.scale_uniform.setChecked(True)
        self.scale_axes = [_field("1", 48) for _ in range(3)]
        self.scale_reset = reset_button(self._reset_scale, "Reset scale to 1")
        self.scale_uniform.toggled.connect(self._sync_scale_fields)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.title)
        layout.addLayout(self._move_row(self.move_fields))
        layout.addLayout(self._row("rotate", "Rotate", "Turn by", [self.rotate_axis, self.rotate_degrees,
                                                                   QLabel("deg"), self.rotate_reset]))
        layout.addLayout(self._row("scale", "Scale", "Scale by", [self.scale_factor, self.scale_uniform,
                                                                  self.scale_reset]))
        self._scale_axis_row = QHBoxLayout()
        self._scale_axis_row.addSpacing(60)
        self._scale_axis_labels = []
        for label, edit in zip("XYZ", self.scale_axes):
            axis_label = QLabel(label)
            self._scale_axis_labels.append(axis_label)
            self._scale_axis_row.addWidget(axis_label)
            self._scale_axis_row.addWidget(edit)
        self._scale_axis_row.addStretch(1)
        layout.addLayout(self._scale_axis_row)

        self.transform_group = QCheckBox("Transform group")
        self.transform_group.setChecked(project.transform_groups)
        self.transform_group.toggled.connect(self._set_transform_groups)
        layout.addWidget(self.transform_group)

        self.status = QLabel("")
        self.status.setStyleSheet(theme.error_style())
        layout.addWidget(self.status)

        self.apply_button = self.primary = QPushButton("Apply")
        self.apply_button.clicked.connect(self.apply)
        layout.addWidget(self.apply_button, alignment=Qt.AlignLeft)

        self.set_mode("move")
        self.update_enabled()

    def _move_row(self, edits):
        widgets = []
        for axis, edit in zip("XYZ", edits):
            widgets += [QLabel(axis), edit]
        return self._row("move", "Move", "Move by", widgets + [self.move_reset])

    def _reset_move(self):
        for edit in self.move_fields:
            edit.setText("0")

    def _reset_scale(self):
        self.scale_factor.setText("1")
        for edit in self.scale_axes:
            edit.setText("1")

    def _row(self, mode, label, caption, widgets):
        """One mode's row: a caption and its fields. The radio button only records the mode; the tool rail
        chooses it, so it is never shown."""
        radio = QRadioButton(label)
        radio.setVisible(False)
        self.mode_buttons.addButton(radio)
        self._radios[mode] = radio
        caption = QLabel(caption)
        row = QHBoxLayout()
        row.addWidget(caption)
        for widget in widgets:
            row.addWidget(widget)
        row.addStretch(1)
        self._mode_widgets[mode] += [caption, *widgets]
        return row

    # ---- state -------------------------------------------------------------

    def mode(self):
        for mode, radio in self._radios.items():
            if radio.isChecked():
                return mode
        return None

    def set_mode(self, mode):
        self._radios[mode].setChecked(True)
        self._show_mode()

    def _show_mode(self):
        mode = self.mode()
        for each, widgets in self._mode_widgets.items():
            for widget in widgets:
                widget.setVisible(each == mode)
        self._sync_scale_fields(self.scale_uniform.isChecked())
        self.update_enabled()

    def _sync_scale_fields(self, uniform):
        for widget in self.scale_axes + self._scale_axis_labels:
            widget.setVisible(self.mode() == "scale" and not uniform)

    def _set_transform_groups(self, checked):
        self.project.transform_groups = checked

    def update_enabled(self):
        planes = bool(self.project.plane_selection)
        # Planes can be moved and rotated, not scaled.
        self._radios["scale"].setEnabled(not planes)
        can_scale = self.mode() != "scale" or not planes
        self.apply_button.setEnabled((bool(self.project.selection) or planes) and can_scale)
        self.status.setText("" if can_scale else "Planes cannot be scaled. Select models only.")

    # ---- apply -------------------------------------------------------------

    def apply(self):
        mode = self.mode()
        try:
            if mode == "move":
                x, y, z = (float(edit.text() or 0) for edit in self.move_fields)
            elif mode == "rotate":
                degrees = float(self.rotate_degrees.text() or 0)
            elif mode == "scale":
                if self.scale_uniform.isChecked():
                    factor = float(self.scale_factor.text() or 1)
                else:
                    x, y, z = (float(edit.text() or 1) for edit in self.scale_axes)
        except ValueError:
            self.status.setText("Enter numbers only.")
            return
        try:
            if mode == "move":
                self.project.translate(x=x, y=y, z=z)
            elif mode == "rotate":
                self.project.rotate(self.rotate_axis.currentText().lower(), degrees)
            elif mode == "scale":
                if self.scale_uniform.isChecked():
                    self.project.scale(factor=factor)
                else:
                    self.project.scale(x=x, y=y, z=z)
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.status.setText("")
        self._on_change()
