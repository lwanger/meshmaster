"""The facts card: size, volume, triangles and surface of the selected models. `facts_for` is a pure function
over the Project, so it is tested without Qt; FactsCard only shows what it returns."""
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel

from meshmaster import faces, settings, theme

UNIT_SHORT = {"millimeter": "mm", "centimeter": "cm", "inch": "in"}
MM3_PER_CM3 = 1000.0


@dataclass(frozen=True)
class Facts:
    size: tuple  # extent along X, Y and Z, in the project unit
    volume: float  # in the project unit cubed
    triangles: int
    closed: bool
    unit: str  # the project unit

    def size_text(self):
        decimals = settings.get().length_decimals
        short = UNIT_SHORT.get(self.unit, self.unit)
        return " × ".join(f"{v:.{decimals}f}" for v in self.size) + f" {short}"

    def volume_text(self):
        """mm³ for small volumes and cm³ for large ones in a millimeter project; otherwise the unit cubed."""
        value, short = self.volume, UNIT_SHORT.get(self.unit, self.unit)
        if self.unit == "millimeter" and abs(value) >= MM3_PER_CM3:
            value, short = value / MM3_PER_CM3, "cm"
        return f"{value:.1f} {short}³"

    def triangles_text(self):
        return f"{self.triangles:,}"

    def surface_text(self):
        return "Closed" if self.closed else "Open"


def mesh_volume(vertices, triangles):
    """The volume a closed mesh encloses, by the divergence theorem (a sum of signed tetrahedra to the origin)."""
    corners = np.asarray(vertices, dtype=float)[np.asarray(triangles)]
    return float(np.einsum("ij,ij->", corners[:, 0], np.cross(corners[:, 1], corners[:, 2])) / 6.0)


def facts_for(project):
    """The Facts of the selected models, or None when no model is selected."""
    models = list(project.selection)
    if not models:
        return None
    points = np.vstack([np.asarray(m.mesh.vertices, dtype=float) for m in models])
    size = tuple(float(v) for v in points.max(axis=0) - points.min(axis=0))
    volume = sum(abs(mesh_volume(m.mesh.vertices, m.mesh.triangles)) for m in models)
    triangles = sum(len(m.mesh.triangles) for m in models)
    closed = all(faces.is_closed(m.mesh) for m in models)  # kept per mesh, so a repaint does not redo it
    return Facts(size, volume, triangles, closed, project.unit)


class FactsCard(QFrame):
    """A small card under the project list. Hidden while nothing is selected."""

    ROWS = ("Size", "Volume", "Triangles", "Surface")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.StyledPanel)
        grid = QGridLayout(self)
        grid.setContentsMargins(8, 6, 8, 6)
        grid.setVerticalSpacing(2)
        self.values = {}
        for row, name in enumerate(self.ROWS):
            label = QLabel(name)
            label.setStyleSheet(theme.hint_style())
            value = QLabel("")
            value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            value.setTextInteractionFlags(Qt.TextSelectableByMouse)
            grid.addWidget(label, row, 0)
            grid.addWidget(value, row, 1)
            self.values[name] = value
        grid.setColumnStretch(1, 1)
        self.setVisible(False)

    def show_facts(self, facts):
        if facts is None:
            self.setVisible(False)
            return
        self.values["Size"].setText(facts.size_text())
        self.values["Volume"].setText(facts.volume_text())
        self.values["Triangles"].setText(facts.triangles_text())
        self.values["Surface"].setText(facts.surface_text())
        self.setVisible(True)

    def texts(self):
        return {name: value.text() for name, value in self.values.items()}
