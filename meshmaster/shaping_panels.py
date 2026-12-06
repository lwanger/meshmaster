"""The pages of the shaping tools: Push or pull, Chamfer or fillet, and Split a face."""
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QPushButton, QRadioButton

from meshmaster import settings, theme
from meshmaster.operation_panels import _number, _Panel
from meshmaster.status import UNIT_SHORT
from meshmaster.widgets import FieldEdit


class PushPullPanel(_Panel):
    """Move one face of a model along its outward normal by a typed distance (the arrow in the view drags it)."""

    def __init__(self, project, on_change, parent=None):
        super().__init__("Push or pull", parent)
        self.project = project
        self._on_change = on_change
        self.distance = FieldEdit("1")
        self.distance.setFixedWidth(70)
        self.unit = QLabel("")
        row = QHBoxLayout()
        row.addWidget(QLabel("Distance"))
        row.addWidget(self.distance)
        row.addWidget(self.unit)
        row.addStretch(1)
        self.layout_.addLayout(row)
        self.hint = QLabel("")
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self.hint)
        self.layout_.addWidget(self.status)
        self.button = self.primary = QPushButton("Push or pull")
        self.button.clicked.connect(self.apply)
        self.distance.textChanged.connect(lambda *_: self.update_enabled())
        self.update_enabled()

    def _face(self):
        faces = self.project.face_selection
        return faces[0] if len(faces) == 1 else None

    def update_enabled(self):
        self.unit.setText(UNIT_SHORT.get(self.project.unit, ""))
        face = self._face()
        try:
            distance = float(self.distance.text())
        except ValueError:
            distance = None
        self.button.setEnabled(face is not None and distance not in (None, 0.0))
        if face is None:
            self.hint.setText("Click one face of a model. It moves along its outward normal: a positive distance "
                              "pulls it out, a negative one pushes it in. Or drag the face's arrow.")
            self.button.setText("Push or pull")
        elif distance is None or distance == 0:
            self.hint.setText("Enter a distance: positive pulls the face out, negative pushes it in.")
            self.button.setText("Push or pull")
        else:
            word = "Pull out" if distance > 0 else "Push in"
            self.hint.setText(f"{word} the selected face of {face.model.name} by {abs(distance):g} "
                              f"{UNIT_SHORT.get(self.project.unit, '')}.")
            self.button.setText(word)

    def apply(self):
        face = self._face()
        try:
            distance = _number(self.distance)
            self.project.push_pull(face, distance)
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.status.setText("")
        self._on_change()


class ChamferFilletPanel(_Panel):
    """Cut the selected edges flat (chamfer) or round them (fillet) to a size."""

    def __init__(self, project, on_change, parent=None):
        super().__init__("Chamfer or fillet", parent)
        self.project = project
        self._on_change = on_change
        self.kind_buttons = {}
        group = QButtonGroup(self)
        kinds = QHBoxLayout()
        for kind, label in (("fillet", "Round (fillet)"), ("chamfer", "Cut flat (chamfer)")):
            button = QRadioButton(label)
            group.addButton(button)
            button.toggled.connect(lambda *_: self.update_enabled())
            kinds.addWidget(button)
            self.kind_buttons[kind] = button
        kinds.addStretch(1)
        self.layout_.addLayout(kinds)
        self.size_label = QLabel("Radius")
        self.size = FieldEdit("1")
        self.size.setFixedWidth(70)
        self.unit = QLabel("")
        row = QHBoxLayout()
        row.addWidget(self.size_label)
        row.addWidget(self.size)
        row.addWidget(self.unit)
        row.addStretch(1)
        self.layout_.addLayout(row)
        self.hint = QLabel("")
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self.hint)
        self.layout_.addWidget(self.status)
        self.button = self.primary = QPushButton("Round")
        self.button.clicked.connect(self.apply)
        self.size.textChanged.connect(lambda *_: self.update_enabled())
        self.kind_buttons["fillet"].setChecked(True)  # here, once every widget update_enabled reads exists
        self.update_enabled()

    def kind(self):
        return "chamfer" if self.kind_buttons["chamfer"].isChecked() else "fillet"

    def update_enabled(self):
        chamfer = self.kind() == "chamfer"
        self.size_label.setText("Setback" if chamfer else "Radius")
        self.button.setText("Chamfer" if chamfer else "Round")
        self.unit.setText(UNIT_SHORT.get(self.project.unit, ""))
        count = len(self.project.edge_selection)
        try:
            size = float(self.size.text())
        except ValueError:
            size = None
        self.button.setEnabled(count > 0 and size is not None and size > 0)
        if not count:
            self.hint.setText("Click an edge of a model; Ctrl-click adds more. Double-click an edge to take the "
                              "whole loop it is in, such as the rim of a hole. Then choose round or flat and the "
                              "size, and press the button.")
        else:
            what = "edge" if count == 1 else "edges"
            how = (f"cut flat {size:g} back along both faces" if chamfer else f"rounded to a radius of {size:g}") \
                if size else "given a size"
            self.hint.setText(f"{count} {what} selected, to be {how}.")

    def missed_with_section(self):
        self.hint.setText("No edge there. The section view is on: only edges on the side it shows can be picked, "
                          "and the outline of the cut is not an edge. Turn it off in View > Section view.")

    def apply(self):
        try:
            size = _number(self.size)
            (self.project.chamfer if self.kind() == "chamfer" else self.project.fillet)(size)
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.status.setText("")
        self._on_change()


class SplitFacePanel(_Panel):
    """Divide a face along the line between two points picked on its outline."""

    def __init__(self, project, on_change, parent=None):
        super().__init__("Split a face", parent)
        self.project = project
        self._on_change = on_change
        self._points = []  # (model, point, "corner" or "edge"), at most two
        self.lines = QLabel("")
        self.lines.setWordWrap(True)
        self.layout_.addWidget(self.lines)
        self.hint = QLabel("")
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self.hint)
        self.start_again = QPushButton("Start again")
        self.start_again.clicked.connect(self.clear)
        self.layout_.addWidget(self.start_again)
        self.layout_.addWidget(self.status)
        self.button = self.primary = QPushButton("Split the face")
        self.button.clicked.connect(self.apply)
        self.on_points_changed = None  # the window redraws the dots when the points change
        self.update_enabled()

    def points(self):
        return list(self._points)

    def add_point(self, model, point, what):
        """A point picked in the view. A third point, or one on another model, starts again from it."""
        if len(self._points) == 2 or (self._points and self._points[0][0] is not model):
            self._points = []
        self._points.append((model, point, what))
        self.status.setText("")
        self._changed()

    def missed(self):
        self.hint.setText("Click near a corner or an edge of the face: the line must run from one side of the "
                          "face to another.")

    def clear(self):
        self._points = []
        self.status.setText("")
        self._changed()

    def _changed(self):
        self.update_enabled()
        if self.on_points_changed is not None:
            self.on_points_changed()

    def update_enabled(self):
        if self._points and not any(m is self._points[0][0] for m in self.project.models):
            self._points = []  # the model has gone
        decimals = settings.get().length_decimals
        rows = []
        for label, (model, point, what) in zip(("First point", "Second point"), self._points):
            where = ", ".join(f"{v:.{decimals}f}" for v in point)
            rows.append(f"{label}: {'a corner' if what == 'corner' else 'on an edge'} of {model.name} ({where})")
        self.lines.setText("\n".join(rows))
        self.lines.setVisible(bool(rows))
        self.start_again.setEnabled(bool(self._points))
        self.button.setEnabled(len(self._points) == 2)
        self.hint.setText({0: "Click a corner or a place along an edge of the face to split.",
                           1: "Click a second corner or edge of the same face.",
                           2: "Split the face along the line between the two points."}[len(self._points)])

    def apply(self):
        if len(self._points) != 2:
            return
        (model, a, _), (_, b, _) = self._points
        try:
            self.project.split_face(model, a, b)
        except ValueError as error:
            self.status.setText(str(error))
            return
        self.clear()
        self._on_change()
