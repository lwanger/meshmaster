"""The 3D view. It only draws what the Project holds; it never changes geometry."""
import numpy as np
import pyvista as pv
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from pyvistaqt import QtInteractor
from vtkmodules.vtkRenderingCore import vtkActor, vtkCellPicker, vtkPolyDataMapper, vtkRenderer

DEFAULT_COLOR = "#b8c4d6"
SELECTED_COLOR = "#f0a040"
# Subtract: kept models use the selected colour, cut models are red.
KEPT_COLOUR = SELECTED_COLOR
CUT_COLOUR = "#d7301f"
PLANE_COLOUR = "#5b8fd6"
PLANE_SELECTED_COLOUR = "#f0a040"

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


def _hex_to_rgb(colour):
    return tuple(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))


class Viewport(QtInteractor):
    # Emitted after a click that did not drag: the model under the mouse (or None), and whether Ctrl was held.
    model_picked = Signal(object, bool)
    plane_picked = Signal(object, bool)
    plane_shift_picked = Signal(object, bool)  # a Shift or Ctrl-Shift click on a plane: only planes change
    MODE_HINT = "Drag a handle. Hold X, Y or Z to keep to that axis; add Shift for the plane across it."
    gizmo_changed = Signal()  # a drag on the on-screen controls moved the selection (on each step and at the end)
    face_picked = Signal(object, int, bool)  # (model, triangle index, Ctrl held), from Shift-click on a model
    face_missed = Signal()  # a Shift-click that found no face

    def __init__(self, parent=None):
        super().__init__(parent)
        # Measurement lines go in a second layer whose depth is cleared first, so a line inside a solid still shows.
        self._overlay = vtkRenderer()
        self._overlay.SetLayer(1)
        self._overlay.SetPreserveColorBuffer(1)
        self._overlay.SetPreserveDepthBuffer(0)
        self.ren_win.SetNumberOfLayers(2)
        self.ren_win.AddRenderer(self._overlay)
        self.gizmo = None  # set by the window: the on-screen move, rotate and scale controls
        self._gizmo_actors = []
        self._gizmo_drag = False
        self._held_letter = None  # X, Y or Z while held: constrains a drag
        self._mode_bar = QWidget(self)
        column = QVBoxLayout(self._mode_bar)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(4)
        bar = QHBoxLayout()
        column.addLayout(bar)
        self.mode_buttons = {}
        group = QButtonGroup(self._mode_bar)
        group.setExclusive(True)
        for label, mode in (("Move", "move"), ("Rotate", "rotate"), ("Scale", "scale")):
            button = QPushButton(label)
            button.setCheckable(True)
            button.setFocusPolicy(Qt.NoFocus)  # keep the keys going to the view
            button.clicked.connect(lambda checked=False, m=mode: self._set_mode(m))
            group.addButton(button)
            bar.addWidget(button)
            self.mode_buttons[label] = button
        # Says what the keys do; while a key is held during a drag, says what the drag is kept to.
        self.mode_hint = QLabel(self.MODE_HINT)
        self.mode_hint.setStyleSheet("background: rgba(255, 255, 255, 200); color: #1d1d1b; padding: 2px 6px;")
        self.mode_hint.setWordWrap(True)  # under the buttons and wrapped, so the right panel never cuts it off
        self.mode_hint.setFixedWidth(270)
        bar.addStretch(1)
        column.addWidget(self.mode_hint)
        self._mode_bar.move(8, 8)
        self._mode_bar.show()
        self._actors = {}
        self._models = {}
        self._press_at = None
        self._press_shift = False
        self._press_ctrl = False
        self._faces = []
        self._measurement = None
        self._measure_actors = []
        self.setFocusPolicy(Qt.StrongFocus)  # so the arrow and zoom keys reach the view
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
        shift = bool(event.modifiers() & Qt.ShiftModifier)  # Shift-click picks a face, even over a handle
        if event.button() == Qt.LeftButton and self.gizmo is not None and not shift:
            if self.gizmo.begin(event.position().x(), event.position().y()):
                self._gizmo_drag = True
                event.accept()
                return
        if event.button() == Qt.RightButton:
            self._pan_from = event.position()
            return
        if event.button() == Qt.LeftButton:
            self._press_at = event.position()
            # Remember Shift as it was pressed: people often let go of Shift before the button.
            self._press_shift = bool(event.modifiers() & Qt.ShiftModifier)
            self._press_ctrl = bool(event.modifiers() & Qt.ControlModifier)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._gizmo_drag:
            shift = bool(event.modifiers() & Qt.ShiftModifier)
            self.gizmo.move(event.position().x(), event.position().y(), letter=self._held_letter, shift=shift)
            self._show_hint(self.gizmo.constraint_text(self._held_letter, shift) or self.MODE_HINT)
            self.gizmo_changed.emit()
            event.accept()
            return
        if self._pan_from is not None and event.buttons() & Qt.RightButton:
            here = event.position()
            self.pan_by(here.x() - self._pan_from.x(), here.y() - self._pan_from.y())
            self._pan_from = here
            return
        super().mouseMoveEvent(event)
        # A left drag turns the camera, which moves the models relative to the planes too.
        self._fit_clipping()

    def mouseReleaseEvent(self, event):
        if self._gizmo_drag and event.button() == Qt.LeftButton:
            self._gizmo_drag = False
            self.gizmo.end()
            self._show_hint(self.MODE_HINT)
            self.gizmo_changed.emit()
            event.accept()
            return
        if event.button() == Qt.RightButton and self._pan_from is not None:
            self._pan_from = None
            return
        if event.button() == Qt.LeftButton and self._press_at is not None:
            press, self._press_at = self._press_at, None
            if (event.position() - press).manhattanLength() < 4:
                ctrl = bool(event.modifiers() & Qt.ControlModifier)
                if self._press_shift:
                    kind, target = self.pick_at(event.position().x(), event.position().y())
                    if kind == "plane":
                        self.plane_shift_picked.emit(target, self._press_ctrl)
                        super().mouseReleaseEvent(event)
                        return
                    model, index = self.pick_face_at(event.position().x(), event.position().y())
                    if model is not None and index >= 0:
                        self.face_picked.emit(model, index, self._press_ctrl)
                    else:
                        self.face_missed.emit()
                    super().mouseReleaseEvent(event)
                    return
                kind, target = self.pick_at(event.position().x(), event.position().y())
                if kind == "plane":
                    self.plane_picked.emit(target, ctrl)
                else:
                    self.model_picked.emit(target, ctrl)
        super().mouseReleaseEvent(event)

    def pick_at(self, x, y):
        """What is drawn under the point (Qt widget coordinates): ("plane", plane), ("model", model) or (None, None)."""
        ratio = self.devicePixelRatioF()
        picker = vtkCellPicker()
        picker.SetTolerance(0.005)
        picker.Pick(x * ratio, (self.height() - y) * ratio, 0, self.renderer)
        actor = picker.GetActor()
        if actor is None:
            return None, None
        for key, plane_actor in self._plane_actors.items():
            if plane_actor is actor:
                return "plane", self._planes[key]
        for key, drawn in self._actors.items():
            if drawn is actor:
                return "model", self._models[key]
        return None, None

    def pick_face_at(self, x, y):
        """The model and triangle index under the point, or (None, None). Only model surfaces are
        picked, so the face highlight itself can never be what was clicked."""
        ratio = self.devicePixelRatioF()
        picker = vtkCellPicker()
        picker.SetTolerance(0.005)
        picker.InitializePickList()
        for drawn in self._actors.values():
            picker.AddPickList(drawn)
        picker.PickFromListOn()
        picker.Pick(x * ratio, (self.height() - y) * ratio, 0, self.renderer)
        actor = picker.GetActor()
        if actor is None:
            return None, None
        for key, drawn in self._actors.items():
            if drawn is actor:
                return self._models[key], int(picker.GetCellId())
        return None, None

    def show_measurement(self, measurement):
        """Draw the measurement lines between two faces, each in its colour. None clears them."""
        self._measurement = measurement
        for actor in self._measure_actors:
            self.remove_actor(actor, reset_camera=False)
        for actor in self._measure_actors:
            self._overlay.RemoveActor(actor)
        self._measure_actors = []
        self._overlay.SetActiveCamera(self.renderer.GetActiveCamera())
        if measurement is not None:
            for distance in measurement.distances:
                start, end = np.asarray(distance.start, dtype=float), np.asarray(distance.end, dtype=float)
                if np.linalg.norm(end - start) > 1e-9:
                    line = pv.Line(start, end)
                else:
                    line = pv.PolyData(np.array([start]))  # touching faces: a dot where they meet
                actor = vtkActor()
                mapper = vtkPolyDataMapper()
                mapper.SetInputData(line)
                mapper.ScalarVisibilityOff()  # one solid colour along the line, not a blend of point colours
                actor.SetMapper(mapper)
                actor.GetProperty().SetColor(*_hex_to_rgb(distance.color))
                actor.GetProperty().SetLineWidth(4)
                actor.GetProperty().SetPointSize(12)
                actor.GetProperty().SetRenderPointsAsSpheres(True)
                actor.GetProperty().SetLighting(False)
                self._overlay.AddActor(actor)
                self._measure_actors.append(actor)
        self.render()

    def show_face_selection(self, faces):
        """Highlight the selected faces (a list of (model, triangle indices))."""
        self._faces = list(faces)
        if getattr(self, "_face_actor", None) is not None:
            self.remove_actor(self._face_actor, reset_camera=False)
            self._face_actor = None
        if not faces:
            self.render()
            return
        points, cells = [], []
        for model, region in faces:
            for corners in np.asarray(model.mesh.vertices)[np.asarray(model.mesh.triangles)[list(region)]]:
                cells += [3, len(points), len(points) + 1, len(points) + 2]
                points += list(corners)
        highlight = pv.PolyData(np.asarray(points, dtype=float), np.asarray(cells))
        self._face_actor = self.add_mesh(highlight, color="#ff5000", opacity=0.5, show_edges=True,
                                         edge_color="#000000", line_width=3, lighting=False,
                                         reset_camera=False)
        # The highlight lies exactly on the surface; push it forward so it isn't hidden by it.
        mapper = self._face_actor.GetMapper()
        mapper.SetResolveCoincidentTopologyToPolygonOffset()
        mapper.SetRelativeCoincidentTopologyPolygonOffsetParameters(-2, -2)
        self.render()

    def pick_model_at(self, x, y):
        """The model drawn under the point (Qt widget coordinates), or None for empty space."""
        kind, target = self.pick_at(x, y)
        return target if kind == "model" else None

    # Keyboard: arrow keys turn the view, Shift with an arrow key pans it, and + and - zoom.
    KEY_TURN_DEGREES = 5.0
    KEY_PAN_PIXELS = 40

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key_X, Qt.Key_Y, Qt.Key_Z):
            self._held_letter = {Qt.Key_X: "x", Qt.Key_Y: "y", Qt.Key_Z: "z"}[key]
        shift = bool(event.modifiers() & Qt.ShiftModifier)
        across = {Qt.Key_Left: -1, Qt.Key_Right: 1}.get(key, 0)
        down = {Qt.Key_Up: -1, Qt.Key_Down: 1}.get(key, 0)
        if across or down:
            if shift:
                self.pan_by(across * self.KEY_PAN_PIXELS, down * self.KEY_PAN_PIXELS)
            else:
                self.turn_by(across * self.KEY_TURN_DEGREES, down * self.KEY_TURN_DEGREES)
            event.accept()
            return
        if key in (Qt.Key_Plus, Qt.Key_Equal):
            self.zoom_by(0.9)
            event.accept()
            return
        if key in (Qt.Key_Minus, Qt.Key_Underscore):
            self.zoom_by(1 / 0.9)
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() in (Qt.Key_X, Qt.Key_Y, Qt.Key_Z) and not event.isAutoRepeat():
            self._held_letter = None
        super().keyReleaseEvent(event)

    def _show_hint(self, text):
        self.mode_hint.setText(text)
        self._mode_bar.adjustSize()

    def _set_mode(self, mode):
        if self.gizmo is not None:
            self.gizmo.set_mode(mode)
            self.show_gizmo()

    def set_gizmo(self, gizmo):
        self.gizmo = gizmo
        self.mode_buttons[{"move": "Move", "rotate": "Rotate", "scale": "Scale"}[gizmo.mode]].setChecked(True)
        self.show_gizmo()

    def _projection(self):
        """World to normalised screen coordinates (-1 to 1), from the camera and the widget's shape. Worked
        out here, not by the render window, so it does not depend on the window's pixel scaling."""
        aspect = self.width() / max(self.height(), 1)
        matrix = self.renderer.GetActiveCamera().GetCompositeProjectionTransformMatrix(aspect, -1.0, 1.0)
        return np.array([[matrix.GetElement(r, c) for c in range(4)] for r in range(4)])

    def to_display(self, point):
        """Widget pixels for a world point."""
        clip = self._projection() @ np.array([point[0], point[1], point[2], 1.0])
        ndc = clip[:3] / clip[3]
        return (ndc[0] + 1) / 2 * self.width(), (1 - ndc[1]) / 2 * self.height()

    def ray(self, x, y):
        """The world ray through widget pixel (x, y): where it starts, and its unit direction."""
        inverse = np.linalg.inv(self._projection())
        nx, ny = 2 * x / self.width() - 1, 1 - 2 * y / self.height()
        near = inverse @ np.array([nx, ny, -1.0, 1.0])
        far = inverse @ np.array([nx, ny, 1.0, 1.0])
        near, far = near[:3] / near[3], far[:3] / far[3]
        direction = far - near
        return near, direction / np.linalg.norm(direction)

    def show_gizmo(self):
        """Draw the handles of the on-screen controls, in the overlay so they show over the solid."""
        for actor in self._gizmo_actors:
            self._overlay.RemoveActor(actor)
        self._gizmo_actors = []
        if self.gizmo is not None:
            for handle in self.gizmo.handles():
                points = np.asarray(handle.polyline, dtype=float)
                mesh = pv.lines_from_points(points) if len(points) > 1 else pv.PolyData(points)
                actor = vtkActor()
                mapper = vtkPolyDataMapper()
                mapper.SetInputData(mesh)
                mapper.ScalarVisibilityOff()
                actor.SetMapper(mapper)
                actor.GetProperty().SetColor(*_hex_to_rgb(handle.colour))
                actor.GetProperty().SetLineWidth(3)
                actor.GetProperty().SetPointSize(14)
                actor.GetProperty().SetRenderPointsAsSpheres(True)
                actor.GetProperty().SetLighting(False)
                self._overlay.AddActor(actor)
                self._gizmo_actors.append(actor)
        self.render()

    def turn_by(self, across_degrees, down_degrees):
        """Turn the camera about its focus: across rotates about the view's up direction, down about its side."""
        camera = self.renderer.GetActiveCamera()
        camera.Azimuth(across_degrees)
        camera.Elevation(down_degrees)
        camera.OrthogonalizeViewUp()
        self._fit_clipping()
        self.render()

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
        self._plane_actors = {}
        self._planes = {}
        self._plane_colours = {}
        for plane in project.planes:
            if plane.hidden:
                continue
            colour = PLANE_SELECTED_COLOUR if any(plane is p for p in project.plane_selection) else PLANE_COLOUR
            self._plane_actors[id(plane)] = self._add_plane(plane, project.models, colour)
            self._planes[id(plane)] = plane
            self._plane_colours[id(plane)] = colour
        # The redraw cleared the scene, including the face highlight and measurement lines: draw them again.
        self._face_actor = None
        self.show_face_selection(self._faces)
        self.show_measurement(self._measurement)  # replaces the lines from before the redraw
        self.show_gizmo()
        if self._fitted:
            self._set_camera_state(saved)
        elif self._actors:
            self.reset_camera()
            self._fitted = True
            self._home = self._camera_state()
        self.render()

    @staticmethod
    def _plane_frame(plane, models):
        """The square's centre on the plane, its size, and its normal, from the models' extent."""
        points = np.vstack([m.mesh.vertices for m in models]) if models else np.zeros((1, 3))
        low, high = points.min(axis=0), points.max(axis=0)
        centre = (low + high) / 2
        size = float((high - low).max()) * 1.5 or 2.0
        normal = plane.normal
        origin = centre - ((centre - plane.origin) @ normal) * normal  # the centre, moved onto the plane
        return origin, size, normal

    @staticmethod
    def _plane_corners(plane, models):
        origin, size, normal = Viewport._plane_frame(plane, models)
        helper = np.array([1.0, 0.0, 0.0]) if abs(normal[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        u = np.cross(normal, helper)
        u /= np.linalg.norm(u)
        v = np.cross(normal, u)
        half = size / 2
        return [origin + su * half * u + sv * half * v for su in (-1, 1) for sv in (-1, 1)]

    def plane_anchor(self, plane, models):
        """The point at the middle of a plane's square."""
        return self._plane_frame(plane, models)[0]

    def _add_plane(self, plane, models, colour):
        """A translucent square through the plane, sized to the models so it can be seen beside them."""
        origin, size, normal = self._plane_frame(plane, models)
        square = pv.Plane(center=origin, direction=normal, i_size=size, j_size=size)
        return self.add_mesh(square, color=colour, opacity=0.25, show_edges=False)

    def point_in_view(self, point):
        """True when the point is inside the visible part of the view, not behind the camera."""
        camera = self.renderer.GetActiveCamera()
        width, height = self.width(), self.height()
        aspect = width / height if width > 0 and height > 0 else 4 / 3  # before the widget has a size
        matrix = camera.GetCompositeProjectionTransformMatrix(aspect, -1, 1)
        m = np.array([[matrix.GetElement(i, j) for j in range(4)] for i in range(4)])
        clip = m @ np.append(np.asarray(point, dtype=float), 1.0)
        if clip[3] <= 0:
            return False
        ndc = clip[:3] / clip[3]
        return bool(np.all(np.abs(ndc[:2]) <= 1))

    def _scene_bounds(self, models, planes):
        """The box around every model and every plane square."""
        points = [m.mesh.vertices for m in models if len(m.mesh.vertices)]
        low = np.vstack(points).min(axis=0)
        high = np.vstack(points).max(axis=0)
        for plane in planes:
            for corner in self._plane_corners(plane, models):
                low = np.minimum(low, corner)
                high = np.maximum(high, corner)
        return low, high

    def scene_in_view(self, models, planes):
        """True when every corner of the scene's box is inside the view."""
        low, high = self._scene_bounds(models, planes)
        corners = [np.array([x, y, z]) for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])]
        return all(self.point_in_view(c) for c in corners)

    def frame_scene(self, models, planes):
        """If the models or planes are not all in view, move the camera back until they are, keeping the view direction."""
        if not models and not planes:
            return
        if self.scene_in_view(models, planes):
            return
        low, high = self._scene_bounds(models, planes)
        centre = (low + high) / 2
        radius = max(float(np.linalg.norm(high - low)) / 2, 1e-6)
        camera = self.renderer.GetActiveCamera()
        position = np.array(camera.GetPosition(), dtype=float)
        focal = np.array(camera.GetFocalPoint(), dtype=float)
        direction = position - focal
        norm = np.linalg.norm(direction)
        direction = direction / norm if norm > 0 else np.array([0.0, 0.0, 1.0])
        # The scene must fit both ways: a tall, narrow view is limited by its horizontal angle.
        vertical = np.radians(camera.GetViewAngle()) / 2
        width, height = self.width(), self.height()
        aspect = width / height if width > 0 and height > 0 else 4 / 3
        horizontal = np.arctan(np.tan(vertical) * aspect)
        distance = radius / np.sin(min(vertical, horizontal)) * 1.1
        camera.SetFocalPoint(*centre)
        camera.SetPosition(*(centre + direction * distance))
        self._fit_clipping()
        self.render()

    def drawn_plane_count(self):
        return len(self._plane_actors)

    def plane_colour_of(self, plane):
        return self._plane_colours.get(id(plane))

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
        """The unit direction from the focus point toward the camera (the opposite of the way it looks). The
        on-screen controls use it only as the normal of the plane facing the view, where the sign does not matter."""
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
