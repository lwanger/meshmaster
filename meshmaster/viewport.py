"""The 3D view. It only draws what the Project holds; it never changes geometry."""
import numpy as np
import pyvista as pv
from pyvistaqt import QtInteractor

DEFAULT_COLOR = "#b8c4d6"
SELECTED_COLOR = "#f0a040"

# Direction the camera sits in (from the focus point) and the screen-up direction, for each standard view.
STANDARD_VIEWS = {
    "top": ((0, 0, 1), (0, 1, 0)),
    "bottom": ((0, 0, -1), (0, 1, 0)),
    "front": ((0, -1, 0), (0, 0, 1)),
    "back": ((0, 1, 0), (0, 0, 1)),
    "left": ((-1, 0, 0), (0, 0, 1)),
    "right": ((1, 0, 0), (0, 0, 1)),
}


def to_polydata(vertices, triangles):
    faces = np.hstack([np.full((len(triangles), 1), 3), triangles]).ravel()
    return pv.PolyData(np.asarray(vertices, dtype=float), faces)


class Viewport(QtInteractor):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._actors = {}
        self._colours = {}

    def show_project(self, project):
        self.clear()
        self._actors = {}
        self._colours = {}
        selected = {id(m) for m in project.selection}
        for model in project.models:
            if model.hidden:
                continue
            colour = SELECTED_COLOR if id(model) in selected else DEFAULT_COLOR
            mesh = to_polydata(model.mesh.vertices, model.mesh.triangles)
            self._actors[id(model)] = self.add_mesh(mesh, color=colour, show_edges=False)
            self._colours[id(model)] = colour
        self.render()

    def drawn_model_count(self):
        return len(self._actors)

    def colour_of(self, model):
        return self._colours.get(id(model))

    def view_direction(self):
        position, focus, _ = self.camera_position
        offset = np.array(position, dtype=float) - np.array(focus, dtype=float)
        return offset / np.linalg.norm(offset)

    def standard_view(self, name):
        direction, up = STANDARD_VIEWS[name]
        bounds = self.bounds if self._actors else (-1, 1, -1, 1, -1, 1)
        centre = np.array([(bounds[0] + bounds[1]) / 2, (bounds[2] + bounds[3]) / 2,
                           (bounds[4] + bounds[5]) / 2])
        radius = max(bounds[1] - bounds[0], bounds[3] - bounds[2], bounds[5] - bounds[4], 1.0)
        position = centre + np.array(direction, dtype=float) * radius * 3
        self.camera_position = [tuple(position), tuple(centre), up]
        self.render()
