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
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from meshmaster import settings, theme
from meshmaster.pivot import Pivot
from meshmaster.widgets import FieldEdit, reset_button


def _field(text, width=52):
    edit = FieldEdit(text)
    edit.setFixedWidth(width)
    return edit


class TransformPanel(QWidget):
    def __init__(self, project, on_change, parent=None, pivot=None, on_pivot=None):
        super().__init__(parent)
        self.project = project
        self._on_change = on_change
        self.pivot = pivot if pivot is not None else Pivot()
        self._on_pivot = on_pivot  # called with "middle", "origin" or "picked" when the choice changes
        self.setMinimumWidth(300)

        self.title = QLabel("Transform selection")
        self.title.setStyleSheet(theme.title_style())

        self.mode_buttons = QButtonGroup(self)
        self._radios = {}
        self._mode_widgets = {"move": [], "rotate": [], "scale": []}

        self._populating = False  # True while the page fills its own number fields
        self._extent = None  # (middle, size) of the selection as last read, or None
        self._edited = {"position": set(), "size": set()}
        self.position_fields = [_field("", 60) for _ in range(3)]
        self.size_fields = [_field("", 60) for _ in range(3)]
        self.keep_proportions = QCheckBox("Keep proportions")
        self.keep_proportions.setChecked(True)
        self.move_hint = QLabel("")
        self.scale_hint = QLabel("")
        for hint in (self.move_hint, self.scale_hint):
            hint.setStyleSheet(theme.text_style())
            hint.setWordWrap(True)
        for i, edit in enumerate(self.position_fields):
            edit.textChanged.connect(lambda _t, i=i: self._number_edited("position", i))
        for i, edit in enumerate(self.size_fields):
            edit.textChanged.connect(lambda _t, i=i: self._number_edited("size", i))

        self.move_fields = [_field("0") for _ in range(3)]
        self.move_reset = reset_button(self._reset_move, "Reset x, y and z to 0")

        self.rotate_axis = QComboBox()
        self.rotate_axis.addItems(["X", "Y", "Z"])
        self.rotate_axis.setCurrentText("Z")
        self.rotate_degrees = _field("0")
        self.rotate_reset = reset_button(lambda: self.rotate_degrees.setText("0"), "Reset rotation to 0")

        self.quarter_turns = {}  # (axis, +90 or -90) -> button: a quarter turn in one click
        for axis in "xyz":
            for sign in (-90, 90):
                button = QPushButton(f"{axis.upper()} {'+' if sign > 0 else '−'}90°")
                button.setToolTip(f"Turn the selection {'+' if sign > 0 else '-'}90 degrees about the {axis.upper()} axis, "
                                  "about the pivot")
                button.clicked.connect(lambda _c=False, a=axis, d=sign: self.quarter_turn(a, d))
                self.quarter_turns[(axis, sign)] = button
        self.scale_factor = _field("1")
        self.scale_uniform = QCheckBox("Uniform")
        self.scale_uniform.setChecked(True)
        self.scale_axes = [_field("1", 48) for _ in range(3)]
        self.scale_reset = reset_button(self._reset_scale, "Reset scale to 1")
        self.scale_uniform.toggled.connect(self._sync_scale_fields)
        for edit in self.move_fields:
            edit.textChanged.connect(lambda _t: self._typed_by_factor("move"))
        for edit in [self.scale_factor, *self.scale_axes]:
            edit.textChanged.connect(lambda _t: self._typed_by_factor("scale"))
        self.scale_uniform.toggled.connect(lambda _c: self._typed_by_factor("scale"))
        self.keep_proportions.toggled.connect(lambda _c: self._typed_by_factor("scale"))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.title)
        layout.addLayout(self._numbers_row("move", "Position of the middle", self.position_fields))
        layout.addLayout(self._move_row(self.move_fields))
        layout.addWidget(self._hint("move", self.move_hint))
        layout.addLayout(self._row("rotate", "Rotate", "Turn by", [self.rotate_axis, self.rotate_degrees,
                                                                   QLabel("deg"), self.rotate_reset]))
        quarter_row = QHBoxLayout()
        for axis in "xyz":
            for sign in (-90, 90):
                quarter_row.addWidget(self._row_widget("rotate", self.quarter_turns[(axis, sign)]))
        quarter_row.addStretch(1)
        layout.addLayout(quarter_row)
        layout.addLayout(self._numbers_row("scale", "Size", self.size_fields))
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
        layout.addWidget(self._row_widget("scale", self.keep_proportions))
        layout.addWidget(self._hint("scale", self.scale_hint))

        # Around: the pivot for Rotate and Scale. One row shown in both modes.
        self.pivot_buttons = {}
        self._pivot_group = QButtonGroup(self)
        pivot_row = QHBoxLayout()
        pivot_caption = QLabel("Around")
        pivot_row.addWidget(pivot_caption)
        for kind, label in (("middle", "Middle"), ("origin", "Origin"), ("picked", "Picked point")):
            button = QRadioButton(label)
            self._pivot_group.addButton(button)
            button.clicked.connect(lambda checked=False, k=kind: self._choose_pivot(k))
            pivot_row.addWidget(button)
            self.pivot_buttons[kind] = button
        pivot_row.addStretch(1)
        self.pivot_buttons["middle"].setChecked(True)
        self.pivot_label = QLabel("")
        self.pivot_label.setWordWrap(True)
        self.pivot_label.setStyleSheet(theme.hint_style())
        # A wrapped label in a layout gets the height of one line unless it may grow to fit its text.
        self.pivot_label.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.MinimumExpanding)
        layout.addLayout(pivot_row)
        layout.addWidget(self.pivot_label)
        self._pivot_widgets = [pivot_caption, *self.pivot_buttons.values(), self.pivot_label]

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
        self.show_pivot()

    def _move_row(self, edits):
        widgets = []
        for axis, edit in zip("XYZ", edits):
            widgets += [QLabel(axis), edit]
        return self._row("move", "Move", "Move by", widgets + [self.move_reset])

    def _numbers_row(self, mode, caption, edits):
        """A row of X, Y, Z fields that show a number of the selection and can be typed over."""
        widgets = []
        for axis, edit in zip("XYZ", edits):
            widgets += [QLabel(axis), edit]
        return self._row(mode, mode.capitalize(), caption, widgets)

    def _hint(self, mode, label):
        self._mode_widgets[mode].append(label)
        return label

    def _row_widget(self, mode, widget):
        self._mode_widgets[mode].append(widget)
        return widget

    def _reset_move(self):
        for edit in self.move_fields:
            edit.setText("0")

    def _reset_scale(self):
        self.scale_factor.setText("1")
        for edit in self.scale_axes:
            edit.setText("1")

    # ---- numbers of the selection: position and size --------------------------

    def _decimals(self):
        return settings.get().length_decimals

    def _number_edited(self, kind, index):
        """The user typed in a position or size field: it now says what Apply will do."""
        if self._populating:
            return
        edited = self._edited[kind]
        keep = kind == "size" and self.keep_proportions.isChecked()
        if keep:
            edited.clear()  # one size sets all three: the last one typed wins
        edited.add(index)
        if keep:
            self._show_proportional(index)
        self._paint_edited()
        self._update_hints()

    def _show_proportional(self, index):
        """With Keep proportions, the other two sizes show what they will become."""
        if self._extent is None:
            return
        size = self._extent[1]
        try:
            factor = float(self.size_fields[index].text()) / size[index]
        except (ValueError, ZeroDivisionError):
            return
        self._populating = True
        try:
            for i, edit in enumerate(self.size_fields):
                if i != index:
                    edit.setText(f"{size[i] * factor:.{self._decimals()}f}")
        finally:
            self._populating = False

    def _typed_by_factor(self, mode):
        """Typing a Move by or Scale by value takes over from an edited position or size."""
        if self._populating:
            return
        kind = "position" if mode == "move" else "size"
        if self._edited[kind]:
            self.refresh_numbers(force=True)
        else:
            self._update_hints()

    def _paint_edited(self):
        for kind, edits in (("position", self.position_fields), ("size", self.size_fields)):
            for i, edit in enumerate(edits):
                edit.setStyleSheet(theme.edited_field_style() if i in self._edited[kind] else "")

    def refresh_numbers(self, force=False):
        """Show the selection's current middle and size. A field the user is typing in is left alone unless
        `force`; every other field takes the current number and stops being marked as edited."""
        try:
            self._extent = self.project.selection_extent()
        except ValueError:
            self._extent = None
        planes_only = bool(self.project.plane_selection) and not self.project.selection
        self._populating = True
        try:
            for kind, edits in (("position", self.position_fields), ("size", self.size_fields)):
                for i, edit in enumerate(edits):
                    if not force and edit.hasFocus():
                        continue
                    self._edited[kind].discard(i)
                    values = None
                    if self._extent is not None and not (kind == "size" and planes_only):
                        values = self._extent[0 if kind == "position" else 1]
                    edit.setText("" if values is None else f"{values[i]:.{self._decimals()}f}")
        finally:
            self._populating = False
        self._paint_edited()
        self._update_hints()

    # ---- the pivot -------------------------------------------------------------

    def quarter_turn(self, axis, degrees):
        """Turn the selection a quarter turn about an axis, about the pivot, as one undo step. The typed angle
        is not used or changed."""
        try:
            self.project.rotate(axis, degrees, about=self._about())
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.status.setText("")
        self._on_change()
        self.refresh_numbers(force=True)

    def _about(self):
        """The point to turn or scale about; None for the middle of the selection."""
        return None if self.pivot.is_middle() else self.pivot.point(self.project)

    def _choose_pivot(self, kind):
        if kind == "middle":
            self.pivot.reset()
        elif kind == "origin":
            self.pivot.set_origin()
        else:
            self.pivot.wait_for_pick()
        self.show_pivot()
        if self._on_pivot is not None:
            self._on_pivot(kind)

    def show_pivot(self):
        """Show the pivot's state: its choice checked, and what and where it is."""
        self.pivot_buttons[self.pivot.kind].setChecked(True)
        self.pivot_label.setText(self.pivot.text())
        # Reserve the wrapped text's height; the page's layout otherwise keeps the height of one line.
        width = max(self.pivot_label.width(), self.width() - 20, 200)
        self.pivot_label.setMinimumHeight(self.pivot_label.heightForWidth(width))

    def _update_hints(self):
        move = self._edited["position"]
        if move:
            parts = [f"{'xyz'[i]} = {self.position_fields[i].text() or '?'}" for i in sorted(move)]
            self.move_hint.setText("Apply moves the middle to " + ", ".join(parts))
        else:
            values = [edit.text() or "0" for edit in self.move_fields]
            self.move_hint.setText("Apply moves by " + ", ".join(f"{a} {v}" for a, v in zip("xyz", values)))
        size = self._edited["size"]
        if size:
            parts = [f"{'xyz'[i]} = {self.size_fields[i].text() or '?'}" for i in sorted(size)]
            how = ", keeping proportions" if self.keep_proportions.isChecked() else ""
            self.scale_hint.setText("Apply resizes to " + ", ".join(parts) + how)
        elif self.scale_uniform.isChecked():
            self.scale_hint.setText(f"Apply scales by {self.scale_factor.text() or '1'}")
        else:
            values = [edit.text() or "1" for edit in self.scale_axes]
            self.scale_hint.setText("Apply scales by " + ", ".join(f"{a} {v}" for a, v in zip("xyz", values)))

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
        for widget in getattr(self, "_pivot_widgets", []):
            widget.setVisible(mode in ("rotate", "scale"))
        self._sync_scale_fields(self.scale_uniform.isChecked())
        self.update_enabled()

    def _sync_scale_fields(self, uniform):
        for widget in self.scale_axes + self._scale_axis_labels:
            widget.setVisible(self.mode() == "scale" and not uniform)

    def _set_transform_groups(self, checked):
        self.project.transform_groups = checked

    def update_enabled(self):
        planes = bool(self.project.plane_selection)
        # Planes can be moved and rotated, not scaled, unless they hold photos. A locked photo stays put.
        scalable = not planes or self.project.can_scale()
        self._radios["scale"].setEnabled(scalable)
        can_scale = self.mode() != "scale" or scalable
        has_something = bool(self.project.selection or self.project.movable_planes())
        self.apply_button.setEnabled(has_something and can_scale)
        locked = planes and not has_something
        self.status.setText("The photo is locked. Unlock it in the Photo tool to change it." if locked else
                            "" if can_scale else "Planes cannot be scaled. Select models only.")
        for button in self.quarter_turns.values():
            button.setEnabled(has_something)
        for edit in self.position_fields:
            edit.setEnabled(has_something)
        for widget in [*self.size_fields, self.keep_proportions]:
            widget.setEnabled(has_something and not planes)
        self.refresh_numbers()

    # ---- apply -------------------------------------------------------------

    def apply(self):
        mode = self.mode()
        try:
            if mode == "move":
                if self._edited["position"]:
                    place = {"xyz"[i]: float(self.position_fields[i].text()) for i in self._edited["position"]}
                else:
                    x, y, z = (float(edit.text() or 0) for edit in self.move_fields)
            elif mode == "rotate":
                degrees = float(self.rotate_degrees.text() or 0)
            elif mode == "scale":
                if self._edited["size"]:
                    sizes = {"xyz"[i]: float(self.size_fields[i].text()) for i in self._edited["size"]}
                elif self.scale_uniform.isChecked():
                    factor = float(self.scale_factor.text() or 1)
                else:
                    x, y, z = (float(edit.text() or 1) for edit in self.scale_axes)
        except ValueError:
            self.status.setText("Enter numbers only.")
            return
        try:
            if mode == "move":
                if self._edited["position"]:
                    self.project.move_to(**place)
                else:
                    self.project.translate(x=x, y=y, z=z)
            elif mode == "rotate":
                self.project.rotate(self.rotate_axis.currentText().lower(), degrees, about=self._about())
            elif mode == "scale":
                if self._edited["size"]:
                    self.project.resize_to(**sizes, keep_proportions=self.keep_proportions.isChecked())
                elif self.scale_uniform.isChecked():
                    self.project.scale(factor=factor, about=self._about())
                else:
                    self.project.scale(x=x, y=y, z=z, about=self._about())
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.status.setText("")
        self._on_change()
        self.refresh_numbers(force=True)
