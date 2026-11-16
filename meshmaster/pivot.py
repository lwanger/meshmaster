"""The pivot Rotate and Scale turn and scale about: the middle of the selection, the origin, or a point picked
in the view. It does not stick: a new selection puts it back to the middle, so an old pivot never surprises."""
import numpy as np

from meshmaster import settings

KINDS = ("middle", "origin", "picked")
WAITING_TEXT = ("Click in the view: a corner, a face for its middle, or a plane for its origin. "
                "Ctrl-click a model for its middle.")


class Pivot:
    def __init__(self):
        self.reset()

    def reset(self):
        self.kind = "middle"
        self.waiting = False
        self._point = None
        self._what = ""

    def set_origin(self):
        self.kind, self.waiting, self._point, self._what = "origin", False, None, ""

    def wait_for_pick(self):
        """Picked point was chosen: the next click in the view gives the point."""
        self.kind, self.waiting, self._point, self._what = "picked", True, None, ""

    def set_picked(self, point, what):
        """The point clicked, and what it is ("Corner of Box 1")."""
        self.kind, self.waiting = "picked", False
        self._point = np.asarray(point, dtype=float)
        self._what = what

    def is_middle(self):
        return self.kind == "middle" or (self.kind == "picked" and self._point is None)

    def point(self, project):
        """Where to turn or scale about, for the project's current selection."""
        if self.kind == "origin":
            return np.zeros(3)
        if self.kind == "picked" and self._point is not None:
            return self._point.copy()
        center, _ = project.selection_extent()
        return center

    def text(self):
        if self.kind == "origin":
            return "The origin (0, 0, 0)"
        if self.kind == "picked":
            if self._point is None:
                return WAITING_TEXT
            decimals = settings.get().length_decimals
            return f"{self._what} ({', '.join(f'{v:.{decimals}f}' for v in self._point)})"
        return "Middle of the selection"
