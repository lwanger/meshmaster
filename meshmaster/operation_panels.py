"""Add shape, Boolean and Array sections of the right panel. Each one calls the Project and nothing else."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from meshmaster.measure import ANGLE_COLOR
from meshmaster.project import Group
from meshmaster.widgets import FieldEdit, reset_button

SHAPE_KINDS = {
    "Box": ("box", ["size_x", "size_y", "size_z"]),
    "Sphere": ("sphere", ["diameter"]),
    "Cylinder": ("cylinder", ["diameter", "height"]),
    "Cone": ("cone", ["diameter", "height"]),
    "Pyramid (3-sided)": ("pyramid", ["base", "height"]),
    "Pyramid (4-sided)": ("pyramid", ["base", "height"]),
    "Teapot": ("teapot", ["size"]),
    "Plane": ("plane", ["offset"]),
}

FIELD_LABELS = {
    "size_x": "X", "size_y": "Y", "size_z": "Z", "offset": "Offset",
    "diameter": "Diameter", "height": "Height",
    "base": "Base diameter", "size": "Size",
}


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
    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.title = QLabel(title)
        self.title.setStyleSheet("font-weight: 600;")
        self.status = QLabel("")
        self.status.setStyleSheet("color: #a03030;")
        self.layout_ = QVBoxLayout(self)
        self.layout_.addWidget(self.title)

    def _show_error(self, error):
        self.status.setText(str(error))


class ShapePanel(_Panel):
    def __init__(self, project, on_change, parent=None, on_plane_added=None):
        super().__init__("Add shape", parent)
        self.project = project
        self._on_change = on_change
        self._on_plane_added = on_plane_added or on_change

        self.kind = QComboBox()
        self.kind.addItems(list(SHAPE_KINDS))
        self.plane_kind = QComboBox()
        self.plane_kind.addItems(["XY", "XZ", "YZ"])
        self.uniform = QCheckBox("Uniform")
        self.uniform.setChecked(True)

        self.fields = {}
        self.labels = {}
        for key in FIELD_LABELS:
            self.labels[key] = QLabel(FIELD_LABELS[key])
            self.fields[key] = FieldEdit("1")
            self.fields[key].setFixedWidth(52)
        self.size_reset = reset_button(self._reset_sizes, "Reset the sizes to 1")

        self.button = QPushButton("Add")
        self.button.clicked.connect(self.add)

        kind_row = QHBoxLayout()
        kind_row.addWidget(QLabel("Kind"))
        kind_row.addWidget(self.kind, 1)
        kind_row.addWidget(self.plane_kind)
        self.layout_.addLayout(kind_row)
        self.layout_.addWidget(self.uniform)
        # All the sizes for the chosen shape share one row, with one reset button for them.
        size_row = QHBoxLayout()
        for key in FIELD_LABELS:
            size_row.addWidget(self.labels[key])
            size_row.addWidget(self.fields[key])
        size_row.addWidget(self.size_reset)
        size_row.addStretch(1)
        self.layout_.addLayout(size_row)
        self.layout_.addWidget(self.status)
        self.layout_.addWidget(self.button, alignment=Qt.AlignLeft)

        self.kind.currentTextChanged.connect(self._sync)
        self.uniform.toggled.connect(self._sync)
        self._sync()

    def _reset_sizes(self):
        for edit in self.fields.values():
            edit.setText("1")

    def _sync(self):
        keys = SHAPE_KINDS[self.kind.currentText()][1]
        is_box = self.kind.currentText() == "Box"
        self.uniform.setVisible(is_box)
        self.plane_kind.setVisible(self.kind.currentText() == "Plane")
        for key in FIELD_LABELS:
            shown = key in keys
            if key in ("size_y", "size_z") and is_box and self.uniform.isChecked():
                shown = False
            self.fields[key].setVisible(shown)
            self.labels[key].setVisible(shown)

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
            elif kind in ("Sphere", "Cylinder", "Cone"):
                sizes = {"diameter": _number(self.fields["diameter"])}
                if "height" in keys:
                    sizes["height"] = _number(self.fields["height"])
                self.project.add_shape(builder, **sizes)
            elif kind.startswith("Pyramid"):
                sides = 3 if "3-sided" in kind else 4
                self.project.add_shape("pyramid", sides=sides, base=_number(self.fields["base"]),
                                       height=_number(self.fields["height"]))
            elif kind == "Plane":
                axis = {"XY": "z", "XZ": "y", "YZ": "x"}[self.plane_kind.currentText()]
                self.project.add_plane(axis, _number(self.fields["offset"]))
                self.status.setText("")
                self._on_plane_added()
                return
            else:
                self.project.add_shape("teapot", size=_number(self.fields["size"]))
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

        self.keep_originals = QCheckBox("Keep originals")
        self.layout_.addWidget(self.keep_originals)
        self.layout_.addWidget(self.status)
        self.apply_button = QPushButton("Apply")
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
        self.base_label.setVisible(is_difference)
        self.base_combo.setVisible(is_difference)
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

    def _run_here(self, operation, keep_originals, base, on_error):
        try:
            self.project.boolean(operation, keep_originals=keep_originals, base=base)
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
                  on_error=self._show_error)


class SplitPanel(_Panel):
    """Cut the selected models in two with the one selected plane. Each model must be closed; the halves are selected."""

    def __init__(self, project, on_change, parent=None):
        super().__init__("Split", parent)
        self.project = project
        self._on_change = on_change
        self._hint = QLabel("")
        self._hint.setWordWrap(True)
        self._hint.setStyleSheet("color: #55554f; font-size: 12px;")
        self.layout_.addWidget(self._hint)
        self.layout_.addWidget(self.status)
        self.button = QPushButton("Split")
        self.button.clicked.connect(self.apply)
        self.layout_.addWidget(self.button, alignment=Qt.AlignLeft)

    def update_enabled(self):
        models = len(self.project.selection)
        planes = len(self.project.plane_selection)
        self.button.setEnabled(models >= 1 and planes == 1)
        if planes != 1:
            self._hint.setText("Select one plane and one or more models. Ctrl-click adds to the selection.")
        elif models == 0:
            self._hint.setText("Select one or more models to cut with the plane.")
        else:
            self._hint.setText("Cuts each selected model in two along the plane. Each model must be closed.")

    def apply(self):
        try:
            skipped = self.project.split(self.project.plane_selection[0])
        except ValueError as error:
            self._show_error(error)
            return
        self.status.setText(f"Not cut by the plane, so left as they are: {', '.join(skipped)}" if skipped else "")
        self._on_change()


class FacePlanePanel(_Panel):
    """A plane from the selection: parallel to one selected face, or parallel to one selected plane,
    moved along its normal by the offset."""

    def __init__(self, project, on_change, parent=None, on_plane_added=None):
        super().__init__("Add plane", parent)
        self.project = project
        self._on_change = on_change
        self._on_plane_added = on_plane_added or on_change
        self._hint = QLabel("")
        self._hint.setWordWrap(True)
        self._hint.setStyleSheet("color: #55554f; font-size: 12px;")
        self.layout_.addWidget(self._hint)
        self.offset = FieldEdit("0")
        row = QHBoxLayout()
        row.addWidget(QLabel("Offset along normal"))
        row.addWidget(self.offset, 1)
        self.layout_.addLayout(row)
        self.layout_.addWidget(self.status)
        self.button = QPushButton("Add plane")
        self.button.clicked.connect(self.apply)
        self.layout_.addWidget(self.button, alignment=Qt.AlignLeft)

    def show_message(self, text):
        self._hint.setText(text)

    def update_enabled(self):
        faces = len(self.project.face_selection)
        planes = len(self.project.plane_selection)
        self.button.setEnabled((faces, planes) in ((1, 0), (0, 1)))  # exactly one face, or exactly one plane
        if faces == 1 and planes == 0:
            self._hint.setText("One face selected. The plane is parallel to it, through its centre.")
        elif planes == 1 and faces == 0:
            self._hint.setText("One plane selected. The new plane is parallel to it, offset along its normal.")
        elif faces == 0 and planes == 0:
            self._hint.setText("Shift-click a face on a model, or select one plane, to add a parallel plane.")
        else:
            self._hint.setText("Select just one face or one plane.")

    def apply(self):
        try:
            offset = _number(self.offset, default=0.0)
            if len(self.project.face_selection) == 1:
                self.project.add_plane_on_face(offset=offset)
            else:
                self.project.add_plane_parallel(offset=offset)
        except ValueError as error:
            self._show_error(error)
            return
        self.status.setText("")
        self._on_plane_added()


UNIT_SHORT = {"millimeter": "mm", "centimeter": "cm", "inch": "in"}


MEASURE_EMPTY_HINT = "Shift-click two faces (polygons) to measure the angle and distances between them."


class MeasurePanel(_Panel):
    """Angle and distances between two selected faces or planes, in the project unit. The lines are drawn
    in the 3D view in the same colours. The description of the readings goes to the status bar via on_hint."""

    def __init__(self, project, parent=None, on_hint=None):
        super().__init__("Measure", parent)
        self.project = project
        self._on_hint = on_hint or (lambda text: None)
        self._grid_host = QWidget()
        self._grid = QGridLayout(self._grid_host)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self.layout_.addWidget(self._grid_host)
        self.rows = []  # (name label, value label) for each reading shown
        self.update_enabled()

    def update_enabled(self):
        for name, value in self.rows:
            self._grid.removeWidget(name)
            self._grid.removeWidget(value)
            name.deleteLater()
            value.deleteLater()
        self.rows = []
        measurement = self.project.measurement()
        if measurement is None:
            self._on_hint(MEASURE_EMPTY_HINT)
            return
        unit = UNIT_SHORT.get(self.project.unit, "")
        self._on_hint(_measure_hint(measurement, unit))
        readings = [("Angle", f"{measurement.angle:.1f}°", ANGLE_COLOR)]
        readings += [(d.label, f"{d.value:.2f} {unit}", d.color) for d in measurement.distances]
        for line, (label, text, colour) in enumerate(readings):
            name = QLabel(label)
            value = QLabel(text)
            value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            for widget in (name, value):
                widget.setStyleSheet(f"color: {colour}; font-weight: 600;")
            self._grid.addWidget(name, line, 0)
            self._grid.addWidget(value, line, 1)
            self.rows.append((name, value))


def _measure_hint(measurement, unit):
    if measurement.kind == "faces":
        if measurement.parallel:
            return (f"Parallel faces: centre-to-centre distance, in {unit}. "
                    "Angle is 0° when they're parallel.")
        return ("Minimum is the closest gap (0 if they touch), maximum is the farthest pair "
                "of corners, and centre-to-centre joins the face centres. Lines are drawn in the same colours.")
    if measurement.kind == "face-plane":
        if measurement.parallel:
            return (f"Parallel to the plane: distance from the face centre to the plane, in {unit}. "
                    "Angle is 0° when parallel.")
        return "Planes cross the face at an angle, so only the angle is shown."
    if measurement.parallel:
        return f"Parallel planes: distance between them, in {unit}."
    return "Planes cross, so only the angle between them is shown."


class MirrorPanel(_Panel):
    """Mirror the selected models across the one selected plane. The originals stay; the copies are selected."""

    def __init__(self, project, on_change, parent=None):
        super().__init__("Mirror", parent)
        self.project = project
        self._on_change = on_change
        self._hint = QLabel("")
        self._hint.setWordWrap(True)
        self._hint.setStyleSheet("color: #55554f; font-size: 12px;")
        self.layout_.addWidget(self._hint)
        self.layout_.addWidget(self.status)
        self.button = QPushButton("Mirror across plane")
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


class ArrayPanel(_Panel):
    def __init__(self, project, on_change, parent=None):
        super().__init__("Array", parent)
        self.project = project
        self._on_change = on_change
        self.count = [FieldEdit("1") for _ in range(3)]
        self.gap = [FieldEdit("0") for _ in range(3)]
        for label, edits, default in (("Count", self.count, "1"), ("Gap (cm)", self.gap, "0")):
            row = QHBoxLayout()
            row.addWidget(QLabel(label))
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
            self.layout_.addLayout(row)
        self._hint = QLabel(
            "Count is how many copies along each axis, including the original. "
            "Gap is the space between neighbouring copies, in the project unit. "
            "A gap of 0 means the copies touch."
        )
        self._hint.setWordWrap(True)
        self._hint.setStyleSheet("color: #55554f; font-size: 12px;")
        self.layout_.addWidget(self._hint)
        self.layout_.addWidget(self.status)
        self.apply_button = QPushButton("Make array")
        self.apply_button.clicked.connect(self.apply)
        self.layout_.addWidget(self.apply_button, alignment=Qt.AlignLeft)
        self.update_enabled()

    def hint_text(self):
        return self._hint.text()

    def update_enabled(self):
        self.apply_button.setEnabled(bool(self.project.selection))

    def apply(self):
        try:
            count = tuple(int(_number(edit)) for edit in self.count)
            gap = tuple(_number(edit) for edit in self.gap)
            self.project.array(count=count, gap=gap)
        except ValueError as error:
            self._show_error(error)
            return
        self.status.setText("")
        self._on_change()
