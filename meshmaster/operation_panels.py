"""Add shape, Boolean and Array sections of the right panel. Each one calls the Project and nothing else."""
import threading

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

import numpy as np
from meshmaster import faces, fonts, settings, theme
from meshmaster.measure import face_item, face_middle
from meshmaster.project import Group
from meshmaster.sandbox import ScriptCancelled
from meshmaster.status import UNIT_SHORT
from meshmaster.widgets import FieldEdit, reset_button

SHAPE_KINDS = {
    "Box": ("box", ["size_x", "size_y", "size_z"]),
    "Sphere": ("sphere", ["diameter"]),
    "Cylinder": ("cylinder", ["diameter", "height"]),
    "Cone": ("cone", ["diameter", "height"]),
    "Tube": ("tube", ["outer", "inner", "height"]),
    "Torus": ("torus", ["ring", "thickness"]),
    "Capsule": ("capsule", ["diameter", "length"]),
    "Pyramid (3-sided)": ("pyramid", ["base", "height"]),
    "Pyramid (4-sided)": ("pyramid", ["base", "height"]),
    "Plane": ("plane", ["offset"]),
}

FIELD_LABELS = {
    "size_x": "X", "size_y": "Y", "size_z": "Z", "offset": "Offset",
    "diameter": "Diameter", "height": "Height",
    "base": "Base diameter",
    "outer": "Outer diameter", "inner": "Inner diameter", "ring": "Ring diameter", "thickness": "Thickness",
    "length": "Length",
    "sides": "Sides",
}

FIELD_TIPS = {
    "ring": "Across the ring, measured along the center line of the tube (the middle of the thickness)",
    "thickness": "The diameter of the tube the ring is made of",
}

# Starting values where 1 would not make a valid shape (an inner diameter must be smaller than the outer one).
FIELD_DEFAULTS = {"outer": "2", "inner": "1", "ring": "3", "thickness": "1", "length": "2"}

# Shapes with round parts, which get a Sides field.
ROUND_KINDS = ("Sphere", "Cylinder", "Cone", "Tube", "Torus", "Capsule")


def _number(edit, default=None):
    text = edit.text().strip()
    if not text:
        if default is None:
            raise ValueError("Enter a number in every field.")
        return default
    try:
        return float(text)
    except ValueError:
        raise ValueError("Enter numbers only.") from None


class _Panel(QWidget):
    """A tool's settings. `primary` is the one button that does the tool's job; the window places it at the
    top of the tool's page, beside Cancel."""

    primary = None

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.title = QLabel(title)
        self.title.setStyleSheet(theme.title_style())
        self.status = QLabel("")
        self.status.setStyleSheet(theme.error_style())
        self.status.setWordWrap(True)
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(0, 0, 0, 0)
        self.layout_.addWidget(self.title)

    def _show_error(self, error):
        self.status.setText(str(error))


AXIS_PLANES = ("XY", "XZ", "YZ")
PARALLEL = "Parallel to the selected face or plane"


def _same_pick(a, b):
    """Whether two picked faces or planes are the same one (faces compare by value, planes by identity)."""
    if a is None or b is None:
        return False
    return a == b if type(a) is type(b) and not hasattr(a, "normal") else a is b


class ShapePanel(_Panel):
    def __init__(self, project, on_change, parent=None, on_plane_added=None, kinds=None):
        super().__init__("Add shape", parent)
        self.project = project
        self._on_change = on_change
        self._on_plane_added = on_plane_added or on_change

        self.kind = QComboBox()
        self.kind.addItems(list(SHAPE_KINDS) if kinds is None else list(kinds))
        self.plane_kind = QComboBox()
        self.plane_kind.addItems([*AXIS_PLANES, PARALLEL])
        self.plane_label = QLabel("Plane")
        self.offset_unit = QLabel("")
        self._last_axis = "XY"  # the axis plane chosen last, to go back to when Parallel no longer applies
        self._suggested_for = None  # the face or plane Parallel was last suggested for
        self.plane_kind.currentTextChanged.connect(self._plane_kind_changed)
        self._hint = QLabel("")  # what the Plane kind will do with the current selection
        self._hint.setWordWrap(True)
        self._hint.setStyleSheet(theme.hint_style())
        self.uniform = QCheckBox("Uniform")
        self.uniform.setChecked(True)

        self.fields = {}
        self.labels = {}
        for key in FIELD_LABELS:
            self.labels[key] = QLabel(FIELD_LABELS[key])
            self.labels[key].setToolTip(FIELD_TIPS.get(key, ""))
            self.fields[key] = FieldEdit(self._default_text(key))
            self.fields[key].setFixedWidth(52)
        self.size_reset = reset_button(self._reset_sizes, "Reset the sizes to 1")

        self.button = self.primary = QPushButton("Add plane" if kinds == ["Plane"] else "Add")
        self.button.clicked.connect(self.add)

        kind_row = QHBoxLayout()
        self.kind_label = QLabel("Kind")
        kind_row.addWidget(self.kind_label)
        kind_row.addWidget(self.kind, 1)
        self.layout_.addLayout(kind_row)
        plane_row = QHBoxLayout()
        plane_row.addWidget(self.plane_label)
        plane_row.addWidget(self.plane_kind, 1)
        self.layout_.addLayout(plane_row)
        only_one = self.kind.count() == 1
        self.kind_label.setVisible(not only_one)
        self.kind.setVisible(not only_one)
        self.layout_.addWidget(self.uniform)
        # All the sizes for the chosen shape share one row, with one reset button for them.
        size_row = QHBoxLayout()
        for key in FIELD_LABELS:
            if key == "sides":
                continue
            size_row.addWidget(self.labels[key])
            size_row.addWidget(self.fields[key])
            if key == "offset":
                size_row.addWidget(self.offset_unit)
        size_row.addWidget(self.size_reset)
        size_row.addStretch(1)
        self.layout_.addLayout(size_row)
        sides_row = QHBoxLayout()
        sides_row.addWidget(self.labels["sides"])
        sides_row.addWidget(self.fields["sides"])
        sides_row.addStretch(1)
        self.layout_.addLayout(sides_row)
        self.layout_.addWidget(self._hint)
        self.layout_.addWidget(self.status)
        self.layout_.addWidget(self.button, alignment=Qt.AlignLeft)

        self.kind.currentTextChanged.connect(self._sync)
        self.uniform.toggled.connect(self._sync)
        self._sync()

    @staticmethod
    def _default_text(key):
        if key == "sides":
            return str(settings.get().shape_segments)
        return FIELD_DEFAULTS.get(key, "1")

    def _reset_sizes(self):
        for key, edit in self.fields.items():
            edit.setText(self._default_text(key))

    def _sync(self):
        keys = list(SHAPE_KINDS[self.kind.currentText()][1])
        if self.kind.currentText() in ROUND_KINDS:
            keys.append("sides")  # for this shape only; the Preferences setting is the starting value
        is_box = self.kind.currentText() == "Box"
        self.uniform.setVisible(is_box)
        for key in FIELD_LABELS:
            shown = key in keys
            if key in ("size_y", "size_z") and is_box and self.uniform.isChecked():
                shown = False
            self.fields[key].setVisible(shown)
            self.labels[key].setVisible(shown)
        self.update_enabled()

    def update_enabled(self):
        """For a plane: XY, XZ or YZ at the offset, or parallel to the one selected face or plane, offset along
        its normal. Selecting one face or plane suggests Parallel; the choice can always be changed."""
        is_plane = self.kind.currentText() == "Plane"
        self.plane_label.setVisible(is_plane)
        self.plane_kind.setVisible(is_plane)
        self.offset_unit.setText(UNIT_SHORT.get(self.project.unit, ""))
        self.offset_unit.setVisible(is_plane)
        if not is_plane:
            self._hint.setText("")
            self.button.setEnabled(True)
            return
        picked = [*self.project.face_selection, *self.project.plane_selection]
        self.plane_kind.model().item(len(AXIS_PLANES)).setEnabled(len(picked) == 1)
        one = picked[0] if len(picked) == 1 else None
        newly_picked = one is not None and not _same_pick(one, self._suggested_for)
        self._suggested_for = one  # first, as changing the choice below runs this again
        if newly_picked:
            self.plane_kind.setCurrentText(PARALLEL)  # a newly picked face or plane: suggest a plane on it
        elif not picked and self.plane_kind.currentText() not in AXIS_PLANES:
            self.plane_kind.setCurrentText(self._last_axis)
        parallel = self.plane_kind.currentText() == PARALLEL
        self.button.setEnabled(not parallel or len(picked) == 1)
        if self.plane_kind.currentText() in AXIS_PLANES:
            across = {"XY": "z", "XZ": "y", "YZ": "x"}[self.plane_kind.currentText()]
            self._hint.setText(f"An {self.plane_kind.currentText()} plane at {across} = the offset.")
        elif len(picked) == 1:
            self._hint.setText("A plane parallel to the selected face or plane, the offset away along its normal.")
        else:
            self._hint.setText("Select just one face or one plane, or choose XY, XZ or YZ.")

    def _plane_kind_changed(self, text):
        if text in AXIS_PLANES:
            self._last_axis = text
        if self.kind.currentText() == "Plane":
            self.update_enabled()

    def hint_text(self):
        return self._hint.text()

    def show_message(self, text):
        self._hint.setText(text)

    def _add_plane(self, offset):
        faces = len(self.project.face_selection)
        planes = len(self.project.plane_selection)
        if self.plane_kind.currentText() != PARALLEL:
            axis = {"XY": "z", "XZ": "y", "YZ": "x"}[self.plane_kind.currentText()]
            self.project.add_plane(axis, offset)
        elif faces + planes != 1:
            raise ValueError("Select just one face or one plane.")
        elif faces:
            self.project.add_plane_on_face(offset=offset)
        else:
            self.project.add_plane_parallel(offset=offset)
        self.status.setText("")
        self._on_plane_added()

    def add(self):
        kind = self.kind.currentText()
        builder, keys = SHAPE_KINDS[kind]
        try:
            if kind == "Box":
                x = _number(self.fields["size_x"])
                if self.uniform.isChecked():
                    size = (x, x, x)
                else:
                    size = (x, _number(self.fields["size_y"]), _number(self.fields["size_z"]))
                self.project.add_shape("box", size=size)
            elif kind in ROUND_KINDS:
                sizes = {key: _number(self.fields[key]) for key in keys}
                sizes = {{"outer": "outer_diameter", "inner": "inner_diameter",
                          "ring": "ring_diameter"}.get(key, key): value for key, value in sizes.items()}
                sides = _number(self.fields["sides"])
                if sides != int(sides):
                    raise ValueError("Sides must be a whole number.")
                self.project.add_shape(builder, segments=int(sides), **sizes)
            elif kind.startswith("Pyramid"):
                sides = 3 if "3-sided" in kind else 4
                self.project.add_shape("pyramid", sides=sides, base=_number(self.fields["base"]),
                                       height=_number(self.fields["height"]))
            elif kind == "Plane":
                self._add_plane(_number(self.fields["offset"]))
                return
            else:
                raise ValueError(f"Unknown shape kind: {kind}")
        except ValueError as error:
            self._show_error(error)
            return
        self.status.setText("")
        self._on_change()


class BooleanPanel(_Panel):
    OPERATIONS = [("Union", "union"), ("Intersection", "intersection"), ("Subtract", "difference")]

    def __init__(self, project, on_change, parent=None, run=None):
        super().__init__("Boolean", parent)
        self.project = project
        self._on_change = on_change
        # The window passes a runner that does the boolean in the background; by default it runs here.
        self._run = run if run is not None else self._run_here
        self.operation_buttons = QButtonGroup(self)
        self._radios = {}
        for label, value in self.OPERATIONS:
            radio = QRadioButton(label)
            self.operation_buttons.addButton(radio)
            self._radios[value] = radio
            self.layout_.addWidget(radio)
        self._radios["union"].setChecked(True)

        self.base_label = QLabel("Base (kept)")
        self.base_combo = QComboBox()
        self.base_combo.setMinimumWidth(140)
        base_row = QHBoxLayout()
        base_row.addWidget(self.base_label)
        base_row.addWidget(self.base_combo, 1)
        self.layout_.addLayout(base_row)

        self.rule_label = QLabel("")
        self.rule_label.setWordWrap(True)
        self.layout_.addWidget(self.rule_label)

        # Which selected model's color and opacity the result takes. Until one is picked it follows the default:
        # the base of a subtraction (the piece kept), otherwise the first selected model.
        self.color_label = QLabel("Color from")
        self.color_combo = QComboBox()
        self.color_combo.setMinimumWidth(140)
        self.color_combo.setToolTip("The result takes the color and opacity of this model")
        self._color_picked = None  # the model the person picked in the list; None: follow the default
        self.color_combo.activated.connect(lambda index: setattr(self, "_color_picked", self.color_combo.itemData(index)))
        color_row = QHBoxLayout()
        color_row.addWidget(self.color_label)
        color_row.addWidget(self.color_combo, 1)
        self.layout_.addLayout(color_row)

        self.keep_originals = QCheckBox("Keep originals")
        self.layout_.addWidget(self.keep_originals)
        self.layout_.addWidget(self.status)
        self.apply_button = self.primary = QPushButton("Union")
        self.apply_button.clicked.connect(self.apply)
        self.layout_.addWidget(self.apply_button, alignment=Qt.AlignLeft)

        for radio in self._radios.values():
            radio.toggled.connect(self._on_operation_toggled)
        self.base_combo.currentIndexChanged.connect(self._on_base_changed)
        self.update_enabled()

    # ---- state -------------------------------------------------------------

    def operation(self):
        return next(value for value, radio in self._radios.items() if radio.isChecked())

    def set_operation(self, value):
        self._radios[value].setChecked(True)

    def base_model(self):
        return self.base_combo.currentData()

    def set_base(self, model):
        index = next(i for i in range(self.base_combo.count()) if self.base_combo.itemData(i) is model)
        self.base_combo.setCurrentIndex(index)

    def rule_text(self):
        return self.rule_label.text()

    def color_model(self):
        """The selected model the result takes its color from."""
        return self.color_combo.currentData()

    def set_color_model(self, model):
        """Pick the model the result takes its color from, as choosing it in the list does."""
        index = next(i for i in range(self.color_combo.count()) if self.color_combo.itemData(i) is model)
        self._color_picked = model
        self.color_combo.setCurrentIndex(index)

    def _default_color_model(self):
        selection = list(self.project.selection)
        if not selection:
            return None
        kept = self.subtract_roles()[1]  # empty unless Subtract is chosen with two or more models
        return kept[0] if kept else selection[0]

    def _fill_color_choices(self):
        """Each selected model, with the one picked chosen, or else the default (which follows the base)."""
        selection = list(self.project.selection)
        if not any(self._color_picked is m for m in selection):
            self._color_picked = None  # the picked model left the selection: back to the default
        chosen = self._color_picked or self._default_color_model()
        self.color_combo.blockSignals(True)
        self.color_combo.clear()
        for model in selection:
            self.color_combo.addItem(model.name, model)
            if model is chosen:
                self.color_combo.setCurrentIndex(self.color_combo.count() - 1)
        self.color_combo.blockSignals(False)

    def subtract_roles(self):
        """(base, kept, cut) for the Subtract setup on screen, or (None, [], []) when Subtract is not chosen."""
        selection = list(self.project.selection)
        if self.operation() != "difference" or len(selection) < 2:
            return None, [], []
        base = self.base_model() or selection[0]
        kept = list(base.members) if isinstance(base, Group) else [base]
        cut = [m for m in selection if not any(m is k for k in kept)]
        return base, kept, cut

    def _on_operation_toggled(self, checked):
        if checked:
            self._sync()
            self._on_change()

    def _on_base_changed(self, *_):
        self._sync()
        self._on_change()

    def _base_choices(self):
        """Fully selected groups first, then selected models that are not inside one of those groups."""
        selected = list(self.project.selection)
        chosen = []
        covered = set()
        for group in self.project.groups:
            members = group.members
            if members and all(any(m is s for s in selected) for m in members):
                chosen.append((f"{group.name} (group)", group))
                covered.update(id(m) for m in members)
        for model in selected:
            if id(model) not in covered:
                chosen.append((model.name, model))
        return chosen

    def update_enabled(self):
        selection = list(self.project.selection)
        self.apply_button.setEnabled(len(selection) >= 2)
        previous = self.base_model()
        self.base_combo.blockSignals(True)
        self.base_combo.clear()
        for label, item in self._base_choices():
            self.base_combo.addItem(label, item)
        if previous is not None:
            for i in range(self.base_combo.count()):
                if self.base_combo.itemData(i) is previous:
                    self.base_combo.setCurrentIndex(i)
        self.base_combo.blockSignals(False)
        self._sync()

    def _names_of(self, models):
        """Names for a set of models, with a group named by its group name when all its members are in the set."""
        names = []
        covered = set()
        for group in self.project.groups:
            members = group.members
            if members and all(any(m is x for x in models) for m in members):
                names.append(group.name)
                covered.update(id(m) for m in members)
        names += [m.name for m in models if id(m) not in covered]
        return names

    def _sync(self, *_):
        selection = list(self.project.selection)
        is_difference = self.operation() == "difference"
        self.apply_button.setText({"union": "Union", "intersection": "Intersect", "difference": "Subtract"}[
            self.operation()])
        self.base_label.setVisible(is_difference)
        self.base_combo.setVisible(is_difference)
        self._fill_color_choices()
        if len(selection) < 2:
            self.rule_label.setText("Select two or more models.")
            return
        names = [m.name for m in selection]
        if is_difference:
            base, _, cut = self.subtract_roles()
            base_label = base.name
            others = self._names_of(cut)
            if not others:
                self.rule_label.setText(f"Result: {base_label} (nothing to subtract).")
            else:
                self.rule_label.setText(f"Result: {base_label} minus {', '.join(others)}.")
        elif self.operation() == "union":
            self.rule_label.setText(f"Result: {', '.join(names)} combined.")
        else:
            self.rule_label.setText(f"Result: the part where {', '.join(names)} all overlap.")

    # ---- apply -------------------------------------------------------------

    def _run_here(self, operation, keep_originals, base, on_error, color_from=None):
        try:
            self.project.boolean(operation, keep_originals=keep_originals, base=base, color_from=color_from)
        except ValueError as error:
            on_error(error)
            return
        self.status.setText("")
        self._on_change()

    def apply(self):
        try:
            operation = self.operation()
            base = self.base_model() if operation == "difference" else None
        except ValueError as error:
            self._show_error(error)
            return
        self._run(operation, keep_originals=self.keep_originals.isChecked(), base=base,
                  on_error=self._show_error, color_from=self.color_model())


class SplitPanel(_Panel):
    """Cut the selected models in two with the one selected plane. Each model must be closed; the halves are selected."""

    def __init__(self, project, on_change, parent=None):
        super().__init__("Split", parent)
        self.project = project
        self._on_change = on_change
        self.keep = QComboBox()
        self.keep.addItems(["Both pieces", "Above the plane", "Below the plane"])
        keep_row = QHBoxLayout()
        keep_row.addWidget(QLabel("Keep"))
        keep_row.addWidget(self.keep, 1)
        self.layout_.addLayout(keep_row)
        self.keep.currentIndexChanged.connect(lambda _: self.update_enabled())
        self.joints = QComboBox()
        self.joints.addItems(["None", "Round pegs", "Dovetail"])
        self.joints.setToolTip("Joints make the two pieces line up when put back together: round pegs with matching "
                               "holes, or a dovetail that slides together.")
        joints_row = QHBoxLayout()
        self._joints_label = QLabel("Joints")
        joints_row.addWidget(self._joints_label)
        joints_row.addWidget(self.joints, 1)
        self.layout_.addLayout(joints_row)
        self.joints.currentIndexChanged.connect(lambda _: self.update_enabled())
        self.count = FieldEdit("2")
        self.dovetails = FieldEdit("1")
        self.diameter = FieldEdit("")
        self.length = FieldEdit("")
        self.width = FieldEdit("")
        self.depth = FieldEdit("")
        self.clearance = FieldEdit("")
        self._joint_labels = {}
        self._joint_rows = {"pegs": [], "dovetail": [], "both": []}
        for kind, name, edit, blank in (
                ("pegs", "Pegs", self.count, ""), ("pegs", "Peg diameter", self.diameter, "automatic"),
                ("pegs", "Peg length", self.length, "automatic"), ("dovetail", "Dovetails", self.dovetails, "1"),
                ("dovetail", "Dovetail width", self.width, "automatic"),
                ("dovetail", "Dovetail depth", self.depth, "automatic"), ("both", "Clearance", self.clearance, "0.2 mm")):
            edit.setPlaceholderText(blank)
            edit.setFixedWidth(80)
            row = QHBoxLayout()
            label = self._joint_labels[name] = QLabel(name)
            row.addWidget(label)
            row.addWidget(edit)
            row.addStretch(1)
            box = QWidget()
            row.setContentsMargins(0, 0, 0, 0)
            box.setLayout(row)
            self.layout_.addWidget(box)
            self._joint_rows[kind].append(box)
        self._hint = QLabel("")
        self._hint.setWordWrap(True)
        self._hint.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self._hint)
        self.layout_.addWidget(self.status)
        self.button = self.primary = QPushButton("Split")
        self.button.clicked.connect(self.apply)
        self.layout_.addWidget(self.button, alignment=Qt.AlignLeft)

    def joints_choice(self):
        """The joints chosen as Project.split takes them, or None. A blank field is chosen from the cut."""
        if self.keep.currentIndex() != 0 or self.joints.currentIndex() == 0:
            return None
        unit = UNIT_SHORT.get(self.project.unit, self.project.unit)

        def value(edit, name):
            number = _number(edit, 0.0)
            if number < 0 or (number == 0 and edit.text().strip()):
                raise ValueError(f"{name} must be more than zero ({unit}).")
            return number or None

        clearance = _number(self.clearance, -1.0)
        if self.clearance.text().strip() and clearance < 0:
            raise ValueError("The clearance cannot be negative.")
        chosen = {"clearance": clearance if clearance >= 0 else None}
        if self.joints.currentIndex() == 1:
            count = _number(self.count, 2.0)
            if count < 1 or count != int(count):
                raise ValueError("Pegs must be a whole number, at least 1.")
            return {"kind": "pegs", "count": int(count), "diameter": value(self.diameter, "The peg diameter"),
                    "length": value(self.length, "The peg length"), **chosen}
        dovetails = _number(self.dovetails, 1.0)
        if dovetails < 1 or dovetails != int(dovetails):
            raise ValueError("Dovetails must be a whole number, at least 1.")
        return {"kind": "dovetail", "count": int(dovetails), "width": value(self.width, "The dovetail width"),
                "depth": value(self.depth, "The dovetail depth"), **chosen}

    def _sync_joint_fields(self):
        both = self.keep.currentIndex() == 0
        unit = UNIT_SHORT.get(self.project.unit, self.project.unit)
        kind = {1: "pegs", 2: "dovetail"}.get(self.joints.currentIndex())
        self.joints.setVisible(both)
        self._joints_label.setVisible(both)
        for name, boxes in self._joint_rows.items():
            for box in boxes:
                box.setVisible(both and kind is not None and name in (kind, "both"))
        for name, label in self._joint_labels.items():
            label.setText(name if name in ("Pegs", "Dovetails") else f"{name} ({unit})")

    def update_enabled(self):
        models = len(self.project.selection)
        planes = len(self.project.plane_selection)
        self._sync_joint_fields()
        self.button.setEnabled(models >= 1 and planes == 1)
        if planes != 1:
            self._hint.setText("Select one plane and one or more models. Ctrl-click adds to the selection.")
        elif models == 0:
            self._hint.setText("Select one or more models to cut with the plane.")
        elif self.keep.currentIndex() == 0 and self.joints.currentIndex() == 1:
            self._hint.setText("Pegs stand on the cut of the piece above the plane and fit holes in the piece below. "
                               "Leave a field empty to choose it from the size of the cut. "
                               "Clearance is the room left around each peg.")
        elif self.keep.currentIndex() == 0 and self.joints.currentIndex() == 2:
            self._hint.setText("A dovetail tab on the piece above the plane slides into a slot in the piece below, "
                               "along the longest direction of the cut. Several dovetails are spread evenly across "
                               "the cut. Leave a field empty to choose it from the size of the cut.")
        elif self.keep.currentIndex() == 0:
            self._hint.setText("Cuts each selected model in two along the plane. Each model must be closed.")
        else:
            name = self.project.plane_selection[0].name
            side = "above" if self.keep.currentIndex() == 1 else "below"
            self._hint.setText(f"Keeps only the part {side} {name}; the other part is thrown away. "
                               f"Above is the side {name}'s normal points to. Each model must be closed.")

    def apply(self):
        keep = ("both", "above", "below")[self.keep.currentIndex()]
        try:
            self.project.split(self.project.plane_selection[0], keep=keep, joints=self.joints_choice())
            skipped = self.project.last_skipped
        except ValueError as error:
            self._show_error(error)
            return
        self.status.setText(f"Not cut by the plane, so left as they are: {', '.join(skipped)}" if skipped else "")
        self._on_change()


class MirrorPanel(_Panel):
    """Mirror the selected models across the one selected plane. The originals stay; the copies are selected."""

    def __init__(self, project, on_change, parent=None):
        super().__init__("Mirror", parent)
        self.project = project
        self._on_change = on_change
        self._hint = QLabel("")
        self._hint.setWordWrap(True)
        self._hint.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self._hint)
        self.layout_.addWidget(self.status)
        self.button = self.primary = QPushButton("Mirror")
        self.button.clicked.connect(self.apply)
        self.layout_.addWidget(self.button, alignment=Qt.AlignLeft)

    def update_enabled(self):
        models = len(self.project.selection)
        planes = len(self.project.plane_selection)
        self.button.setEnabled(models >= 1 and planes == 1)
        if planes != 1:
            self._hint.setText("Select one plane and one or more models. Ctrl-click adds to the selection.")
        elif models == 0:
            self._hint.setText("Select one or more models to mirror across the plane.")
        else:
            self._hint.setText("Adds a mirrored copy of each selected model across the selected plane.")

    def apply(self):
        try:
            self.project.mirror(plane=self.project.plane_selection[0])
        except ValueError as error:
            self._show_error(error)
            return
        self.status.setText("")
        self._on_change()


GRID_HINT = ("Count is how many copies along each axis, including the original. "
             "Gap is the space between neighboring copies, in the project unit. "
             "A gap of 0 means the copies touch.")


class ArrayPanel(_Panel):
    """Copies of the selected models: in a grid, or turned around an axis (with an optional rise, for a helix)."""

    def __init__(self, project, on_change, parent=None):
        super().__init__("Array", parent)
        self.project = project
        self._on_change = on_change
        self.mode = QComboBox()
        self.mode.addItems(["Grid", "Around an axis"])
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Mode"))
        mode_row.addWidget(self.mode, 1)
        self.layout_.addLayout(mode_row)

        self.count = [FieldEdit("1") for _ in range(3)]
        self.gap = [FieldEdit("0") for _ in range(3)]
        self.gap_label = QLabel("Gap")  # shows the project unit; see update_enabled
        self._grid_rows = []
        for label, edits, default in (("Count", self.count, "1"), ("Gap", self.gap, "0")):
            row = QHBoxLayout()
            row.addWidget(QLabel(label) if label == "Count" else self.gap_label)
            for axis, edit in zip("XYZ", edits):
                edit.setFixedWidth(48)
                row.addWidget(QLabel(axis))
                row.addWidget(edit)
            reset = reset_button(lambda edits=edits, default=default: [e.setText(default) for e in edits],
                                 f"Reset {label.split(' ')[0].lower()} to {default}")
            row.addWidget(reset)
            if label == "Count":
                self.count_reset = reset
            else:
                self.gap_reset = reset
            row.addStretch(1)
            self._grid_rows.append(self._boxed(row))

        # Around an axis
        self.axis = QComboBox()
        self.axis.addItems(["X", "Y", "Z"])
        self.axis.setCurrentText("Z")
        self.axis_through = QComboBox()
        self.axis_through.addItems(["Middle of the selection", "Origin"])
        self.around_count = FieldEdit("6")
        self.angle = FieldEdit("360")
        self.radius = FieldEdit("0")
        self.rise = FieldEdit("0")
        self.radius_label = QLabel("Distance from the axis")
        self.rise_label = QLabel("Rise per copy")
        self._around_rows = []
        for label, widget in (("Axis", self.axis), ("Axis through", self.axis_through),
                              ("Count (with the original)", self.around_count), ("Total angle (degrees)", self.angle),
                              (None, self.radius), (None, self.rise)):
            row = QHBoxLayout()
            row.addWidget(QLabel(label) if label else (self.radius_label if widget is self.radius
                                                       else self.rise_label))
            if isinstance(widget, FieldEdit):
                widget.setFixedWidth(60)
                row.addWidget(widget)
                row.addStretch(1)
            else:
                row.addWidget(widget, 1)
            self._around_rows.append(self._boxed(row))

        self.in_group = QCheckBox("Put the result in a new group")
        self.in_group.setChecked(settings.get().array_in_group)  # remembered from the last time
        self.in_group.toggled.connect(lambda on: settings.update(array_in_group=bool(on)))
        self.layout_.addWidget(self.in_group)
        self._hint = QLabel("")
        self._hint.setWordWrap(True)
        self._hint.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self._hint)
        self.layout_.addWidget(self.status)
        self.apply_button = self.primary = QPushButton("Make array")
        self.apply_button.clicked.connect(self.apply)
        self.layout_.addWidget(self.apply_button, alignment=Qt.AlignLeft)
        self.on_preview = None  # the window redraws the preview of the copies when the values change
        self.preview_paused = False  # just made an array: no preview until a value changes
        self.mode.currentIndexChanged.connect(lambda _: (self.update_enabled(), self._values_changed()))
        for edit in (self.around_count, self.angle, self.radius, self.rise):
            edit.textChanged.connect(lambda _: self._sync_hint())
        for edit in (self.around_count, self.angle, self.radius, self.rise, *self.count, *self.gap):
            edit.textChanged.connect(lambda _: self._values_changed())
        for box in (self.axis, self.axis_through):
            box.currentIndexChanged.connect(lambda _: self._values_changed())
        self.update_enabled()

    def _values_changed(self):
        self.preview_paused = False
        if self.on_preview is not None:
            self.on_preview()

    def layout(self):
        """Where the copies would go with the values typed (see Project.array_layout and array_around_layout),
        or None when nothing is selected or a value is not usable."""
        if not self.project.selection:
            return None
        try:
            if self._around():
                return self.project.array_around_layout(
                    axis=self.axis.currentText().lower(), count=int(_number(self.around_count)),
                    angle=_number(self.angle, 360.0), radius=_number(self.radius, 0.0), rise=_number(self.rise, 0.0),
                    about="middle" if self.axis_through.currentIndex() == 0 else "origin")
            return self.project.array_layout(count=tuple(int(_number(edit)) for edit in self.count),
                                             gap=tuple(_number(edit) for edit in self.gap))
        except ValueError:
            return None

    def _boxed(self, row):
        box = QWidget()
        row.setContentsMargins(0, 0, 0, 0)
        box.setLayout(row)
        self.layout_.addWidget(box)
        return box

    def _around(self):
        return self.mode.currentIndex() == 1

    def hint_text(self):
        return self._hint.text()

    def _sync_hint(self):
        if not self._around():
            self._hint.setText(GRID_HINT)
            return
        try:
            count = int(_number(self.around_count))
            angle = _number(self.angle, 360.0)
            rise = _number(self.rise, 0.0)
        except ValueError:
            self._hint.setText("Count is the total number of models around the axis, including the original.")
            return
        if count < 2:
            self._hint.setText("Count must be at least 2: the original and one copy.")
            return
        unit = UNIT_SHORT.get(self.project.unit, self.project.unit)
        step = angle / count if abs(abs(angle) - 360) < 1e-9 else angle / (count - 1)
        text = f"Makes {count - 1} new model{'s' if count > 2 else ''}, {step:g}\u00b0 apart"
        if rise:
            text += f", rising {rise:g} {unit} each"
        self._hint.setText(text + ". Count includes the original.")

    def update_enabled(self):
        around = self._around()
        for box in self._grid_rows:
            box.setVisible(not around)
        for box in self._around_rows:
            box.setVisible(around)
        self.apply_button.setEnabled(bool(self.project.selection))
        unit = UNIT_SHORT.get(self.project.unit, self.project.unit)
        self.gap_label.setText(f"Gap ({unit})")
        self.radius_label.setText(f"Distance from the axis ({unit}; 0 keeps them where they are)")
        self.rise_label.setText(f"Rise per copy ({unit})")
        self._sync_hint()

    def apply(self):
        try:
            if self._around():
                self.project.array_around(
                    axis=self.axis.currentText().lower(), count=int(_number(self.around_count)),
                    angle=_number(self.angle, 360.0), radius=_number(self.radius, 0.0),
                    rise=_number(self.rise, 0.0),
                    about="middle" if self.axis_through.currentIndex() == 0 else "origin",
                    group=self.in_group.isChecked())
            else:
                count = tuple(int(_number(edit)) for edit in self.count)
                gap = tuple(_number(edit) for edit in self.gap)
                self.project.array(count=count, gap=gap, group=self.in_group.isChecked())
        except ValueError as error:
            self._show_error(error)
            return
        self.status.setText("")
        self.preview_paused = True
        self._on_change()


class ReducePanel(_Panel):
    """Fewer triangles for the selected models, keeping their shape: by a percentage to keep, or a number of
    triangles. An optional limit on how far the surface may move. The info line says how many triangles remain,
    how far the surface moves and how the volume changes. The preview shows the reduced models in see-through
    shading with their edges drawn, in place of the originals."""

    PERCENT, COUNT = 0, 1
    DEFAULT_SHARE = 0.05  # the limit offered when the field is first switched on: 5% of the largest size
    TYPING_PAUSE_MS = 900  # how long after the last key before the reduction is worked out

    def __init__(self, project, on_change, parent=None):
        super().__init__("Reduce", parent)
        self.project = project
        self._on_change = on_change
        self.mode = QComboBox()
        self.mode.addItems(["Keep a percentage", "Keep a number of triangles"])
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Mode"))
        mode_row.addWidget(self.mode, 1)
        self.layout_.addLayout(mode_row)

        self.percent = FieldEdit("50")
        self.count_edit = FieldEdit("1000")
        self.percent.setFixedWidth(70)
        self.count_edit.setFixedWidth(90)
        self.value_label = QLabel("Keep (%)")
        value_row = QHBoxLayout()
        value_row.addWidget(self.value_label)
        value_row.addWidget(self.percent)
        value_row.addWidget(self.count_edit)
        value_row.addStretch(1)
        value_box = self._row(value_row)

        self.limit = QCheckBox("Limit how far the surface moves")
        self.limit.toggled.connect(self._limit_toggled)
        self.max_move = FieldEdit("")
        self.max_move.setFixedWidth(90)
        self.max_move.setEnabled(False)
        self.max_move_label = QLabel("Max move")
        limit_row = QHBoxLayout()
        limit_row.addWidget(self.max_move_label)
        limit_row.addWidget(self.max_move)
        limit_row.addStretch(1)
        limit_row.setContentsMargins(0, 0, 0, 0)
        self._limit_box = QWidget()
        self._limit_box.setLayout(limit_row)
        after_value = self.layout_.indexOf(value_box) + 1
        self.layout_.insertWidget(after_value, self.limit)
        self.layout_.insertWidget(after_value + 1, self._limit_box)

        self.info = QLabel("")
        self.info.setWordWrap(True)
        self.info.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self.info)
        self._plain_hint = ("Fewer triangles, the same shape. A closed model stays closed. Undo takes the reduction "
                            "back.")
        self._hint = QLabel(self._plain_hint)
        self._hint.setWordWrap(True)
        self._hint.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self._hint)
        self.layout_.addWidget(self.status)
        self.apply_button = self.primary = QPushButton("Reduce")
        self.apply_button.clicked.connect(self.apply)
        self.layout_.addWidget(self.apply_button, alignment=Qt.AlignLeft)
        self.on_preview = None  # the window redraws the preview when the values change
        self.preview_paused = False

        # Typing waits until you pause (or press Enter or Tab) before working out the reduction, which can take
        # seconds on a big model. Choosing a mode or the limit box works it out at once.
        self._pause = QTimer(self)
        self._pause.setSingleShot(True)
        self._pause.setInterval(self.TYPING_PAUSE_MS)
        self._pause.timeout.connect(self.settle)
        self.mode.currentIndexChanged.connect(lambda _: self.settle())
        self.limit.toggled.connect(lambda _: self.settle())
        for edit in (self.percent, self.count_edit, self.max_move):
            edit.textChanged.connect(lambda _: self._typing())
            edit.editingFinished.connect(self.settle)
        self._values_changed(redraw=False)

    def _row(self, row):
        row.setContentsMargins(0, 0, 0, 0)
        box = QWidget()
        box.setLayout(row)
        self.layout_.addWidget(box)
        return box

    def _counting(self):
        return self.mode.currentIndex() == self.COUNT

    def _unit(self):
        return UNIT_SHORT.get(self.project.unit, self.project.unit)

    def _limit_toggled(self, on):
        self.max_move.setEnabled(on)
        if on and not self.max_move.text().strip():
            size = self._largest_size()
            if size:
                self.max_move.setText(f"{size * self.DEFAULT_SHARE:.3g}")

    def _largest_size(self):
        models = self._selected_models() or list(self.project.models)
        if not models:
            return 0.0
        low = np.min([m.mesh.vertices.min(axis=0) for m in models], axis=0)
        high = np.max([m.mesh.vertices.max(axis=0) for m in models], axis=0)
        return float(np.max(high - low))

    def _values(self):
        """(keep, count) as the project call takes them; raises ValueError when a value is not usable. The
        percentage is typed as 1 to 99, and is a fraction of the triangles for the call."""
        if self._counting():
            return None, int(_number(self.count_edit))
        percent = _number(self.percent)
        if not 0 < percent < 100:
            raise ValueError("Keep must be more than 0% and less than 100%.")
        return percent / 100.0, None

    def _tolerance(self):
        """The most the surface may move, or None when the limit is off; raises ValueError when it is not a
        positive number."""
        if not self.limit.isChecked():
            return None
        value = _number(self.max_move)
        if value <= 0:
            raise ValueError("Max move must be more than 0.")
        return value

    def _selected_models(self):
        return [m for m in self.project.selection if len(m.mesh.triangles)]

    def reduced_meshes(self):
        """The reduced mesh of each selected model, for the values typed; [] when they are not usable or a limit
        would be passed. The answer is kept while the models and values stay the same, so typing does not redo
        the work. self.problem says why there is no answer; self.changes has how each model changes."""
        from meshmaster.decimate import change_of, reduce_all
        self.problem = None
        self.changes = []
        try:
            keep, count = self._values()
            tolerance = self._tolerance()
            models = self._selected_models()
        except ValueError as error:
            self.problem = str(error)
            return []
        key = (keep, count, tolerance, tuple((id(m), id(m.mesh)) for m in models))
        cached = getattr(self, "_reduced_cache", None)
        if cached is not None and cached[0] == key:
            self.problem, self.changes = cached[2], cached[3]
            return cached[1]
        try:
            meshes = reduce_all([m.mesh for m in models], keep=keep, count=count, tolerance=tolerance)
            result = list(zip(models, meshes))
            changes = [change_of(m.mesh, mesh) for m, mesh in result if mesh is not m.mesh]
            problem = None
        except ValueError as error:  # a count that would not reduce some model, a limit passed, or an opened surface
            result, changes, problem = [], [], str(error)
        self.problem, self.changes = problem, changes
        self._reduced_cache = (key, result, problem, changes)
        return result

    def update_enabled(self):
        """Called when the selection changes: the button needs a model, and the counts follow the models."""
        self._update_info()

    def _typing(self):
        """A key was pressed in a field: wait for the pause before working anything out."""
        self.preview_paused = False
        if self._selected_models():
            self.info.setText("Working it out when you stop typing (or press Enter)\u2026")
        self._pause.start()

    def settle(self):
        """Work out the reduction and its preview now, for the values as they stand."""
        self._pause.stop()
        self._values_changed()

    def _values_changed(self, redraw=True):
        self.value_label.setText("Count" if self._counting() else "Keep (%)")
        self.percent.setVisible(not self._counting())
        self.count_edit.setVisible(self._counting())
        self.max_move_label.setText(f"Max move ({self._unit()})")
        self.preview_paused = False
        self._update_info()
        if redraw and self.on_preview is not None:
            self.on_preview()

    def _update_info(self):
        models = self._selected_models()
        if not models:
            self.info.setText("Select the models to reduce.")
            self.apply_button.setEnabled(False)
            return
        self.apply_button.setEnabled(True)
        now = sum(len(m.mesh.triangles) for m in models)
        from meshmaster import solids
        if any(solids.known(m.mesh) is not None for m in models):
            self._hint.setText("Some of these models were shaped with push, chamfer or split: their exact faces are "
                               "dropped by reducing. Undo brings them back.")
        else:
            self._hint.setText(self._plain_hint)
        try:
            self._values()
            self._tolerance()
        except ValueError as error:
            self.info.setText(f"Now {now:,} triangles. {error}")
            return
        reduced = self.reduced_meshes()
        if self.problem:
            self.info.setText(f"Now {now:,} triangles. {self.problem}")
            return
        after = sum(len(mesh.triangles) for _, mesh in reduced)
        if after >= now:
            self.info.setText(f"Now {now:,} triangles, and no fewer keep the shape. Nothing to reduce.")
            return
        self.info.setText(f"Now {now:,} triangles, after {after:,}. " + self._change_text())

    def _change_text(self):
        """How far the surface moves and how the volume changes, over the models reduced."""
        if not self.changes:
            return ""
        unit = self._unit()
        moved = max(c["moved"] for c in self.changes)
        before = sum(c["volume_before"] for c in self.changes)
        after = sum(c["volume_after"] for c in self.changes)
        share = 100.0 * (after - before) / before if before else 0.0
        size = self._largest_size() or 1.0
        return (f"Surface moves up to {moved:.3g} {unit} ({100.0 * moved / size:.1f}% of size). "
                f"Volume {before:.4g} \u2192 {after:.4g} {unit}\u00b3 ({share:+.1f}%).")

    def apply(self):
        self._pause.stop()
        try:
            keep, count = self._values()
            self.project.reduce_polygons(keep=keep, count=count, tolerance=self._tolerance())
        except ValueError as error:
            self._show_error(error)
            return
        self.status.setText("")
        self.preview_paused = True
        self._update_info()
        self._on_change()


class DecreasePanel(_Panel):
    """Fills the creases where shapes meet, with one slider from just touching to melted together. The preview is
    worked out on another thread with less detail, so that the window stays usable, and shows when it is ready."""

    LEAST, MOST = .005, .12     # the blend at the ends of the slider, as a share of the models' longest side
    USUAL = 56                  # the slider's place at first: a blend of about 3%
    PAUSE_MS = 200              # how long the slider rests before the preview is worked out
    PREVIEW_STEPS = 70          # grid steps along the longest side in the preview

    def __init__(self, project, on_change, run=None, parent=None):
        super().__init__("Decrease", parent)
        self.project = project
        self._on_change = on_change
        self._run = run or (lambda work: work())
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setValue(self.USUAL)
        self.layout_.addWidget(self.slider)
        ends = QHBoxLayout()
        ends.addWidget(QLabel("Just touching"))
        ends.addStretch(1)
        ends.addWidget(QLabel("Melted"))
        self.layout_.addLayout(ends)
        self.blend_label = QLabel("Blend")
        self.blend = FieldEdit("")
        self.detail_label = QLabel("Detail")
        self.detail = FieldEdit("")
        self.detail.setPlaceholderText("automatic")
        self.detail.setToolTip("The size of the smallest shapes kept. Smaller is finer, and slower.")
        for label, edit in ((self.blend_label, self.blend), (self.detail_label, self.detail)):
            edit.setFixedWidth(90)
            row = QHBoxLayout()
            row.addWidget(label)
            row.addWidget(edit)
            row.addStretch(1)
            self.layout_.addLayout(row)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        self.info.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self.info)
        hint = QLabel("Fills the creases where shapes meet, so they flow into each other. Several models become one. "
                      "Other programs call this a smooth union or a fillet. Narrow gaps are filled too, and sharp edges soften a little. The preview is rougher than the "
                      "result.")
        hint.setWordWrap(True)
        hint.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(hint)
        self.layout_.addWidget(self.status)
        self.apply_button = self.primary = QPushButton("Decrease")
        self.apply_button.clicked.connect(self.apply)
        self.layout_.addWidget(self.apply_button, alignment=Qt.AlignLeft)

        self.on_preview = None      # the window redraws the preview when it is ready
        self.preview_paused = False
        self._typed = False         # whether the blend was typed, so that the slider does not write over it
        self._wanted = None         # what the preview is of: the meshes and the blend
        self._ready = None          # (what it is of, mesh or None, problem or None)
        self._work = None           # (what it is of, thread, the list its answer goes in)
        self._pause = QTimer(self)
        self._pause.setSingleShot(True)
        self._pause.setInterval(self.PAUSE_MS)
        self._pause.timeout.connect(self._changed)
        self._poll = QTimer(self)
        self._poll.setInterval(50)
        self._poll.timeout.connect(self._check)
        self.slider.valueChanged.connect(self._slid)
        self.blend.textEdited.connect(self._blend_typed)
        self.detail.textEdited.connect(lambda _: self.status.setText(""))
        self.update_enabled()

    def _models(self):
        return [m for m in self.project.selection if len(m.mesh.triangles)]

    def _unit(self):
        return UNIT_SHORT.get(self.project.unit, self.project.unit)

    def _slid(self):
        self._typed = False
        self.preview_paused = False
        self.update_enabled()
        self._pause.start()

    def _blend_typed(self):
        self._typed = True
        self.preview_paused = False
        self._pause.start()

    def _changed(self):
        self.status.setText("")
        if self.on_preview is not None:
            self.on_preview()

    def _blend_value(self):
        value = _number(self.blend)
        if not value > 0:
            raise ValueError("Blend must be more than 0.")
        return value

    def update_enabled(self):
        """Called when the selection changes: the button needs a model, and the slider goes by the models' size."""
        from meshmaster.decrease import longest_side
        models = self._models()
        self.blend_label.setText(f"Blend ({self._unit()})")
        self.detail_label.setText(f"Detail ({self._unit()})")
        self.apply_button.setEnabled(bool(models))
        if not models:
            self.info.setText("Select the models to decrease.")
        elif not self._typed:
            share = self.LEAST * (self.MOST / self.LEAST) ** (self.slider.value() / 100)
            self.blend.setText(f"{longest_side([m.mesh for m in models]) * share:.3g}")

    def preview(self):
        """(models, mesh): the selected models and their shape with the creases filled, for the blend as it stands.
        The mesh is None while it is being worked out (on_preview is called when it is ready) and when it cannot
        be; the info line says which."""
        models = self._models()
        if not models:
            self.stop_preview()
            return [], None
        try:
            blend = self._blend_value()
        except ValueError as error:
            self.stop_preview()
            self.info.setText(str(error))
            return models, None
        meshes = [m.mesh for m in models]
        self._wanted = (meshes, blend)
        if self._same(self._ready):
            _, mesh, problem = self._ready
            self.info.setText(problem or "")
            return models, mesh
        self.info.setText("Working out the preview\u2026")
        if self._work is None:
            self._start()
        # The last preview stays on view until the next one is ready, if it is of the same models.
        old = self._ready is not None and self._same(self._ready, blend=False)
        return models, self._ready[1] if old else None

    def _same(self, made, blend=True):
        """Whether something made is of what is wanted now."""
        if made is None or self._wanted is None:
            return False
        (meshes, size), (wanted, wanted_size) = made[0], self._wanted
        return (len(meshes) == len(wanted) and all(a is b for a, b in zip(meshes, wanted))
                and (not blend or size == wanted_size))

    def _start(self):
        from meshmaster.decrease import fill_creases, longest_side
        what, answer = self._wanted, []

        def checkpoint():
            if self._wanted is not what and not self._same((what,)):
                raise _NotWanted

        def work():
            try:
                answer.append((fill_creases(*what, longest_side(what[0]) / self.PREVIEW_STEPS, checkpoint), None))
            except _NotWanted:
                pass
            except Exception as error:  # shown in the info line
                answer.append((None, str(error)))

        thread = threading.Thread(target=work, daemon=True, name="decrease preview")
        self._work = (what, thread, answer)
        thread.start()
        self._poll.start()

    def _check(self):
        """Take the answer of the thread when it is done, and start on the next when something else is wanted."""
        what, thread, answer = self._work
        if thread.is_alive():
            return
        self._poll.stop()
        self._work = None
        if answer:
            self._ready = (what, *answer[0])
        if self._wanted is not None and self.on_preview is not None:
            self.on_preview()

    def stop_preview(self):
        """Nothing is wanted now: the thread ends at its next step."""
        self._pause.stop()
        self._wanted = None

    def apply(self):
        self.stop_preview()
        try:
            blend = self._blend_value()
            detail = _number(self.detail, default=0) or None
            self._run(lambda: self.project.decrease(blend=blend, detail=detail))
        except ScriptCancelled:
            self.status.setText("Stopped. Nothing was changed.")
            return
        except ValueError as error:
            self._show_error(error)
            return
        self.status.setText("")
        self._typed = False
        self.preview_paused = True
        self._on_change()


class _NotWanted(Exception):
    """Raised in the preview's thread when its answer is no longer needed."""


class InstalledFontsDialog(QDialog):
    """The fonts installed on this computer, in a list that narrows as you type. Choosing one needs no file dialog
    (some system font folders do not open in one)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Installed fonts")
        self.resize(360, 420)
        self.chosen = None  # (name, path)
        self._fonts = fonts.installed()
        layout = QVBoxLayout(self)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Type to find a font")
        self.filter.setClearButtonEnabled(True)
        self.list = QListWidget()
        layout.addWidget(self.filter)
        layout.addWidget(self.list, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.filter.textChanged.connect(self._fill)
        self.list.itemDoubleClicked.connect(lambda _: self.accept())
        self._fill()

    def _fill(self):
        words = self.filter.text().lower().split()
        self.list.clear()
        for name, path in self._fonts:
            if all(word in name.lower() for word in words):
                self.list.addItem(name)
        if self.list.count():
            self.list.setCurrentRow(0)

    def accept(self):
        row = self.list.currentRow()
        if row >= 0:
            name = self.list.item(row).text()
            self.chosen = next((n, p) for n, p in self._fonts if n == name)
        super().accept()


class TextPanel(_Panel):
    """Add lettering as a solid model: the text (several lines, with **bold** and *italic*), a font (bundled, or a
    font file), alignment, the height of capital letters, the depth, which view the text faces, where it goes and a
    spin. The preview shows the letters before they are added; it waits for a pause in typing."""

    TYPING_PAUSE_MS = 900
    FILE_ITEM = "Font file\u2026"
    INSTALLED_ITEM = "Installed fonts\u2026"
    ALIGNS = ("Left", "Center", "Right")
    CURVES = ("Flat", "Outward", "Inward")
    THEN = ("Add as a new model", "Join to the model (raised)", "Cut from the model (sunk in)")
    FACINGS = ("Front", "Back", "Left", "Right", "Top", "Bottom")

    def __init__(self, project, on_change, parent=None):
        super().__init__("Add text", parent)
        self.project = project
        self._on_change = on_change
        self.on_preview = None  # the window redraws the preview when the values change
        self.preview_paused = False
        self._font_file = None
        self._wanted = False   # "Place on the selected face" as the person set it
        self._syncing = False

        self.text = QPlainTextEdit("Text")
        self.text.setPlaceholderText("The words to make. Enter starts a new line.")
        self.text.setFixedHeight(64)
        self.font = QComboBox()
        for name in fonts.names():
            self.font.addItem(name)
            self.font.setItemData(self.font.count() - 1, fonts.style_of(name), Qt.ToolTipRole)
        self.font.addItem(self.INSTALLED_ITEM)
        self.font.addItem(self.FILE_ITEM)
        self.align = QComboBox()
        self.align.addItems(self.ALIGNS)
        self.align.setCurrentText("Center")
        self.facing = QComboBox()
        self.facing.addItems(self.FACINGS)
        self.facing.setToolTip("The view the text reads from. The letters stand out toward it.")
        self.curve = QComboBox()
        self.curve.addItems(self.CURVES)
        self.curve.setToolTip("Flat, or bent around a cylinder: Outward lets the letters stand on the outside of "
                              "it (readable from outside), Inward on the inside.")
        self.radius = FieldEdit("50")
        self.angle = FieldEdit("")
        self.radius.setToolTip("The radius of the cylinder, at the back of the letters.")
        self.angle.setToolTip("The degrees of arc the text covers. Type one of radius or angle; the other follows.")
        self._driver = "radius"  # which of the two was typed last
        self._wall_key = None  # the face whose round wall last set the radius
        self.on_face = QCheckBox("Place on the selected face")
        self.on_face.setToolTip("Lay the text on the one face that is selected, reading upright. It then goes by "
                                "Offset and Shift instead of Facing and Position.")
        self.offset = FieldEdit("0")
        self.offset.setToolTip("How far the back of the letters is from the face, along its outward direction. "
                               "0 stands them on the face; negative sinks them in.")
        self.shift = [FieldEdit("0"), FieldEdit("0")]
        self.shift[0].setToolTip("Along the way the text reads, from the middle of the face.")
        self.shift[1].setToolTip("Up the face, from its middle.")
        self.then = QComboBox()
        self.then.addItems(self.THEN)
        self.then.setToolTip("Add the text as a model of its own, or join it to the face's model (raised letters) "
                             "or cut it from the model (sunk letters).")
        self.size = FieldEdit("10")
        self.depth = FieldEdit("2")
        self.spin = FieldEdit("0")
        self.position = [FieldEdit("0") for _ in range(3)]
        for edit in (self.size, self.depth, self.spin, self.radius, self.angle, self.offset, *self.shift,
                     *self.position):
            edit.setFixedWidth(56)
        self.size.setToolTip("The height of capital letters.")
        self.depth.setToolTip("How far the letters stand out. Join the text to a model to raise it; "
                              "cut it from a model to sink it in.")
        self.spin.setToolTip("Degrees to turn the text about the direction it faces.")

        def row(*items, reset=None):
            line = QHBoxLayout()
            for item in items:
                if isinstance(item, str):
                    line.addWidget(QLabel(item))
                else:
                    line.addWidget(item, 1 if isinstance(item, (QComboBox, QPlainTextEdit)) else 0)
            if reset is not None:
                button = reset_button(reset[0], reset[1])
                line.addWidget(button)
                self.size_reset = getattr(self, "size_reset", None) or button  # (any one of them, for the type)
            line.addStretch(0)
            self.layout_.addLayout(line)
            return line
        self.layout_.addWidget(self.text)
        row("Font", self.font)
        hint = QLabel("Use **bold**, *italic* and ***both***.")
        hint.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(hint)
        row("Align", self.align)
        size_row = row(f"Size ({self._unit()})", self.size, "Depth", self.depth,
                       reset=(lambda: self._reset(self.size, "10", self.depth, "2"), "Reset size to 10 and depth to 2"))
        self.size_label = size_row.itemAt(0).widget()
        row("Curve", self.curve, "Radius", self.radius, "Angle", self.angle, reset=(self._reset_curve, "Make the text flat"))
        row("Facing", self.facing, "Spin", self.spin, reset=(self._reset_facing, "Face the front, spin 0"))
        position_row = row(f"Position ({self._unit()})", *[w for pair in zip(("X", "Y", "Z"), self.position)
                                                         for w in pair],
                           reset=(lambda: self._reset(*[x for e in self.position for x in (e, "0")]),
                                  "Reset the position to 0, 0, 0"))
        self.position_label = position_row.itemAt(0).widget()
        self.layout_.addWidget(self.on_face)
        row("Offset", self.offset, "Shift X", self.shift[0], "Y", self.shift[1],
            reset=(self._reset_placement, "Reset the offset and shift to 0"))
        row("Then", self.then)

        self.info = QLabel("")
        self.info.setWordWrap(True)
        self.info.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self.info)
        note = QLabel("Size is the height of capital letters. To raise text, move it onto a model and use Boolean "
                      "to join them; to sink it in, cut it from the model.")
        note.setWordWrap(True)
        note.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(note)
        self.layout_.addWidget(self.status)
        self.add_button = self.primary = QPushButton("Add text")
        self.add_button.clicked.connect(self.add)
        self.layout_.addWidget(self.add_button, alignment=Qt.AlignLeft)

        self._pause = QTimer(self)
        self._pause.setSingleShot(True)
        self._pause.setInterval(self.TYPING_PAUSE_MS)
        self._pause.timeout.connect(self.settle)
        self.font.activated.connect(self._font_chosen)
        self.align.currentIndexChanged.connect(lambda _: self.settle())
        self.facing.currentIndexChanged.connect(lambda _: self.settle())
        self.curve.currentIndexChanged.connect(lambda _: self._curve_changed())
        self.on_face.toggled.connect(self._face_toggled)
        self.then.currentIndexChanged.connect(lambda _: self._then_changed())
        self.radius.textEdited.connect(lambda _: self._drive("radius"))
        self.angle.textEdited.connect(lambda _: self._drive("angle"))
        self.text.textChanged.connect(self._typing)
        for edit in (self.size, self.depth, self.spin, self.radius, self.angle, self.offset, *self.shift,
                     *self.position):
            edit.textChanged.connect(lambda _: self._typing())
            edit.editingFinished.connect(self.settle)
        self._curve_changed(redraw=False)
        self._face_changed(redraw=False)
        self._update_info()

    def _reset(self, *pairs):
        """Put edits back to their text: _reset(edit, "10", other, "2")."""
        for edit, text in zip(pairs[::2], pairs[1::2]):
            edit.setText(text)
        self.settle()

    def _reset_curve(self):
        self._driver = "radius"
        self.radius.setText("50")
        self.angle.setText("")
        self.curve.setCurrentText("Flat")  # settles

    def _reset_facing(self):
        self.spin.setText("0")
        self.facing.setCurrentText("Front")
        self.settle()

    def _reset_placement(self):
        self.offset.setText("0")
        for edit in self.shift:
            edit.setText("0")
        self._then_changed()

    def _drive(self, which):
        self._driver = which

    def _curve_changed(self, redraw=True):
        curved = self.curve.currentText() != "Flat"
        self.radius.setEnabled(curved)
        self.angle.setEnabled(curved)
        if redraw:
            self.settle()

    def _face_toggled(self, checked):
        if not self._syncing:
            self._wanted = checked  # the person's choice; it outlives a moment with no face selected (Undo)
        self._face_changed()

    def face(self):
        """The one selected face the text is placed on, or None (the option is off, or no single face is selected)."""
        faces = self.project.face_selection
        return faces[0] if self.on_face.isChecked() and len(faces) == 1 else None

    def _match_wall(self):
        """When a different face on a round wall is picked, the curve's radius becomes the wall's, so curved text
        follows the wall. The person can type another radius afterward."""
        face = self.face()
        key = None if face is None else (id(face[0]), tuple(face[1]))
        if key == self._wall_key:
            return
        self._wall_key = key
        if face is None:
            return
        radius = faces.wall_radius(*face)
        if radius is not None:
            self._driver = "radius"
            self.radius.setText(f"{radius:.4g}")
            self.angle.setText("")

    def _face_changed(self, redraw=True):
        self._match_wall()
        placed = self.face() is not None
        self.facing.setEnabled(not placed)
        for edit in self.position:
            edit.setEnabled(not placed)
        self.offset.setEnabled(placed)
        for edit in self.shift:
            edit.setEnabled(placed)
        self.then.setEnabled(placed)
        self._update_button()
        if redraw:
            self.settle()

    def _update_button(self):
        self.add_button.setText(("Add text", "Join text", "Cut text")[self.then.currentIndex()
                                                                    if self.face() is not None else 0])

    def _then_changed(self, redraw=True):
        """Choosing Cut sinks the letters flush with the face (offset = -depth); choosing another puts that back to 0.
        Only a change of this choice moves the offset: Undo and face selection leave the person's numbers alone."""
        cutting = self.then.currentIndex() == 2
        try:
            flush = -_number(self.depth)
        except ValueError:
            flush = None
        if cutting and flush is not None and self.offset.text().strip() in ("0", "0.0", ""):
            self.offset.setText(f"{flush:g}")
        elif not cutting and flush is not None and self.offset.text().strip() == f"{flush:g}":
            self.offset.setText("0")
        self._update_button()
        if redraw:
            self.settle()

    def _unit(self):
        return UNIT_SHORT.get(self.project.unit, self.project.unit)

    def font_choice(self):
        """The font for the call: a bundled font's name, or the path of the font file chosen."""
        if self._font_file is not None and self.font.currentIndex() == self.font.findData(self._font_file, Qt.UserRole):
            return self._font_file
        return self.font.currentText()

    def set_font_file(self, path, label=None):
        """Use a font file: it is listed (by `label`, else its file name) and chosen."""
        from pathlib import Path
        path = str(path)
        try:
            fonts.load(path)  # say now if the file is no font, not when the text is made
        except ValueError as error:
            self._show_error(error)
            self.font.setCurrentIndex(0)
            self.settle()
            return
        self.status.setText("")
        index = self.font.findData(path, Qt.UserRole)
        if index < 0:
            index = self.font.count() - 2  # before "Installed fonts..." and "Font file..."
            self.font.insertItem(index, label or Path(path).name, path)
            self.font.setItemData(index, path, Qt.UserRole)
        self._font_file = path
        self.font.setCurrentIndex(index)
        self.settle()

    def _font_chosen(self, index):
        chosen = self.font.itemText(index)
        if chosen == self.INSTALLED_ITEM:
            dialog = InstalledFontsDialog(self)
            if dialog.exec() == QDialog.Accepted and dialog.chosen is not None:
                self.set_font_file(dialog.chosen[1], dialog.chosen[0])
            else:
                self.font.setCurrentIndex(0)
                self.settle()
            return
        if chosen != self.FILE_ITEM:
            self.settle()
            return
        path, _ = QFileDialog.getOpenFileName(self, "Choose a font file", "", "Fonts (*.ttf *.otf)")
        if path:
            self.set_font_file(path)
        else:
            self.font.setCurrentIndex(0)
            self.settle()

    def settings_for_call(self):
        """The keyword arguments of Project.add_text for the values typed; ValueError when a number is not one."""
        values = dict(text=self.text.toPlainText(), font=self.font_choice(), size=_number(self.size),
                      depth=_number(self.depth), align=self.align.currentText().lower(), spin=_number(self.spin),
                      **self._curve_values())
        face = self.face()
        if face is None:
            values.update(facing=self.facing.currentText().lower(),
                          position=tuple(_number(edit) for edit in self.position))
        else:
            values.update(on_face=face, offset=_number(self.offset), shift=tuple(_number(e) for e in self.shift),
                          operation=(None, "join", "cut")[self.then.currentIndex()])
        return values

    def _curve_values(self):
        """radius, angle and curve for the call: whichever of radius and angle was typed last drives the curve."""
        curve = self.curve.currentText().lower()
        if curve == "flat":
            return {}
        if self._driver == "angle" and self.angle.text().strip():
            return {"angle": _number(self.angle), "curve": curve}
        return {"radius": _number(self.radius), "curve": curve}

    def lettering(self):
        """The mesh of the letters for the values typed, or None (self.problem says why)."""
        from meshmaster import lettering
        self.problem = None
        try:
            values = self.settings_for_call()
            face = values.pop("on_face", None)
            if face is not None:
                values.pop("operation")
                item = face_item(*face)
                normal = item.normal if face.model.mesh.volume >= 0 else -item.normal
                values["facing"], values["position"] = lettering.place_on_face(
                    face_middle(item), normal, values.pop("offset"), values.pop("shift"))
            key = tuple((k, tuple(map(float, v.ravel())) if hasattr(v, "ravel") else v) for k, v in values.items())
            cached = getattr(self, "_cache", None)
            if cached is not None and cached[0] == key:
                return cached[1]
            mesh, arc = lettering.build(**values)
        except ValueError as error:
            self.problem = str(error)
            return None
        self._cache = (key, mesh)
        self._show_arc(arc)
        return mesh

    def _show_arc(self, arc):
        """Fill in the one of radius and angle the other one decided."""
        if arc is None:
            return
        radius, angle = arc
        if self._driver == "radius":
            self.angle.setText(f"{angle:.1f}")
        else:
            self.radius.setText(f"{radius:.4g}")

    def update_enabled(self):
        self.size_label.setText(f"Size ({self._unit()})")
        self.position_label.setText(f"Position ({self._unit()})")
        single = len(self.project.face_selection) == 1
        self.on_face.setEnabled(single)
        self._syncing = True  # showing the choice is not making it
        self.on_face.setChecked(self._wanted and single)
        self._syncing = False
        self._face_changed(redraw=False)

    def _typing(self):
        self.preview_paused = False
        self._pause.start()

    def settle(self):
        """Make the letters and their preview now, for the values as they stand."""
        self._pause.stop()
        self.preview_paused = False
        self._update_info()
        if self.on_preview is not None:
            self.on_preview()

    def _update_info(self):
        has_text = bool(self.text.toPlainText().strip())
        self.add_button.setEnabled(has_text)
        if not has_text:
            self.info.setText("Type the text to add.")
            return
        mesh = self.lettering()
        if mesh is None:
            self.info.setText(self.problem[:1].upper() + self.problem[1:] + ".")
            return
        size = mesh.vertices.max(axis=0) - mesh.vertices.min(axis=0)
        self.info.setText(f"{size[0]:.3g} \u00d7 {size[1]:.3g} \u00d7 {size[2]:.3g} {self._unit()}, "
                          f"{len(mesh.triangles):,} triangles.")

    def add(self):
        self._pause.stop()
        try:
            self.project.add_text(**self.settings_for_call())
        except ValueError as error:
            self._show_error(error)
            return
        self.status.setText("")
        self.preview_paused = True
        self._on_change()
