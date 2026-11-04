"""The 3D view. It only draws what the Project holds; it never changes geometry."""
import numpy as np
import pyvista as pv
import vtk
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


class MeshMasterStyle(vtk.vtkInteractorStyleTrackballCamera):
    """Left drag rotates, right drag pans, wheel zooms (VTK's default has right drag zoom)."""

    def OnRightButtonDown(self):
        self.StartPan()

    def OnRightButtonUp(self):
        self.EndPan()


def to_polydata(vertices, triangles):
    faces = np.hstack([np.full((len(triangles), 1), 3), triangles]).ravel()
    return pv.PolyData(np.asarray(vertices, dtype=float), faces)


class Viewport(QtInteractor):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._actors = {}
        self._colours = {}
        self._shaded = {}
        self._style = MeshMasterStyle()
        self.iren.interactor.SetInteractorStyle(self._style)
        self.enable_lightkit()

    def interaction_style(self):
        return self._style

    def show_project(self, project):
        self.clear()
        self.enable_lightkit()
        self._actors = {}
        self._colours = {}
        selected = {id(m) for m in project.selection}
        for model in project.models:
            if model.hidden:
                continue
            colour = SELECTED_COLOR if id(model) in selected else DEFAULT_COLOR
            mesh = to_polydata(model.mesh.vertices, model.mesh.triangles)
            # Normals split at sharp edges (30 degrees) so flat faces and rounded parts both shade well.
            mesh = mesh.compute_normals(cell_normals=False, feature_angle=30, split_vertices=True)
            self._actors[id(model)] = self.add_mesh(mesh, color=colour, smooth_shading=True,
                                                    specular=0.3, show_edges=False)
            self._colours[id(model)] = colour
            self._shaded[id(model)] = "Normals" in mesh.point_data
        self.render()

    def drawn_model_count(self):
        return len(self._actors)

    def colour_of(self, model):
        return self._colours.get(id(model))

    def is_shaded(self, model):
        return self._shaded.get(id(model), False)

    def light_count(self):
        return len(self.renderer.lights)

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
