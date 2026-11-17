"""The pages of the shaping tools: Push or pull (and, to come, Chamfer and fillet, Split a face)."""
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton

from meshmaster import theme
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
