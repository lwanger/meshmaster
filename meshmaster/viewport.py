"""The 3D view. It only draws what the Project holds; it never changes geometry."""
from contextlib import contextmanager

import numpy as np
import pyvista as pv
from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from pyvistaqt import QtInteractor
from vtkmodules.vtkCommonCore import vtkIdList, vtkPoints
from vtkmodules.vtkCommonDataModel import vtkPlane, vtkStaticCellLocator
from vtkmodules.vtkCommonMath import vtkMatrix4x4
from vtkmodules.vtkFiltersGeneral import vtkContourTriangulator
from vtkmodules.vtkRenderingCore import vtkActor, vtkBillboardTextActor3D, vtkPolyDataMapper, vtkRenderer

from meshmaster import colors, geometry, settings, solids, theme
from meshmaster.faces import flat_face
from meshmaster.mark_layer import MarkLayer
from meshmaster.measure import face_item
from meshmaster.model import SavedView
from meshmaster.render import camera_data, photo_surface

# New code should read theme.current; these names stay for existing imports.
DEFAULT_COLOR = theme.LIGHT.model
SELECTED_COLOR = theme.LIGHT.selected
# Subtract: kept models use the selected color, cut models are red.
KEPT_COLOR = theme.LIGHT.kept
CUT_COLOR = theme.LIGHT.cut
PLANE_COLOR = theme.LIGHT.plane
PLANE_SELECTED_COLOR = theme.LIGHT.plane_selected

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


def move_display(display, matrix):
    """Move a drawn mesh by the matrix its geometry was moved by, in place, so nothing is worked out again.
    The drawn normals turn with it. Returns False, leaving the drawing untouched, when the matrix does not
    keep the shape (a stretch): the 30-degree shading splits can then differ, so it must be drawn afresh."""
    if not geometry.is_similarity(matrix):
        return False
    linear = matrix[:3, :3]
    turn = linear / abs(np.linalg.det(linear)) ** (1.0 / 3.0)
    display.points = np.asarray(display.points, dtype=float) @ linear.T + matrix[:3, 3]
    if "Normals" in display.point_data:
        display.point_data["Normals"] = np.asarray(display.point_data["Normals"], dtype=float) @ turn.T
    if geometry.reflects(matrix):  # a mirror reverses the triangles, as the geometry's own were
        faces = np.asarray(display.faces).reshape(-1, 4).copy()
        faces[:, [2, 3]] = faces[:, [3, 2]]
        display.faces = faces.ravel()
    display.Modified()
    return True


def _cap(data, origin, normal):
    """The cut of a drawn model by a plane, filled: polydata of triangles in the plane, or None if the plane
    misses the model or the cut does not close."""
    outline = pv.wrap(data).slice(normal=tuple(normal), origin=tuple(origin))
    if outline.n_points == 0:
        return None
    fill = vtkContourTriangulator()
    fill.SetInputData(outline)
    fill.TriangulationErrorDisplayOff()
    fill.Update()
    cap = pv.wrap(fill.GetOutput())
    return cap if cap.n_cells else None


def _segment_gap(point, a, b):
    """Distance on screen from a point to the segment a-b."""
    along = b - a
    length = float(np.dot(along, along))
    t = 0.0 if length == 0 else min(1.0, max(0.0, float(np.dot(point - a, along)) / length))
    return float(np.linalg.norm(point - (a + t * along)))


def _handle_shapes(handle):
    """What is drawn for a handle: a list of (polydata, filled)."""
    points = np.asarray(handle.polyline, dtype=float)
    if len(points) == 1:
        return [(pv.PolyData(points), True)]
    if handle.kind == "square":
        quad = pv.PolyData(points[:4], np.array([4, 0, 1, 2, 3]))
        return [(quad, True), (pv.lines_from_points(points), False)]
    shapes = [(pv.lines_from_points(points), False)]
    if handle.kind in ("arrow", "arm"):
        base, tip = points[0], points[-1]
        length = float(np.linalg.norm(tip - base))
        direction = (tip - base) / length if length > 0 else np.array([0.0, 0.0, 1.0])
        if handle.kind == "arrow":
            # The head sits on the last part of the line, so grabbing it is grabbing the handle.
            shapes = [(pv.lines_from_points(np.array([base, tip - direction * length * 0.18])), False)]
            head = pv.Cone(center=tip - direction * length * 0.09, direction=direction, height=length * 0.18,
                           radius=length * 0.06, resolution=16)
        else:
            head = pv.Cube(center=tip, x_length=length * 0.1, y_length=length * 0.1, z_length=length * 0.1)
        shapes.append((head.triangulate(), True))
    return shapes


def _hex_to_rgb(color):
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _without_keys(event):
    """The mouse event as if no key were held: VTK gives a Shift-drag another meaning."""
    return QMouseEvent(event.type(), event.position(), event.globalPosition(), event.button(), event.buttons(),
                       Qt.NoModifier)


class Viewport(QtInteractor):
    _hold = 0  # redraws are held while this is above zero; see batch()
    _render_wanted = False
    render_count = 0  # how many times the view has really been redrawn

    # Emitted after a click that did not drag: the model under the mouse (or None), and whether Ctrl was held.
    model_picked = Signal(object, bool)
    plane_picked = Signal(object, bool)
    plane_shift_picked = Signal(object, bool)  # a Shift or Ctrl-Shift click on a plane: only planes change
    MODE_HINT = "Drag an arrow to move along it, a square to slide in that plane. Tap X, Y or Z to lock an axis."
    MODE_HINTS = {
        "move": MODE_HINT,
        "rotate": "Drag a ring to turn about its axis, the outer ring to turn in the view. Tap X, Y or Z to lock.",
        "scale": "Drag an arm to stretch along it, a square for that plane, the middle for all three. "
                 "Tap X, Y or Z to lock.",
        "reshape": "Drag an end to reshape the selection. Hold Ctrl for steps. Esc during a drag takes it back.",
        "push": "Click a face, then drag its arrow to pull the face out or push it in. Hold Ctrl for steps.",
    }
    gizmo_changed = Signal()  # a drag on the on-screen controls moved the selection (on each step and at the end)
    face_picked = Signal(object, int, bool)  # (model, triangle index, Ctrl held), from Shift-click on a model
    face_missed = Signal()  # a Shift-click that found no face
    vertex_picked = Signal(object, int, bool)  # (model, vertex index, Ctrl held), from a click in the Vertices filter
    vertex_missed = Signal(bool)  # a click in the Vertices filter with no corner near it (Ctrl held)
    edge_picked = Signal(object, int, bool)  # (model, edge index in its solid, Ctrl held): Chamfer or fillet tool
    edge_loop_picked = Signal(object, int, bool)  # the same, for a double-click: the whole loop the edge is in
    edge_missed = Signal(bool)  # a click in the Chamfer or fillet tool with no edge near it (Ctrl held)
    EDGE_PIXELS = 10  # how near the pointer an edge must be, on screen, to be picked
    split_point_picked = Signal(object, object, str)  # (model, point, "corner" or "edge"): Split a face tool
    split_point_missed = Signal()  # a click in the Split a face tool with no corner or edge near it
    SNAP_PIXELS = 12  # how near a corner or an edge a click must be to give a point to split a face at
    photo_point_picked = Signal(object)  # a point on the photo being resized by two points
    photo_point_missed = Signal()  # a click beside that photo
    pick_filter_changed = Signal(str)
    pivot_picked = Signal(object, str)  # (point, what it is), from a click while waiting_for_pivot
    # What a plain click picks. "any": the model or plane in front, and Shift-click picks a face, as always.
    PICK_FILTERS = (("any", "Any"), ("models", "Models"), ("faces", "Faces"), ("vertices", "Vertices"),
                    ("planes", "Planes"))
    _section = None  # (a point on the section plane, the normal pointing to the side that is shown), or None
    VERTEX_PIXELS = 12  # how near the pointer a corner must be, on screen, to be picked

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
        self._dragged = []  # what is drawn that a handle drag is moving by its matrix
        self._styles = {}
        self._plane_actors, self._planes, self._plane_colors = {}, {}, {}
        self._gizmo_actors = []
        self._gizmo_drag = False
        self.click_picks_faces = False
        self.waiting_for_pivot = False  # set while Picked point waits: the next click gives the pivot
        self.click_picks_edges = False  # set by the Chamfer or fillet tool: a click picks an edge of a solid
        self.click_picks_split_points = False  # set by the Split a face tool: a click gives a point on an outline
        self.click_picks_photo_points = None  # set by the Plane tool: the plane whose photo a click gives a point on
        self._photo_point_actors = []
        self._split_actor = None
        self._split_count = 0
        self._array_actors = []  # the copies an array would make, in wireframe (see show_array_preview)
        self._preview_hidden = []  # the models' drawings hidden while the Reduce preview shows
        self._array_axis_actor = None
        self._hover_edge = (None, None)
        self._hover_edge_actor = None
        self._edge_actor = None
        self._edge_count = 0  # set by the Measure tool: a plain click picks a face, as Shift-click does
        # The handles' key hint, in the corner of the view. Shown only while a tool with handles is active;
        # while a key is held during a drag, it says what the drag is kept to.
        self._mode_bar = QWidget(self)
        column = QVBoxLayout(self._mode_bar)
        column.setContentsMargins(0, 0, 0, 0)
        self.mode_hint = QLabel(self.MODE_HINT)
        self.mode_hint.setStyleSheet(theme.mode_hint_style())
        self.mode_hint.setWordWrap(True)
        self.mode_hint.setFixedWidth(270)
        column.addWidget(self.mode_hint)
        self.lock_label = QLabel("")  # "Locked to X", in the axis color, while a lock is on
        self.lock_label.setVisible(False)
        column.addWidget(self.lock_label, alignment=Qt.AlignLeft)
        # The drag's readout follows the pointer: "ΔX 12.50 mm", "37.5° about Z", "X 40.00 mm (×1.33)".
        self.readout_label = QLabel("", self)
        self.readout_label.setVisible(False)
        self._sweep_actor = None
        self._measure_labels = []
        self._measure_label_actors = []
        self._measure_unit = ""
        self._mode_bar.hide()
        # The pick filter, along the top of the view.
        self.pick_filter = "any"
        self._filter_bar = QWidget(self)
        chips = QHBoxLayout(self._filter_bar)
        chips.setContentsMargins(0, 0, 0, 0)
        chips.setSpacing(0)
        self._filter_buttons = {}
        group = QButtonGroup(self._filter_bar)
        group.setExclusive(True)
        for name, label in self.PICK_FILTERS:
            button = QPushButton(label)
            button.setCheckable(True)
            button.setFocusPolicy(Qt.NoFocus)  # keys stay with the view
            button.setToolTip("What a click picks. Tab steps through these.")
            button.clicked.connect(lambda checked=False, n=name: self.set_pick_filter(n))
            group.addButton(button)
            chips.addWidget(button)
            self._filter_buttons[name] = button
        self._filter_buttons["any"].setChecked(True)
        self._filter_bar.adjustSize()
        self._filter_bar.show()
        self._hover = (None, None)
        self._hover_actor = None
        self._hover_at = None
        self._hover_timer = QTimer(self)
        self._hover_timer.setSingleShot(True)
        self._hover_timer.setInterval(40)  # pick once the pointer pauses, not on every move
        self._hover_timer.timeout.connect(self._update_hover)
        self._vertex_actor = None
        self._vertex_count = 0
        self.setMouseTracking(True)
        self._actors = {}
        self._models = {}
        self._press_at = None
        self._press_shift = False
        self._press_ctrl = False
        self._faces = []
        self._measurement = None
        self._measure_actors = []
        self.setFocusPolicy(Qt.StrongFocus)  # so the arrow and zoom keys reach the view
        self._colors = {}
        self._looks = {}  # id(model) -> (color, opacity, outlined) as drawn, so only a change is set again
        self._shaded = {}
        self._display_cache = {}
        self._pan_from = None
        self._turning = False
        self._fitted = False
        self._home = None
        self.enable_lightkit()
        # Orientation marker in the corner. It follows the camera, so it stays correct after rotation.
        self.add_axes(xlabel="X", ylabel="Y", zlabel="Z",
                      x_color="red", y_color="green", z_color="blue",
                      line_width=3, interactive=False)
        self.marks = MarkLayer(self)  # what the person draws over the view for the assistant

    @property
    def overlay(self):
        """The renderer for what is drawn over everything else."""
        return self._overlay

    # ---- the pick filter ---------------------------------------------------

    def pick_filter_names(self):
        return [name for name, _ in self.PICK_FILTERS]

    def filter_button(self, name):
        return self._filter_buttons[name]

    def set_pick_filter(self, name):
        if name not in self._filter_buttons:
            raise ValueError(f"unknown pick filter {name!r}")
        changed = name != self.pick_filter
        self.pick_filter = name
        self._filter_buttons[name].setChecked(True)
        if name != "vertices":
            self._set_hover(None, None)
        if changed:
            self.pick_filter_changed.emit(name)

    def step_pick_filter(self, step):
        names = self.pick_filter_names()
        self.set_pick_filter(names[(names.index(self.pick_filter) + step) % len(names)])

    def focusNextPrevChild(self, forward):
        return False  # Tab steps the pick filter instead of moving the focus out of the view

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._filter_bar.adjustSize()
        self._filter_bar.move(max(8, (self.width() - self._filter_bar.width()) // 2), 8)
        self._place_mode_bar()
        self.marks.bar.fit_parent()
        if self.marks.marks:
            self.marks.redraw()  # they stay on the same part of the model

    def _place_mode_bar(self):
        """Put the handles' key hint in the corner, or below the pick filter when the view is too narrow for both."""
        beside = 8 + self.mode_hint.width() + 8 <= self._filter_bar.x()
        self._mode_bar.move(8, 8 if beside else self._filter_bar.geometry().bottom() + 7)

    def pick_vertex_at(self, x, y):
        """The model and vertex index of the corner nearest the point, if one is within VERTEX_PIXELS on
        screen; otherwise (None, None). Only corners of the triangle under the point are considered."""
        model, triangle = self.pick_face_at(x, y)
        if model is None or triangle < 0:
            return None, None
        corners = np.asarray(model.mesh.triangles)[triangle]
        points = np.asarray(model.mesh.vertices, dtype=float)[corners]
        gaps = [np.hypot(*np.subtract(self.to_display(point), (x, y))) for point in points]
        nearest = int(np.argmin(gaps))
        if gaps[nearest] > self.VERTEX_PIXELS:
            return None, None
        return model, int(corners[nearest])

    def hover_vertex(self):
        """The corner the dot is on, before a click in the Vertices filter: (model, index) or (None, None)."""
        return self._hover

    def _update_hover(self):
        if self.click_picks_edges and self._hover_at is not None:
            self._set_hover_edge(*self.pick_edge_at(*self._hover_at))
            return
        if self.pick_filter != "vertices" or self._hover_at is None:
            self._set_hover(None, None)
            return
        self._set_hover(*self.pick_vertex_at(*self._hover_at))

    # ---- edges of solids: the Chamfer or fillet tool -------------------------------

    def pick_edge_at(self, x, y):
        """The model and edge index (in its solid) nearest the pointer on screen, among the edges of the face
        under the pointer, if within EDGE_PIXELS; else (None, None). Edges behind the model are never picked."""
        model, triangle = self.pick_face_at(x, y)
        if model is None or triangle < 0:
            return None, None
        try:
            solid = solids.solid_of(model.mesh)
        except ValueError:
            return None, None
        index_of = {edge: i for i, edge in enumerate(solid.edges())}
        best, best_gap = None, self.EDGE_PIXELS
        for edge in solid.face_at_triangle(triangle).edges():
            index = index_of.get(edge)
            if index is None:
                continue
            points = [np.asarray(self.to_display(p), dtype=float) for p in solid.edge_points(index)]
            gap = min(_segment_gap(np.array([x, y], dtype=float), a, b) for a, b in zip(points, points[1:]))
            if gap <= best_gap:
                best, best_gap = index, gap
        return (model, best) if best is not None else (None, None)

    def split_point_at(self, x, y):
        """A point to split a face at, from a click: the corner of the face under the pointer nearest it, or
        failing that the nearest place along one of the face's edges, if within SNAP_PIXELS on screen.
        (model, point, "corner" or "edge"), or None."""
        model, triangle = self.pick_face_at(x, y)
        if model is None or triangle < 0:
            return None
        try:
            solid = solids.solid_of(model.mesh)
        except ValueError:
            return None
        face = solid.face_at_triangle(triangle)
        pointer = np.array([x, y], dtype=float)

        def gap(point):
            return float(np.linalg.norm(np.asarray(self.to_display(point), dtype=float) - pointer))

        corners = [np.array(tuple(v), dtype=float) for v in face.vertices()]
        if corners:
            corner = min(corners, key=gap)
            if gap(corner) <= self.SNAP_PIXELS:
                return model, corner, "corner"
        corners_3d = np.asarray(model.mesh.vertices, dtype=float)[np.asarray(model.mesh.triangles)[triangle]]
        hit = self._ray_triangle_point(x, y, corners_3d)
        if hit is None:
            return None
        along = [np.array(tuple(edge.closest_point(tuple(hit))), dtype=float) for edge in face.edges()]
        if along:
            point = min(along, key=gap)
            if gap(point) <= self.SNAP_PIXELS:
                return model, point, "edge"
        return None

    def _ray_triangle_point(self, x, y, corners):
        """Where the ray through pixel (x, y) meets the plane of a triangle."""
        near, far = (np.asarray(p, dtype=float) for p in self._ray_ends(x, y))
        normal = np.cross(corners[1] - corners[0], corners[2] - corners[0])
        direction = far - near
        denominator = float(np.dot(normal, direction))
        if abs(denominator) < 1e-12:
            return None
        return near + float(np.dot(normal, corners[0] - near)) / denominator * direction

    def show_split_points(self, points):
        """Dots on the points picked to split a face at, and the line between two of them."""
        if self._split_actor is not None:
            for actor in self._split_actor:
                self._overlay.RemoveActor(actor)
        self._split_actor = None
        self._split_count = len(points)
        if points:
            actors = [self._dots(points, theme.current.selected, 12)]
            if len(points) == 2:
                actors.append(self._lines([np.asarray(points, dtype=float)], theme.current.selected, 3))
            self._split_actor = actors
        self.render()

    def photo_point_at(self, x, y, plane):
        """Where a click at widget pixel (x, y) falls on a plane's photo, whatever is in front of it, or None when it
        is beside the photo."""
        start, direction = self.ray(x, y)
        slant = float(direction @ plane.normal)
        if abs(slant) < 1e-9:
            return None
        point = start + float((plane.origin - start) @ plane.normal) / slant * direction
        photo, offset = plane.photo, point - plane.origin
        inside = (abs(offset @ np.asarray(photo.across)) <= photo.width / 2
                  and abs(offset @ np.asarray(photo.up)) <= photo.height / 2)
        return point if inside else None

    def show_photo_points(self, points):
        """Dots on the points picked on a photo, and the line between two of them."""
        for actor in self._photo_point_actors:
            self._overlay.RemoveActor(actor)
        self._photo_point_actors = []
        if points:
            self._photo_point_actors.append(self._dots(points, theme.current.selected, 12))
        if len(points) == 2:
            self._photo_point_actors.append(self._lines([points], theme.current.selected, 3))
        self.render()

    def preview_photo(self, plane, photo=None, middle=None):
        """Show the photo on a plane with the size, turn and opacity of `photo`, while they are being chosen, and with
        its middle at `middle` when that would move too; None shows it as it is. The project is not changed."""
        actor = self._plane_actors.get(id(plane))
        photo = photo or plane.photo
        if actor is not None and photo is not None:
            pv.wrap(actor.GetMapper().GetInput()).points = photo.corners(plane.origin if middle is None else middle)
            actor.GetProperty().SetOpacity(photo.opacity)
            self._fit_clipping()
            self.render()

    def show_array_preview(self, models, layout):
        """Wireframe copies of the models where an array would put them, and its axis, from a layout made by
        Project.array_layout or array_around_layout. None (or no models) takes the preview away."""
        self.clear_array_preview(render=False)
        if layout and models:
            matrices = list(layout["copies"]) + ([layout["original"]] if layout["original"] is not None else [])
            color = _hex_to_rgb(theme.current.selected)
            corners = []
            for model in models:
                if model.hidden or not len(model.mesh.triangles):
                    continue
                cached = self._display_cache.get(id(model))
                display = cached[1] if cached is not None and cached[0] is model.mesh else build_display(model.mesh)
                low, high = model.mesh.vertices.min(axis=0), model.mesh.vertices.max(axis=0)
                box = np.array([[x, y, z] for x in (low[0], high[0]) for y in (low[1], high[1])
                                for z in (low[2], high[2])])
                corners.append(box)
                for matrix in matrices:
                    actor, mapper = vtkActor(), vtkPolyDataMapper()
                    mapper.SetInputData(display)
                    mapper.ScalarVisibilityOff()
                    actor.SetMapper(mapper)
                    user = vtkMatrix4x4()
                    for r in range(4):
                        for c in range(4):
                            user.SetElement(r, c, float(matrix[r, c]))
                    actor.SetUserMatrix(user)
                    prop = actor.GetProperty()
                    prop.SetRepresentationToWireframe()
                    prop.SetColor(*color)
                    prop.SetOpacity(0.6)
                    prop.SetLighting(False)
                    actor.PickableOff()
                    self.renderer.AddActor(actor)
                    self._array_actors.append(actor)
                    corners.append(box @ matrix[:3, :3].T + matrix[:3, 3])
            if layout.get("axis_point") is not None and corners:
                point = np.asarray(layout["axis_point"], dtype=float)
                direction = np.asarray(layout["axis_direction"], dtype=float)
                along = (np.vstack(corners) - point) @ direction
                margin = 0.25 * max(float(np.ptp(np.vstack(corners), axis=0).max()), 1e-6)
                ends = [point + (float(along.min()) - margin) * direction,
                        point + (float(along.max()) + margin) * direction]
                axis_color = getattr(theme.current, "axis_" + "xyz"[int(np.argmax(np.abs(direction)))])
                self._array_axis_actor = self._lines([np.array(ends)], axis_color, 3)
        self.render()

    def show_mesh_preview(self, meshes, originals=(), opacity=0.45, lines=1.0, color=(0.55, 0.75, 1.0)):
        """The meshes given, where they are, as a see-through shape with its edges drawn in dark lines (for the
        Reduce tool). The `originals` are hidden while the preview shows, and shown again when it is taken away.
        `opacity` and `color` are of the shape, `lines` is the opacity of its edges. None or [] takes it away."""
        self.clear_array_preview(render=False)
        for model in originals or ():
            actor = self._actors.get(id(model))
            if actor is not None and actor.GetVisibility():
                actor.SetVisibility(False)
                self._preview_hidden.append(actor)
        edge = (0.08, 0.08, 0.1)
        for mesh in meshes or []:
            if not len(mesh.triangles):
                continue
            display = build_display(mesh)
            for representation, color, alpha, lighting in (
                    ("surface", color, opacity, True),
                    ("wireframe", edge, lines, False)):
                actor, mapper = vtkActor(), vtkPolyDataMapper()
                mapper.SetInputData(display)
                mapper.ScalarVisibilityOff()
                actor.SetMapper(mapper)
                prop = actor.GetProperty()
                if representation == "wireframe":
                    prop.SetRepresentationToWireframe()
                else:
                    prop.SetRepresentationToSurface()
                prop.SetColor(*color)
                prop.SetOpacity(alpha)
                prop.SetLighting(lighting)
                actor.PickableOff()
                self.renderer.AddActor(actor)
                self._array_actors.append(actor)
        self.render()

    def show_reshape_preview(self, reshaped):
        """The selected models as a bend, taper or twist would leave them: a list of (model, mesh), or None."""
        self.show_mesh_preview([mesh for _, mesh in reshaped or ()], originals=[model for model, _ in reshaped or ()],
                               opacity=1.0, lines=0.15)

    def clear_array_preview(self, render=True):
        for actor in self._array_actors:
            self.renderer.RemoveActor(actor)
        self._array_actors = []
        for actor in self._preview_hidden:
            actor.SetVisibility(True)
        self._preview_hidden = []
        if self._array_axis_actor is not None:
            self._overlay.RemoveActor(self._array_axis_actor)
            self._array_axis_actor = None
        if render:
            self.render()

    def array_preview_count(self):
        """How many wireframe copies the array preview shows (each selected model counts once per copy)."""
        return len(self._array_actors)

    def array_axis_shown(self):
        return self._array_axis_actor is not None

    def split_marker_count(self):
        return self._split_count

    def hover_edge(self):
        """The edge lit up under the pointer in the Chamfer or fillet tool: (model, index) or (None, None)."""
        return self._hover_edge

    def _set_hover_edge(self, model, index):
        if (model, index) == self._hover_edge:
            return
        self._hover_edge = (model, index)
        if self._hover_edge_actor is not None:
            self._overlay.RemoveActor(self._hover_edge_actor)
            self._hover_edge_actor = None
        if model is not None:
            points = solids.solid_of(model.mesh).edge_points(index)
            self._hover_edge_actor = self._lines([points], theme.current.face_highlight, 4)
        self.render()

    def show_edge_selection(self, edges):
        """Draw the selected edges thick, in the selection color."""
        if self._edge_actor is not None:
            self._overlay.RemoveActor(self._edge_actor)
            self._edge_actor = None
        self._edge_count = len(edges)
        if edges:
            lines = [solids.solid_of(e.model.mesh).edge_points(e.index) for e in edges]
            self._edge_actor = self._lines(lines, theme.current.selected, 6)
        self.render()

    def edge_marker_count(self):
        return self._edge_count

    def _lines(self, polylines, color, width):
        mesh = pv.PolyData()
        for points in polylines:
            mesh = mesh.merge(pv.lines_from_points(np.asarray(points, dtype=float))) if mesh.n_points else \
                pv.lines_from_points(np.asarray(points, dtype=float))
        actor = vtkActor()
        mapper = vtkPolyDataMapper()
        mapper.SetInputData(mesh)
        mapper.ScalarVisibilityOff()
        actor.SetMapper(mapper)
        actor.GetProperty().SetColor(*_hex_to_rgb(color))
        actor.GetProperty().SetLineWidth(width)
        actor.GetProperty().SetLighting(False)
        actor.PickableOff()
        self._overlay.SetActiveCamera(self.renderer.GetActiveCamera())
        self._overlay.AddActor(actor)
        return actor

    def _set_hover(self, model, index):
        if (model, index) == self._hover:
            return
        self._hover = (model, index)
        if self._hover_actor is not None:
            self._overlay.RemoveActor(self._hover_actor)
            self._hover_actor = None
        if model is not None:
            self._hover_actor = self._dots([model.mesh.vertices[index]], theme.current.face_highlight, 14)
        self.render()

    def show_vertex_selection(self, vertices):
        """Draw a dot on each selected corner (a list of Vertex)."""
        if self._vertex_actor is not None:
            self._overlay.RemoveActor(self._vertex_actor)
            self._vertex_actor = None
        self._vertex_count = len(vertices)
        if vertices:
            points = [np.asarray(v.model.mesh.vertices[v.index], dtype=float) for v in vertices]
            self._vertex_actor = self._dots(points, theme.current.selected, 12)
        self.render()

    def vertex_marker_count(self):
        return self._vertex_count

    def _dots(self, points, color, size):
        actor = vtkActor()
        mapper = vtkPolyDataMapper()
        mapper.SetInputData(pv.PolyData(np.asarray(points, dtype=float)))
        mapper.ScalarVisibilityOff()
        actor.SetMapper(mapper)
        actor.GetProperty().SetColor(*_hex_to_rgb(color))
        actor.GetProperty().SetPointSize(size)
        actor.GetProperty().SetRenderPointsAsSpheres(True)
        actor.GetProperty().SetLighting(False)
        actor.PickableOff()
        self._overlay.SetActiveCamera(self.renderer.GetActiveCamera())
        self._overlay.AddActor(actor)
        return actor

    def axis_labels(self):
        actor = self.renderer.axes_actor
        return (actor.GetXAxisLabelText(), actor.GetYAxisLabelText(), actor.GetZAxisLabelText())

    def axis_marker_enabled(self):
        widget = self.renderer.axes_widget
        return widget is not None and bool(widget.GetEnabled())

    # Left drag rotates (VTK default). Right drag pans and the wheel zooms, handled here
    # so they do not depend on VTK's own button mapping.

    def mousePressEvent(self, event):
        if self.marks.on and event.button() == Qt.LeftButton and event.modifiers() & Qt.ShiftModifier:
            self._turning = True  # Shift-drag turns the view while marking up
            super().mousePressEvent(_without_keys(event))
            return
        if self.marks.on and event.button() == Qt.LeftButton:
            self.marks.press(event.position().x(), event.position().y())
            event.accept()
            return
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

    def mouseDoubleClickEvent(self, event):
        """In the Chamfer or fillet tool a double-click on an edge takes the whole loop it belongs to (the rim of
        a hole); Ctrl adds the loop to the edges already selected."""
        if self.marks.on:  # the second press of two quick strokes
            self.mousePressEvent(event)
            return
        if self.click_picks_edges and event.button() == Qt.LeftButton:
            model, index = self.pick_edge_at(event.position().x(), event.position().y())
            if model is not None:
                self._press_at = None
                self.edge_loop_picked.emit(model, index, bool(event.modifiers() & Qt.ControlModifier))
                event.accept()
                return
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event):
        if self._turning:
            super().mouseMoveEvent(_without_keys(event))
            self._fit_clipping()
            return
        if self.marks.on and self._pan_from is None and not self._gizmo_drag:
            if self.marks.dragging:
                self.marks.drag(event.position().x(), event.position().y())
            event.accept()
            return
        if self._gizmo_drag:
            snap = bool(event.modifiers() & Qt.ControlModifier)  # Ctrl: move, turn or scale in steps
            self.gizmo.move(event.position().x(), event.position().y(), snap=snap)
            self._show_readout(event.position())
            self._show_drag()  # only the matrix on what is drawn changes; the window is not refreshed
            event.accept()
            return
        if not event.buttons() and self.gizmo is not None and self.gizmo.mode is not None:
            if self.gizmo.hover(event.position().x(), event.position().y()):
                self.show_gizmo()
        if (self.pick_filter == "vertices" or self.click_picks_edges) and not event.buttons():
            self._hover_at = (event.position().x(), event.position().y())
            self._hover_timer.start()
        if self._pan_from is not None and event.buttons() & Qt.RightButton:
            here = event.position()
            self.pan_by(here.x() - self._pan_from.x(), here.y() - self._pan_from.y())
            self._pan_from = here
            return
        super().mouseMoveEvent(event)
        # A left drag turns the camera, which moves the models relative to the planes too.
        self._fit_clipping()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._turning:
            self._turning = False
            super().mouseReleaseEvent(_without_keys(event))
            return
        if event.button() == Qt.LeftButton and self.marks.dragging:
            self.marks.release(event.position().x(), event.position().y())
            event.accept()
            return
        if self._gizmo_drag and event.button() == Qt.LeftButton:
            self._finish_drag()
            event.accept()
            return
        if event.button() == Qt.RightButton and self._pan_from is not None:
            self._pan_from = None
            return
        if event.button() == Qt.LeftButton and self._press_at is not None:
            press, self._press_at = self._press_at, None
            if (event.position() - press).manhattanLength() < 4:
                ctrl = bool(event.modifiers() & Qt.ControlModifier)
                self._click(event.position().x(), event.position().y(), ctrl)
        super().mouseReleaseEvent(event)

    def _click(self, x, y, ctrl):
        """A click that did not drag, picked by the filter. In Any, Shift-click (and the Measure tool's plain
        click) picks a face, or a plane; Ctrl adds to the selection in every filter."""
        if self.waiting_for_pivot:
            found = self.pivot_at(x, y, ctrl=self._press_ctrl)
            if found is not None:
                self.pivot_picked.emit(*found)
            return
        if self.click_picks_photo_points is not None:
            point = self.photo_point_at(x, y, self.click_picks_photo_points)
            if point is None:
                self.photo_point_missed.emit()
            else:
                self.photo_point_picked.emit(point)
            return
        if self.click_picks_split_points:
            found = self.split_point_at(x, y)
            if found is None:
                self.split_point_missed.emit()
            else:
                self.split_point_picked.emit(*found)
            return
        if self.click_picks_edges:
            model, index = self.pick_edge_at(x, y)
            if model is not None:
                self.edge_picked.emit(model, index, ctrl)
            else:
                self.edge_missed.emit(ctrl)
            return
        shift = self._press_shift
        kind = self.pick_filter
        if self.click_picks_faces or (shift and kind == "any"):
            found, target = self.pick_at(x, y)
            if found == "plane":
                self.plane_shift_picked.emit(target, self._press_ctrl)
                return
            model, index = self.pick_face_at(x, y)
            if model is not None and index >= 0:
                self.face_picked.emit(model, index, self._press_ctrl)
            else:
                self.face_missed.emit()
        elif kind == "faces":
            model, index = self.pick_face_at(x, y)
            if model is not None and index >= 0:
                self.face_picked.emit(model, index, ctrl)
            else:
                self.face_missed.emit()
        elif kind == "vertices":
            model, index = self.pick_vertex_at(x, y)
            if model is not None:
                self.vertex_picked.emit(model, index, ctrl)
            else:
                self.vertex_missed.emit(ctrl)
        else:
            found, target = self.pick_at(x, y, only={"models": "model", "planes": "plane"}.get(kind))
            if found == "plane":
                self.plane_picked.emit(target, ctrl)
            else:
                self.model_picked.emit(target, ctrl)

    def pivot_at(self, x, y, ctrl=False):
        """The point a click gives for the pivot, whatever the pick filter, and what it is: a plane's origin;
        on a model a corner near the pointer, else the middle of the face; with Ctrl the model's middle.
        (point, words) or None."""
        found, target = self.pick_at(x, y)
        if found == "plane":
            return np.asarray(target.origin, dtype=float), f"Origin of {target.base}"
        if found != "model":
            return None
        if ctrl:
            vertices = np.asarray(target.mesh.vertices, dtype=float)
            return (vertices.min(axis=0) + vertices.max(axis=0)) / 2, f"Middle of {target.name}"
        model, index = self.pick_vertex_at(x, y)
        if model is not None:
            return np.asarray(model.mesh.vertices[index], dtype=float), f"Corner of {model.name}"
        model, triangle = self.pick_face_at(x, y)
        if model is None or triangle < 0:
            return None
        center = face_item(model, flat_face(model.mesh, triangle)).center
        return np.asarray(center, dtype=float), f"Middle of a face of {model.name}"

    def pick_at(self, x, y, only=None):
        """What is drawn under the point (Qt widget coordinates): ("plane", plane), ("model", model) or
        (None, None). With `only` ("model" or "plane") the other kind is looked through; a locked photo always is."""
        actors = []
        if only in (None, "plane"):
            actors += [("plane", key, actor) for key, actor in self._plane_actors.items()
                       if not self._planes[key].locked]
        if only in (None, "model"):
            actors += [("model", key, actor) for key, actor in self._actors.items()]
        hit = self._cast(x, y, actors)
        if hit is None:
            return None, None
        kind, key, _ = hit
        return kind, (self._planes if kind == "plane" else self._models)[key]

    def pick_face_at(self, x, y):
        """The model and triangle index under the point, or (None, None). Only model surfaces are
        picked, so the face highlight itself can never be what was clicked."""
        hit = self._cast(x, y, [("model", key, actor) for key, actor in self._actors.items()])
        if hit is None:
            return None, None
        _, key, cell = hit
        return self._models[key], cell

    def models_under(self, x, y):
        """Every drawn model on the line of sight through widget pixel (x, y), with the point where the line first
        meets it, nearest first: [(model, point)]."""
        near, _ = self._ray_ends(x, y)
        found = []
        for key, actor in self._actors.items():
            hit = self._cast(x, y, [("model", key, actor)], point=True)
            if hit is not None:
                found.append((float(np.linalg.norm(np.subtract(hit, near))), len(found), self._models[key], hit))
        return [(model, point) for _, _, model, point in sorted(found, key=lambda f: f[:2])]

    def shown_planes(self):
        return list(self._planes.values())

    def picture(self, project):
        """The view as it looks now (same camera and colors), as a PIL image. With no window system to draw on, the
        models as render() draws them from the same camera."""
        from PIL import Image
        from pyvista.plotting.errors import RenderWindowUnavailable

        try:
            self.render()
            return Image.fromarray(np.asarray(self.screenshot(return_img=True))[:, :, :3])
        except RenderWindowUnavailable:
            import tempfile
            from pathlib import Path

            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "view.png"
                project.render(path, size=(self.width(), self.height()), camera=camera_data(self.camera_view()))
                with Image.open(path) as image:
                    return image.convert("RGB")

    def _cast(self, x, y, candidates, point=False):
        """The nearest of the candidates ((kind, key, actor) for drawn things) hit by the ray through widget
        pixel (x, y): (kind, key, cell index), or None. The ray comes from the camera and the widget's size, so
        it does not depend on the render window or on the screen's pixel scaling. With `point`, the place that was
        hit instead."""
        near, far = self._ray_ends(x, y)
        best = None
        for kind, key, actor in candidates:
            if not actor.GetVisibility():
                continue
            data = actor.GetMapper().GetInput()
            if data is None or data.GetNumberOfCells() == 0:
                continue
            points, cells = vtkPoints(), vtkIdList()
            if not self._locator(data).IntersectWithLine(near, far, 0.0, points, cells):
                continue
            for hit in range(points.GetNumberOfPoints()):
                place = points.GetPoint(hit)
                if kind == "model" and self._clipped_away(place):
                    continue  # on the hidden side of the section plane: not there as far as the person sees
                distance = float(np.linalg.norm(np.subtract(place, near)))
                if best is None or distance < best[0]:
                    best = (distance, kind, key, int(cells.GetId(hit)), place)
        if best is None:
            return None
        return best[4] if point else best[1:4]

    def _clipped_away(self, point):
        """Whether the point is on the side of the section plane that is hidden."""
        if self._section is None:
            return False
        origin, keep = self._section
        return float(np.dot(np.subtract(point, origin), keep)) < 0.0

    def _locator(self, data):
        """A cell locator for drawn polydata, kept until the data changes (a moved model's points do)."""
        cache = self.__dict__.setdefault("_locators", {})
        drawn = {id(a.GetMapper().GetInput()) for a in (*self._actors.values(), *self._plane_actors.values())}
        for gone in [k for k in cache if k not in drawn]:
            del cache[gone]  # drawings that are no longer shown: do not keep their meshes alive
        stamp = data.GetMTime()
        entry = cache.get(id(data))
        if entry is None or entry[0] is not data or entry[1] != stamp:
            locator = vtkStaticCellLocator()
            locator.SetDataSet(data)
            locator.BuildLocator()
            entry = cache[id(data)] = (data, stamp, locator)
        return entry[2]

    def _ray_ends(self, x, y):
        inverse = np.linalg.inv(self._projection())
        nx, ny = 2 * x / self.width() - 1, 1 - 2 * y / self.height()
        near = inverse @ np.array([nx, ny, -1.0, 1.0])
        far = inverse @ np.array([nx, ny, 1.0, 1.0])
        return tuple(near[:3] / near[3]), tuple(far[:3] / far[3])

    def show_measurement(self, measurement, unit=""):
        """Draw the measurement lines between two faces, each in its color and labeled with its length where it
        is. None clears them."""
        self._measurement = measurement
        self._measure_unit = unit
        for actor in self._measure_actors + self._measure_label_actors:
            self._overlay.RemoveActor(actor)
        self._measure_actors = []
        self._measure_label_actors = []
        self._measure_labels = []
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
                mapper.ScalarVisibilityOff()  # one solid color along the line, not a blend of point colors
                actor.SetMapper(mapper)
                actor.GetProperty().SetColor(*_hex_to_rgb(distance.color))
                actor.GetProperty().SetLineWidth(4)
                actor.GetProperty().SetPointSize(12)
                actor.GetProperty().SetRenderPointsAsSpheres(True)
                actor.GetProperty().SetLighting(False)
                self._overlay.AddActor(actor)
                self._measure_actors.append(actor)
                text = f"{distance.value:.{settings.get().length_decimals}f} {unit}".strip()
                label = vtkBillboardTextActor3D()
                label.SetInput(text)
                label.SetPosition(*((start + end) / 2))
                label.SetDisplayOffset(8, 8)
                label.GetTextProperty().SetColor(*_hex_to_rgb(distance.color))
                label.GetTextProperty().SetFontSize(15)
                label.GetTextProperty().BoldOn()
                label.GetTextProperty().SetBackgroundColor(1, 1, 1)
                label.GetTextProperty().SetBackgroundOpacity(0.75)
                label.PickableOff()
                self._overlay.AddActor(label)
                self._measure_label_actors.append(label)
                self._measure_labels.append(text)
        self.render()

    def measure_label_texts(self):
        """The numbers written beside the measurement lines in the view."""
        return list(self._measure_labels)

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
        self._face_actor = self.add_mesh(highlight, color=theme.current.face_highlight, opacity=0.5, show_edges=True,
                                         edge_color=theme.current.face_edges, line_width=3, lighting=False,
                                         reset_camera=False)
        # The highlight lies exactly on the surface; push it forward so it isn't hidden by it.
        mapper = self._face_actor.GetMapper()
        mapper.SetResolveCoincidentTopologyToPolygonOffset()
        mapper.SetRelativeCoincidentTopologyPolygonOffsetParameters(-2, -2)
        self.render()

    # Keyboard: arrow keys turn the view, Shift with an arrow key pans it, and + and - zoom.

    def _finish_drag(self):
        """Release: the geometry moves now, once."""
        self._gizmo_drag = False
        self._end_drag()
        self.gizmo.end()
        self._show_readout(None)
        self.gizmo_changed.emit()

    def _cancel_drag(self):
        """Esc during a drag: put everything back as it was."""
        self._gizmo_drag = False
        self._end_drag()
        self.gizmo.cancel()
        self._show_readout(None)
        self.show_gizmo()  # the handles go back too, not only the model

    def is_dragging(self):
        return self._gizmo_drag

    def event(self, event):
        # Esc during a drag cancels the drag, ahead of the window's Esc (back to the Select tool).
        if event.type() == QEvent.ShortcutOverride and self._gizmo_drag and event.key() == Qt.Key_Escape:
            event.accept()
            return True
        if event.type() == QEvent.ShortcutOverride and self.marks.takes_key(event):
            event.accept()  # ahead of the window's Undo, Delete and Esc
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        if getattr(self, "_gizmo_drag", False) and event.key() == Qt.Key_Escape:
            self._cancel_drag()
            event.accept()
            return
        if self.marks.takes_key(event):
            self.marks.key(event)
            event.accept()
            return
        key = event.key()
        if key in (Qt.Key_Tab, Qt.Key_Backtab):
            self.step_pick_filter(-1 if key == Qt.Key_Backtab else 1)
            event.accept()
            return
        if key in (Qt.Key_X, Qt.Key_Y, Qt.Key_Z) and not event.isAutoRepeat():
            if self.gizmo is not None and self.gizmo.mode in ("move", "rotate", "scale"):
                self.gizmo.tap({Qt.Key_X: "x", Qt.Key_Y: "y", Qt.Key_Z: "z"}[key])
                self.show_lock()
                event.accept()
                return
        shift = bool(event.modifiers() & Qt.ShiftModifier)
        across = {Qt.Key_Left: -1, Qt.Key_Right: 1}.get(key, 0)
        down = {Qt.Key_Up: -1, Qt.Key_Down: 1}.get(key, 0)
        if across or down:
            if shift:
                pixels = settings.get().key_pan_pixels
                self.pan_by(across * pixels, down * pixels)
            else:
                degrees = settings.get().key_turn_degrees
                self.turn_by(across * degrees, down * degrees)
            event.accept()
            return
        if key in (Qt.Key_Plus, Qt.Key_Equal):
            self.zoom_by(settings.get().key_zoom_factor)
            event.accept()
            return
        if key in (Qt.Key_Minus, Qt.Key_Underscore):
            self.zoom_by(1 / settings.get().key_zoom_factor)
            event.accept()
            return
        super().keyPressEvent(event)

    def show_lock(self):
        """Show what X, Y or Z has locked, in that axis's color; hidden when nothing is locked."""
        text = self.gizmo.lock_text() if self.gizmo is not None else ""
        self.lock_label.setText(text)
        self.lock_label.setStyleSheet(f"{theme.mode_hint_style()} color: {self.gizmo.lock_color()}; font-weight: 600;"
                                      if text else "")
        self.lock_label.setVisible(bool(text))
        self._mode_bar.adjustSize()

    def _show_readout(self, position):
        reading = self.gizmo.readout() if (position is not None and self.gizmo is not None) else None
        if reading is None:
            self.readout_label.setVisible(False)
        else:
            text, color = reading
            self.readout_label.setText(text)
            self.readout_label.setStyleSheet(f"{theme.mode_hint_style()} color: {color}; font-weight: 600;")
            self.readout_label.adjustSize()
            x = min(int(position.x()) + 18, max(0, self.width() - self.readout_label.width() - 4))
            y = max(0, int(position.y()) - self.readout_label.height() - 12)
            self.readout_label.move(x, y)
            self.readout_label.setVisible(True)
        self._show_sweep()

    def _show_sweep(self):
        """During a turn, a pale slice shows the angle swept so far."""
        if self._sweep_actor is not None:
            self._overlay.RemoveActor(self._sweep_actor)
            self._sweep_actor = None
        fan = self.gizmo.sweep() if self.gizmo is not None else None
        if fan is not None:
            faces = np.hstack([[3, 0, i, i + 1] for i in range(1, len(fan) - 1)])
            actor = vtkActor()
            mapper = vtkPolyDataMapper()
            mapper.SetInputData(pv.PolyData(np.asarray(fan, dtype=float), faces))
            mapper.ScalarVisibilityOff()
            actor.SetMapper(mapper)
            actor.GetProperty().SetColor(*_hex_to_rgb(self.gizmo.readout()[1]))
            actor.GetProperty().SetOpacity(0.25)
            actor.GetProperty().SetLighting(False)
            actor.PickableOff()
            self._overlay.AddActor(actor)
            self._sweep_actor = actor
        self.render()

    def set_handles(self, mode):
        """Show the handles for "move", "rotate" or "scale", or none (None). The active tool decides."""
        if self.gizmo is not None:
            self.gizmo.set_mode(mode)
            self.show_gizmo()
        self._mode_bar.setVisible(mode is not None)
        if mode is not None:
            self.mode_hint.setText(self.MODE_HINTS[mode])
        self.show_lock()

    def set_gizmo(self, gizmo):
        self.gizmo = gizmo
        self._mode_bar.setVisible(gizmo.mode is not None)
        self.show_gizmo()

    def _projection(self):
        """World to normalized screen coordinates (-1 to 1), from the camera and the widget's shape. Worked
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

    def drawn_handle_actors(self):
        """The actors the handles are drawn with now."""
        return list(self._gizmo_actors)

    def show_gizmo(self):
        """Draw the handles of the on-screen controls, in the overlay so they show over the solid. Arrows
        have heads, scale arms end in a block, squares are filled; the handle under the pointer is bolder."""
        for actor in self._gizmo_actors:
            self._overlay.RemoveActor(actor)
        self._gizmo_actors = []
        if self.gizmo is not None:
            for handle in self.gizmo.handles():
                for mesh, solid in _handle_shapes(handle):
                    actor = vtkActor()
                    mapper = vtkPolyDataMapper()
                    mapper.SetInputData(mesh)
                    mapper.ScalarVisibilityOff()
                    actor.SetMapper(mapper)
                    prop = actor.GetProperty()
                    prop.SetColor(*_hex_to_rgb(handle.color))
                    prop.SetLineWidth(1 if handle.kind == "guide" else 5 if handle.hot else 3)
                    prop.SetPointSize(18 if handle.hot else 14)
                    prop.SetRenderPointsAsSpheres(True)
                    prop.SetLighting(False)
                    if handle.kind == "square" and solid:
                        prop.SetOpacity(0.6 if handle.hot else 0.3)
                    actor.PickableOff()
                    self._overlay.AddActor(actor)
                    self._gizmo_actors.append(actor)
            if self._gizmo_actors and self.gizmo.mode == "reshape":
                self._fit_clipping()  # the rings and arrows reach past the models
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
        bounds = self.renderer.ComputeVisiblePropBounds()
        if self.gizmo is not None and self.gizmo.mode == "reshape" and bounds[0] <= bounds[1]:
            drawn = [actor.GetBounds() for actor in self._gizmo_actors] + [bounds]
            bounds = [(max if k % 2 else min)(b[k] for b in drawn) for k in range(6)]
            self.renderer.ResetCameraClippingRange(*bounds)
            return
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
        """Bring the drawing up to date with the project, changing only what differs. A model is drawn again
        only when its geometry or its style changed in a way the drawing cannot follow; otherwise its color is
        set on what is already drawn, and a moved model's drawing is moved with it. One redraw at the end."""
        with self.batch():
            kept_ids = {id(m) for m in kept}
            cut_ids = {id(m) for m in cut}
            selected = {id(m) for m in project.selection}
            visible = [m for m in project.models if not m.hidden and len(m.mesh.triangles)]
            visible_ids = {id(m) for m in visible}
            for key in [k for k in self._actors if k not in visible_ids]:
                self._undraw(key)
            present = {id(m) for m in project.models}
            for key in [k for k in self._display_cache if k not in present]:
                del self._display_cache[key]  # deleted models; a hidden one keeps its drawing for when it returns
            for model in visible:
                key = id(model)
                style = "wireframe" if model.wireframe else "surface"
                outline = False  # a selected model with its own color keeps it, outlined in the selection color
                if key in kept_ids:
                    color = theme.current.kept
                elif key in cut_ids:
                    color = theme.current.cut
                elif model.color is not None and not (key in selected and style == "wireframe"):
                    color = colors.hex_of(model.color)
                    outline = key in selected
                else:
                    color = theme.current.selected if key in selected else theme.current.model
                look = (color, model.opacity, outline)
                self._follow_move(project, model)
                cached = self._display_cache.get(key)
                current = cached is not None and cached[0] is model.mesh
                if key not in self._actors or not current or self._styles.get(key) != style:
                    if key in self._actors:
                        self._undraw(key)
                    display = cached[1] if current else build_display(model.mesh)
                    self._actors[key] = self.add_mesh(display, color=color, smooth_shading=True, specular=0.3,
                                                      show_edges=False, style=style, reset_camera=False,
                                                      render=False)
                    self._display_cache[key] = (model.mesh, display)
                    self._styles[key] = style
                    self._shaded[key] = "Normals" in display.point_data
                    self._looks.pop(key, None)
                if self._looks.get(key) != look:
                    self._set_look(self._actors[key], look)
                self._models[key] = model
                self._colors[key] = color
                self._looks[key] = look
            for actor in self._plane_actors.values():
                self.remove_actor(actor, reset_camera=False, render=False)
            self._plane_actors, self._planes, self._plane_colors = {}, {}, {}
            for plane in project.planes:
                if plane.hidden:
                    continue
                color = theme.current.plane_selected if any(plane is p for p in project.plane_selection) else theme.current.plane
                self._plane_actors[id(plane)] = self._add_plane(plane, project.models, color)
                self._planes[id(plane)] = plane
                self._plane_colors[id(plane)] = color
            self._apply_section(project)
            self.show_face_selection(self._faces)
            self.show_measurement(self._measurement, self._measure_unit)
            self.show_gizmo()
            if not self._fitted and self._actors:
                self.reset_camera()
                self._fitted = True
                self._home = self._camera_state()
            self.render()

    def _apply_section(self, project):
        """Clip every drawn model at the section plane, if one is on: the hidden side is not drawn. Done on
        every redraw, so a moved plane or a rebuilt drawing is clipped too. The plane itself is not clipped."""
        plane = project.section_plane
        if plane is None:
            self._section = None
        else:
            sign = -1.0 if plane.section == "front" else 1.0  # a clipping plane keeps the side its normal points to
            self._section = (np.array(plane.origin, dtype=float), sign * np.array(plane.normal, dtype=float))
        for actor in self._actors.values():
            mapper = actor.GetMapper()
            mapper.RemoveAllClippingPlanes()
            if self._section is not None:
                clip = vtkPlane()
                clip.SetOrigin(*self._section[0])
                clip.SetNormal(*self._section[1])
                mapper.AddClippingPlane(clip)
        self._show_caps()

    def _show_caps(self):
        """Cap the cut where the section plane passes through each shaded model, so a solid does not look
        hollow. A model whose surface has holes gives open outlines, which cannot be filled, and stays open."""
        for actor in self.__dict__.setdefault("_cap_actors", {}).values():
            self.renderer.RemoveActor(actor)
        self._cap_actors = {}
        if self._section is None or not settings.get().section_caps:
            return
        origin, normal = self._section
        cache = self.__dict__.setdefault("_cap_cache", {})
        for key, actor in self._actors.items():
            if not actor.GetVisibility() or actor.GetProperty().GetRepresentation() != 2:  # 2: shaded surface
                continue
            data = actor.GetMapper().GetInput()
            stamp = (id(data), data.GetMTime(), tuple(origin), tuple(normal))
            if cache.get(key, (None,))[0] != stamp:
                cache[key] = (stamp, _cap(data, origin, normal))
            cap = cache[key][1]
            if cap is None:
                continue
            drawn = vtkActor()
            mapper = vtkPolyDataMapper()
            mapper.SetInputData(cap)
            mapper.ScalarVisibilityOff()
            drawn.SetMapper(mapper)
            drawn.GetProperty().SetColor(*_hex_to_rgb(theme.current.section_cap))
            drawn.GetProperty().SetLighting(False)  # one even color, so the cut reads as a cut from any side
            drawn.PickableOff()
            self.renderer.AddActor(drawn)
            self._cap_actors[key] = drawn
        for gone in [k for k in cache if k not in self._actors]:
            del cache[gone]

    def section_caps(self, model):
        """The filled cut drawn for a model under the section view, as a list of polydata (empty: none)."""
        actor = self.__dict__.get("_cap_actors", {}).get(id(model))
        return [] if actor is None else [pv.wrap(actor.GetMapper().GetInput())]

    def section_clipping_planes(self, model):
        """The (origin, normal) of each clipping plane on a model's drawing; the normal points to the side that
        is kept. Empty when there is no section or the model is not drawn."""
        actor = self._actors.get(id(model))
        if actor is None:
            return []
        planes = actor.GetMapper().GetClippingPlanes()
        if planes is None:
            return []
        return [(planes.GetItem(i).GetOrigin(), planes.GetItem(i).GetNormal())
                for i in range(planes.GetNumberOfItems())]

    def camera_view(self, name=""):
        """The camera as a SavedView: all that is needed to bring this exact view back."""
        camera = self.renderer.GetActiveCamera()
        return SavedView(name, tuple(camera.GetPosition()), tuple(camera.GetFocalPoint()),
                         tuple(camera.GetViewUp()), bool(camera.GetParallelProjection()),
                         float(camera.GetParallelScale()), float(camera.GetViewAngle()))

    def apply_camera_view(self, view):
        """Put the camera back as the SavedView had it. Nothing but the camera changes."""
        camera = self.renderer.GetActiveCamera()
        camera.SetPosition(*view.position)
        camera.SetFocalPoint(*view.focal_point)
        camera.SetViewUp(*view.view_up)
        camera.SetParallelProjection(view.parallel)
        camera.SetParallelScale(view.parallel_scale)
        camera.SetViewAngle(view.view_angle)
        self._fit_clipping()
        self.render()

    def _undraw(self, key):
        self.remove_actor(self._actors.pop(key), reset_camera=False, render=False)
        for record in (self._models, self._colors, self._looks, self._styles, self._shaded):
            record.pop(key, None)

    @staticmethod
    def _set_look(actor, look):
        """Color, opacity (simple alpha blending) and selection outline of a model's drawing."""
        color, opacity, outline = look
        prop = actor.GetProperty()
        prop.SetColor(*_hex_to_rgb(color))
        prop.SetOpacity(opacity)
        prop.SetEdgeVisibility(outline)
        if outline:
            prop.SetEdgeColor(*_hex_to_rgb(theme.current.selected))

    def _follow_move(self, project, model):
        """If the model's geometry was just moved by a known matrix (or that move was undone), move its drawing
        the same way so it does not have to be made again."""
        cached = self._display_cache.get(id(model))
        move = getattr(project, "last_moves", {}).get(id(model))
        if cached is None or move is None or cached[0] is model.mesh:
            return
        before, after, matrix = move
        if cached[0] is before and model.mesh is after:
            pass
        elif cached[0] is after and model.mesh is before:  # the move was undone
            matrix = np.linalg.inv(matrix)
        else:
            return
        if move_display(cached[1], matrix):
            self._display_cache[id(model)] = (model.mesh, cached[1])

    @contextmanager
    def batch(self):
        """Hold redraws until the block ends, then redraw once if anything asked to."""
        self._hold += 1
        try:
            yield
        finally:
            self._hold -= 1
            if self._hold == 0 and self._render_wanted:
                self._render_wanted = False
                self.render()

    def render(self):
        if self._hold:
            self._render_wanted = True
            return
        self.render_count += 1
        super().render()

    def _show_drag(self):
        """While a handle is dragged, move what is drawn by the drag's matrix. No geometry changes."""
        if self.gizmo.mode == "reshape":
            with self.batch():
                self.show_reshape_preview(self.gizmo.preview())
                self.show_gizmo()
            return
        if self.gizmo.mode == "push":
            self._show_push_preview()
            self.show_gizmo()
            return
        matrix = vtkMatrix4x4()
        for row in range(4):
            for column in range(4):
                matrix.SetElement(row, column, float(self.gizmo.matrix[row, column]))
        project = self.gizmo.project
        with self.batch():
            actors = [self._actors.get(id(model)) for model in project.transform_targets()]
            actors += [self._plane_actors.get(id(plane)) for plane in project.movable_planes()]
            self._dragged = [actor for actor in actors if actor is not None]
            for actor in self._dragged:
                actor.SetUserMatrix(matrix)
            self.show_gizmo()

    def _show_push_preview(self):
        """While a face's arrow is dragged: the face drawn where it would go, see-through."""
        self._hide_push_preview()
        triangles = self.gizmo.push_preview()
        if triangles is None or not len(triangles):
            return
        points = np.asarray(triangles, dtype=float).reshape(-1, 3)
        cells = np.hstack([[3, 3 * i, 3 * i + 1, 3 * i + 2] for i in range(len(triangles))])
        actor = vtkActor()
        mapper = vtkPolyDataMapper()
        mapper.SetInputData(pv.PolyData(points, cells))
        mapper.ScalarVisibilityOff()
        actor.SetMapper(mapper)
        actor.GetProperty().SetColor(*_hex_to_rgb(theme.current.selected))
        actor.GetProperty().SetOpacity(0.45)
        actor.GetProperty().SetLighting(False)
        actor.PickableOff()
        self._overlay.AddActor(actor)
        self._push_preview = actor

    def _hide_push_preview(self):
        if getattr(self, "_push_preview", None) is not None:
            self._overlay.RemoveActor(self._push_preview)
        self._push_preview = None

    def push_preview_shown(self):
        return getattr(self, "_push_preview", None) is not None

    def _end_drag(self):
        """Take the drag's matrix off what is drawn: the geometry itself is about to move instead."""
        self._hide_push_preview()
        if self.gizmo is not None and self.gizmo.mode == "reshape":
            self.show_reshape_preview(None)
        for actor in self._dragged:
            actor.SetUserMatrix(None)
        self._dragged = []

    @staticmethod
    def _plane_frame(plane, models):
        """The square's center on the plane, its size, and its normal, from the models' extent; for a photo, its
        own middle and longer side."""
        if plane.photo is not None:
            return plane.origin, max(plane.photo.width, plane.photo.height), plane.normal
        points = np.vstack([m.mesh.vertices for m in models]) if models else np.zeros((1, 3))
        low, high = points.min(axis=0), points.max(axis=0)
        center = (low + high) / 2
        size = float((high - low).max()) * 1.5 or 2.0
        normal = plane.normal
        origin = center - ((center - plane.origin) @ normal) * normal  # the center, moved onto the plane
        return origin, size, normal

    @staticmethod
    def _plane_corners(plane, models):
        if plane.photo is not None:
            return list(plane.extent_points)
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

    def _add_plane(self, plane, models, color):
        """A translucent square through the plane, sized to the models so it can be seen beside them; or, for a
        plane with a photo, the photo, outlined in the plane's color when it is selected."""
        if plane.photo is not None:
            surface, texture = photo_surface(plane)
            actor = self.add_mesh(surface, texture=texture, opacity=plane.photo.opacity, lighting=False,
                                  reset_camera=False, render=False)
            if color == theme.current.plane_selected:
                actor.GetProperty().SetEdgeVisibility(True)
                actor.GetProperty().SetEdgeColor(*_hex_to_rgb(color))
                actor.GetProperty().SetLineWidth(3)
            return actor
        origin, size, normal = self._plane_frame(plane, models)
        square = pv.Plane(center=origin, direction=normal, i_size=size, j_size=size)
        return self.add_mesh(square, color=color, opacity=0.25, show_edges=False, reset_camera=False, render=False)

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
        center = (low + high) / 2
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
        camera.SetFocalPoint(*center)
        camera.SetPosition(*(center + direction * distance))
        self._fit_clipping()
        self.render()

    def drawn_plane_count(self):
        return len(self._plane_actors)

    def plane_color_of(self, plane):
        return self._plane_colors.get(id(plane))

    def drawn_model_count(self):
        return len(self._actors)

    def color_of(self, model):
        return self._colors.get(id(model))

    def opacity_of(self, model):
        look = self._looks.get(id(model))
        return None if look is None else look[1]

    def is_outlined(self, model):
        look = self._looks.get(id(model))
        return bool(look and look[2])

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

    def fit_bounds(self, low, high):
        """Move the camera along its view direction until the box from `low` to `high` fills the view."""
        low, high = np.asarray(low, dtype=float), np.asarray(high, dtype=float)
        center = (low + high) / 2
        radius = max(float(np.linalg.norm(high - low)) / 2, 1e-6)
        camera = self.renderer.GetActiveCamera()
        direction = np.array(camera.GetPosition(), dtype=float) - np.array(camera.GetFocalPoint(), dtype=float)
        norm = np.linalg.norm(direction)
        direction = direction / norm if norm > 0 else np.array([0.0, 0.0, 1.0])
        vertical = np.radians(camera.GetViewAngle()) / 2
        aspect = self.width() / self.height() if self.width() > 0 and self.height() > 0 else 4 / 3
        horizontal = np.arctan(np.tan(vertical) * aspect)
        distance = radius / np.sin(min(vertical, horizontal)) * 1.1
        camera.SetFocalPoint(*center)
        camera.SetPosition(*(center + direction * distance))
        self._fit_clipping()
        self.render()
