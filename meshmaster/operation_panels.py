"""Shape, Boolean and Array sections of the right panel. Each one calls the Project and nothing else."""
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

SHAPE_KINDS = {
    "Box": ("box", ["size_x", "size_y", "size_z"]),
    "Sphere": ("sphere", ["diameter"]),
    "Cylinder": ("cylinder", ["diameter", "height"]),
    "Cone": ("cone", ["diameter", "height"]),
    "Pyramid (3-sided)": ("pyramid", ["base", "height"]),
    "Pyramid (4-sided)": ("pyramid", ["base", "height"]),
    "Teapot": ("teapot", ["size"]),
}

FIELD_LABELS = {
    "size_x": "X", "size_y": "Y", "size_z": "Z",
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
    def __init__(self, project, on_change, parent=None):
        super().__init__("Shape", parent)
        self.project = project
        self._on_change = on_change

        self.kind = QComboBox()
        self.kind.addItems(list(SHAPE_KINDS))
        self.uniform = QCheckBox("Uniform")
        self.uniform.setChecked(True)

        self.fields = {}
        self.labels = {}
        for key in FIELD_LABELS:
            self.labels[key] = QLabel(FIELD_LABELS[key])
            self.fields[key] = QLineEdit("1")
            self.fields[key].setFixedWidth(64)

        self.button = QPushButton("Add shape")
        self.button.clicked.connect(self.add)

        self.kind_row = QHBoxLayout()
        self.kind_row.addWidget(QLabel("Kind"))
        self.kind_row.addWidget(self.kind, 1)
        self.uniform_row = QHBoxLayout()
        self.uniform_row.addWidget(self.uniform)
        self.uniform_row.addStretch(1)
        self.layout_.addLayout(self.kind_row)
        self.layout_.addLayout(self.uniform_row)
        for key in FIELD_LABELS:
            row = QHBoxLayout()
            row.addWidget(self.labels[key])
            row.addWidget(self.fields[key])
            row.addStretch(1)
            self.layout_.addLayout(row)
        self.layout_.addWidget(self.status)
        self.layout_.addWidget(self.button, alignment=Qt.AlignLeft)

        self.kind.currentTextChanged.connect(self._sync)
        self.uniform.toggled.connect(self._sync)
        self._sync()

    def _sync(self):
        keys = SHAPE_KINDS[self.kind.currentText()][1]
        is_box = self.kind.currentText() == "Box"
        self.uniform.setVisible(is_box)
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
            else:
                self.project.add_shape("teapot", size=_number(self.fields["size"]))
        except ValueError as error:
            self._show_error(error)
            return
        self.status.setText("")
        self._on_change()


class BooleanPanel(_Panel):
    OPERATIONS = [("Union", "union"), ("Intersection", "intersection"), ("Difference", "difference")]

    def __init__(self, project, on_change, parent=None):
        super().__init__("Boolean", parent)
        self.project = project
        self._on_change = on_change
        self.operation_buttons = QButtonGroup(self)
        self._radios = {}
        for label, value in self.OPERATIONS:
            radio = QRadioButton(label)
            self.operation_buttons.addButton(radio)
            self._radios[value] = radio
            self.layout_.addWidget(radio)
        self._radios["union"].setChecked(True)
        self.keep_originals = QCheckBox("Keep originals")
        self.layout_.addWidget(self.keep_originals)
        self.layout_.addWidget(self.status)
        self.apply_button = QPushButton("Apply")
        self.apply_button.clicked.connect(self.apply)
        self.layout_.addWidget(self.apply_button, alignment=Qt.AlignLeft)
        self.update_enabled()

    def operation(self):
        return next(value for value, radio in self._radios.items() if radio.isChecked())

    def update_enabled(self):
        self.apply_button.setEnabled(len(self.project.selection) >= 2)

    def apply(self):
        try:
            self.project.boolean(self.operation(), keep_originals=self.keep_originals.isChecked())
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
        self.count = [QLineEdit("1") for _ in range(3)]
        self.gap = [QLineEdit("0") for _ in range(3)]
        for label, edits in (("Count", self.count), ("Gap (cm)", self.gap)):
            row = QHBoxLayout()
            row.addWidget(QLabel(label))
            for axis, edit in zip("XYZ", edits):
                edit.setFixedWidth(56)
                row.addWidget(QLabel(axis))
                row.addWidget(edit)
            row.addStretch(1)
            self.layout_.addLayout(row)
        self.layout_.addWidget(self.status)
        self.apply_button = QPushButton("Make array")
        self.apply_button.clicked.connect(self.apply)
        self.layout_.addWidget(self.apply_button, alignment=Qt.AlignLeft)
        self.update_enabled()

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
