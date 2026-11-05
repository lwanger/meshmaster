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
    # Emitted after a click that did not drag: the model under the mouse (or None), and whether Ctrl was held.
    model_picked = Signal(object, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._actors = {}
        self._models = {}
        self._press_at = None
        self._colours = {}
        self._shaded = {}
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
        self.render()

    def zoom_by(self, factor):
        camera = self.renderer.GetActiveCamera()
        position = np.array(camera.GetPosition(), dtype=float)
        focus = np.array(camera.GetFocalPoint(), dtype=float)
        camera.SetPosition(*(focus + (position - focus) * factor))
        self.render()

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
            mesh = to_polydata(model.mesh.vertices, model.mesh.triangles)
            # Normals split at sharp edges (30 degrees) so flat faces and rounded parts both shade well.
            mesh = mesh.compute_normals(cell_normals=False, feature_angle=30, split_vertices=True)
            self._actors[id(model)] = self.add_mesh(mesh, color=colour, smooth_shading=True,
                                                    specular=0.3, show_edges=False,
                                                    style="wireframe" if model.wireframe else "surface")
            self._models[id(model)] = model
            self._colours[id(model)] = colour
            self._shaded[id(model)] = "Normals" in mesh.point_data
        if self._fitted:
            self._set_camera_state(saved)
        elif self._actors:
            self.reset_camera()
            self._fitted = True
            self._home = self._camera_state()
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
        # Only the direction changes. The focus point (pan) and the distance (zoom) stay as the user left them.
        direction, up = STANDARD_VIEWS[name]
        camera = self.renderer.GetActiveCamera()
        focus = np.array(camera.GetFocalPoint(), dtype=float)
        distance = np.linalg.norm(np.array(camera.GetPosition(), dtype=float) - focus)
        position = focus + np.array(direction, dtype=float) * distance
        self.camera_position = [tuple(position), tuple(focus), up]
        self.render()
