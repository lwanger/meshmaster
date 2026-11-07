"""The 3D view. It only draws what the Project holds; it never changes geometry."""
import numpy as np
import pyvista as pv
from PySide6.QtCore import Qt, Signal
from pyvistaqt import QtInteractor
from vtkmodules.vtkRenderingCore import vtkCellPicker

DEFAULT_COLOR = "#b8c4d6"
SELECTED_COLOR = "#f0a040"
# Subtract: kept models use the selected colour, cut models are red.
KEPT_COLOUR = SELECTED_COLOR
CUT_COLOUR = "#d7301f"
PLANE_COLOUR = "#5b8fd6"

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


def build_display(mesh):
    """The polydata drawn for a mesh, with normals. Normals split at sharp edges (30 degrees)
    so flat faces and rounded parts both shade well. This is the slow step for large meshes."""
    return to_polydata(mesh.vertices, mesh.triangles).compute_normals(
        cell_normals=False, feature_angle=30, split_vertices=True)


def moved_display(old_mesh, old_display, new_mesh):
    """Reuse a drawn mesh after the geometry moved, without recomputing its normals.

    Angles between neighbouring faces are kept by translations, rotations, mirrors and uniform
    scales, so the 30-degree normal splits stay the same and the old normals just move with the
    surface. Any other change (non-uniform scale, booleans, new vertices) returns None and the
    caller recomputes. Mirrors also reverse the triangles, so the drawn faces are reversed too.
    """
    if len(old_mesh.vertices) != len(new_mesh.vertices) or len(old_mesh.triangles) != len(new_mesh.triangles):
        return None
    if np.array_equal(new_mesh.triangles, old_mesh.triangles):
        reversed_faces = False
    elif np.array_equal(new_mesh.triangles, old_mesh.triangles[:, [0, 2, 1]]):
        reversed_faces = True
    else:
        return None
    old_v = np.asarray(old_mesh.vertices, dtype=float)
    new_v = np.asarray(new_mesh.vertices, dtype=float)
    homogeneous = np.hstack([old_v, np.ones((len(old_v), 1))])
    if np.linalg.matrix_rank(homogeneous) < 4:
        return None  # flat or degenerate: the move cannot be recovered from the points alone
    fitted, *_ = np.linalg.lstsq(homogeneous, new_v, rcond=None)
    linear, offset = fitted[:3], fitted[3]
    if np.abs(old_v @ linear + offset - new_v).max() > 1e-6 * max(1.0, np.abs(new_v).max()):
        return None  # the new points are not an affine image of the old ones
    singular = np.linalg.svd(linear, compute_uv=False)
    if singular.min() <= 0 or not np.allclose(singular, singular[0], rtol=1e-6):
        return None  # non-uniform scale: angles between faces change, so the splits may too
    rotation = linear / singular[0]  # orthogonal (possibly a mirror)

    moved = old_display.copy(deep=True)
    moved.points = np.asarray(moved.points, dtype=float) @ linear + offset
    # Normals transform by the inverse transpose; for a similarity that is the same rotation (no scale).
    moved.point_data["Normals"] = np.asarray(moved.point_data["Normals"]) @ rotation
    if reversed_faces:
        faces = np.asarray(moved.faces).reshape(-1, 4).copy()
        faces[:, [2, 3]] = faces[:, [3, 2]]
        moved.faces = faces.ravel()
    return moved


class Viewport(QtInteractor):
    # Emitted after a click that did not drag: the model under the mouse (or None), and whether Ctrl was held.
    model_picked = Signal(object, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._actors = {}
        self._models = {}
        self._press_at = None
        self._colours = {}
        self._shaded = {}
        self._display_cache = {}
        self._pan_from = None
        self._fitted = False
        self._home = None
        self.enable_lightkit()
        # Orientation marker in the corner. It follows the camera, so it stays correct after rotation.
        self.add_axes(xlabel="X", ylabel="Y", zlabel="Z",
                      x_color="red", y_color="green", z_color="blue",
                      line_width=3, interactive=False)

    def axis_labels(self):
        actor = self.renderer.axes_actor
        return (actor.GetXAxisLabelText(), actor.GetYAxisLabelText(), actor.GetZAxisLabelText())

    def axis_marker_enabled(self):
        widget = self.renderer.axes_widget
        return widget is not None and bool(widget.GetEnabled())

    # Left drag rotates (VTK default). Right drag pans and the wheel zooms, handled here
    # so they do not depend on VTK's own button mapping.

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self._pan_from = event.position()
            return
        if event.button() == Qt.LeftButton:
            self._press_at = event.position()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._pan_from is not None and event.buttons() & Qt.RightButton:
            here = event.position()
            self.pan_by(here.x() - self._pan_from.x(), here.y() - self._pan_from.y())
            self._pan_from = here
            return
        super().mouseMoveEvent(event)
        # A left drag turns the camera, which moves the models relative to the planes too.
        self._fit_clipping()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.RightButton and self._pan_from is not None:
            self._pan_from = None
            return
        if event.button() == Qt.LeftButton and self._press_at is not None:
            press, self._press_at = self._press_at, None
            if (event.position() - press).manhattanLength() < 4:
                ctrl = bool(event.modifiers() & Qt.ControlModifier)
                self.model_picked.emit(self.pick_model_at(event.position().x(), event.position().y()), ctrl)
        super().mouseReleaseEvent(event)

    def pick_model_at(self, x, y):
        """The model drawn under the point (Qt widget coordinates), or None for empty space."""
        ratio = self.devicePixelRatioF()
        picker = vtkCellPicker()
        picker.SetTolerance(0.005)
        picker.Pick(x * ratio, (self.height() - y) * ratio, 0, self.renderer)
        actor = picker.GetActor()
        if actor is None:
            return None
        for key, drawn in self._actors.items():
            if drawn is actor:
                return self._models[key]
        return None

    def wheelEvent(self, event):
        steps = event.angleDelta().y()
        if steps:
            self.zoom_by(0.9 if steps > 0 else 1 / 0.9)
        event.accept()

    def pan_by(self, dx, dy):
        """Move the camera and its focus together, so the scene slides with the mouse (pixels in, world units out)."""
        camera = self.renderer.GetActiveCamera()
        position = np.array(camera.GetPosition(), dtype=float)
        focus = np.array(camera.GetFocalPoint(), dtype=float)
        up = np.array(camera.GetViewUp(), dtype=float)
        direction = focus - position
        distance = np.linalg.norm(direction)
        direction /= distance
        right = np.cross(direction, up)
        right /= np.linalg.norm(right)
        up /= np.linalg.norm(up)
        visible_height = 2 * distance * np.tan(np.radians(camera.GetViewAngle()) / 2)
        scale = visible_height / max(self.height(), 1)
        move = (-dx * right + dy * up) * scale
        camera.SetPosition(*(position + move))
        camera.SetFocalPoint(*(focus + move))
        self._fit_clipping()
        self.render()

    def zoom_by(self, factor):
        camera = self.renderer.GetActiveCamera()
        position = np.array(camera.GetPosition(), dtype=float)
        focus = np.array(camera.GetFocalPoint(), dtype=float)
        camera.SetPosition(*(focus + (position - focus) * factor))
        self._fit_clipping()
        self.render()

    def _fit_clipping(self):
        """Put the near and far planes around the models again. VTK does not do this when the camera moves,
        so without it zooming or panning cuts away the parts of models that are now outside the old range."""
        self.renderer.ResetCameraClippingRange()

    def _camera_state(self):
        camera = self.renderer.GetActiveCamera()
        return (camera.GetPosition(), camera.GetFocalPoint(), camera.GetViewUp(), camera.GetViewAngle())

    def _set_camera_state(self, state):
        camera = self.renderer.GetActiveCamera()
        camera.SetPosition(*state[0])
        camera.SetFocalPoint(*state[1])
        camera.SetViewUp(*state[2])
        camera.SetViewAngle(state[3])
        self.renderer.ResetCameraClippingRange()

    def reset_view(self):
        """Go back to the view the project was first fitted to, undoing any pan, zoom or turn."""
        if self._home is not None:
            self._set_camera_state(self._home)
            self.render()

    def show_project(self, project, kept=(), cut=()):
        # Redrawing resets the camera in PyVista, so keep the user's view and put it back afterwards.
        saved = self._camera_state()
        kept_ids = {id(m) for m in kept}
        cut_ids = {id(m) for m in cut}
        self.clear()
        self.enable_lightkit()
        self._actors = {}
        self._colours = {}
        self._models = {}
        drawn = {}
        selected = {id(m) for m in project.selection}
        for model in project.models:
            if model.hidden or len(model.mesh.triangles) == 0:
                continue
            if id(model) in kept_ids:
                colour = KEPT_COLOUR
            elif id(model) in cut_ids:
                colour = CUT_COLOUR
            else:
                colour = SELECTED_COLOR if id(model) in selected else DEFAULT_COLOR
            mesh = self._display_for(model, drawn)
            self._actors[id(model)] = self.add_mesh(mesh, color=colour, smooth_shading=True,
                                                    specular=0.3, show_edges=False,
                                                    style="wireframe" if model.wireframe else "surface")
            self._models[id(model)] = model
            self._colours[id(model)] = colour
            self._shaded[id(model)] = "Normals" in mesh.point_data
        self._display_cache = drawn
        self._plane_actors = [self._add_plane(plane, project.models) for plane in project.planes]
        if self._fitted:
            self._set_camera_state(saved)
        elif self._actors:
            self.reset_camera()
            self._fitted = True
            self._home = self._camera_state()
        self.render()

    def _add_plane(self, plane, models):
        """A translucent square through the plane, sized to the models so it can be seen beside them."""
        points = np.vstack([m.mesh.vertices for m in models]) if models else np.zeros((1, 3))
        low, high = points.min(axis=0), points.max(axis=0)
        centre = (low + high) / 2
        size = float((high - low).max()) * 1.5 or 2.0
        index = "xyz".index(plane.axis)
        origin = centre.copy()
        origin[index] = plane.offset
        normal = np.zeros(3)
        normal[index] = 1.0
        square = pv.Plane(center=origin, direction=normal, i_size=size, j_size=size)
        return self.add_mesh(square, color=PLANE_COLOUR, opacity=0.25, show_edges=False, pickable=False)

    def drawn_plane_count(self):
        return len(self._plane_actors)

    def _display_for(self, model, drawn):
        """The drawn polydata for a model, reused from the last redraw whenever its geometry allows.
        Fills `drawn` (keyed by id(model)) with (mesh, display) so the next redraw can reuse it."""
        cached = self._display_cache.get(id(model))
        if cached is not None and cached[0] is model.mesh:
            display = cached[1]
        else:
            display = moved_display(cached[0], cached[1], model.mesh) if cached is not None else None
            if display is None:
                display = build_display(model.mesh)
        drawn[id(model)] = (model.mesh, display)
        return display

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
        # Only the direction changes. The focus point (pan) and the distance (zoom) stay as the user left them.
        direction, up = STANDARD_VIEWS[name]
        camera = self.renderer.GetActiveCamera()
        focus = np.array(camera.GetFocalPoint(), dtype=float)
        distance = np.linalg.norm(np.array(camera.GetPosition(), dtype=float) - focus)
        position = focus + np.array(direction, dtype=float) * distance
        self.camera_position = [tuple(position), tuple(focus), up]
        self._fit_clipping()
        self.render()
