"""On-screen transform controls: drag handles on the selection to move, rotate or scale it.

The drag maths is plain numbers (rays in, a transform out), so it is tested without the window. The Gizmo
class ties it to the project and to the view, which gives screen positions and rays.

A constraint says what a drag may change: ("free",) moves in the plane facing the view; ("axis", i) moves
along axis i (0 = X, 1 = Y, 2 = Z); ("plane", i) moves in the plane perpendicular to axis i. For rotation,
axis and plane both mean turning about that axis, since the plane perpendicular to X is where X turns things.
"""

from dataclasses import dataclass

import numpy as np

from meshmaster import geometry, settings, theme

AXES = np.eye(3)
# New code should read theme.current; these names stay for existing imports.
AXIS_COLORS = (theme.LIGHT.axis_x, theme.LIGHT.axis_y, theme.LIGHT.axis_z)
FREE_COLOR = theme.LIGHT.free_handle
MODES = ("move", "rotate", "scale", "push")  # push: the Push or pull tool's arrow on one face
GRAB_PIXELS = 9
MIN_FACTOR = 0.01
EXTENT_FRACTION = 0.3  # handles reach this fraction of the selection's diagonal from its middle
SCENE_FRACTION = 0.15  # for a selection with no size (a lone plane): this fraction of the whole scene instead
SQUARE_FROM, SQUARE_TO = 0.25, 0.45  # where a plane's square sits, as fractions of the handles' reach
FREE_RING = 1.2  # the ring that turns about the view direction sits outside the axis rings
PLANE_NAMES = ("YZ", "XZ", "XY")  # the plane across X, Y and Z
_EPS = 1e-9


def _ray_plane(origin, direction, point, normal):
    denominator = float(np.dot(direction, normal))
    if abs(denominator) < _EPS:
        return None
    t = float(np.dot(point - origin, normal)) / denominator
    return origin + t * direction


def _axis_param(origin, direction, center, axis):
    """Where along the axis through center a ray passes closest to it, as a distance from center."""
    b = float(np.dot(axis, direction))
    w = origin - center
    denominator = 1.0 - b * b
    if abs(denominator) < _EPS:
        return None
    return (float(np.dot(axis, w)) - b * float(np.dot(direction, w))) / denominator


def _plane_normal(constraint, view):
    return AXES[constraint[1]] if constraint[0] in ("axis", "plane") else np.asarray(view, dtype=float)


def move_vector(constraint, center, view, start, now):
    """How far a drag from ray `start` to ray `now` moves, under the constraint."""
    if constraint[0] == "axis":
        axis = AXES[constraint[1]]
        t0 = _axis_param(start[0], start[1], center, axis)
        t1 = _axis_param(now[0], now[1], center, axis)
        if t0 is None or t1 is None:
            return np.zeros(3)
        return (t1 - t0) * axis
    normal = _plane_normal(constraint, view)
    p0 = _ray_plane(start[0], start[1], center, normal)
    p1 = _ray_plane(now[0], now[1], center, normal)
    if p0 is None or p1 is None:
        return np.zeros(3)
    return p1 - p0


def rotate_angle(constraint, center, view, start, now):
    """The axis to turn about and the angle in degrees (counterclockwise seen from the axis's tip)."""
    normal = _plane_normal(constraint, view)
    p0 = _ray_plane(start[0], start[1], center, normal)
    p1 = _ray_plane(now[0], now[1], center, normal)
    if p0 is None or p1 is None:
        return normal, 0.0
    v0, v1 = p0 - center, p1 - center
    if np.linalg.norm(v0) < _EPS or np.linalg.norm(v1) < _EPS:
        return normal, 0.0
    angle = np.arctan2(float(np.dot(normal, np.cross(v0, v1))), float(np.dot(v0, v1)))
    return normal, float(np.degrees(angle))


def scale_factors(constraint, center, view, start, now, half):
    """Factors per axis for a drag from `start` to `now`. `half` is how far the selection reaches from its
    middle along X, Y and Z. The edge follows the pointer: dragging out by a distance grows that side by the
    same distance, so a flattened shape pulls back out with an ordinary drag. Along an axis only that factor
    changes; in a plane, the two axes in the plane change together; free scales all three alike. Never flips
    the shape."""
    ones = np.ones(3)
    half = np.asarray(half, dtype=float)
    if constraint[0] == "axis":
        axis = constraint[1]
        t0 = _axis_param(start[0], start[1], center, AXES[axis])
        t1 = _axis_param(now[0], now[1], center, AXES[axis])
        if t0 is None or t1 is None or half[axis] < _EPS:
            return ones
        factors = ones.copy()
        factors[axis] = max((half[axis] + (t1 - t0)) / half[axis], MIN_FACTOR)
        return factors
    normal = _plane_normal(constraint, view)
    p0 = _ray_plane(start[0], start[1], center, normal)
    p1 = _ray_plane(now[0], now[1], center, normal)
    if p0 is None or p1 is None:
        return ones
    reach = half.copy()  # how far the corner is from the middle, within the plane being scaled
    if constraint[0] == "plane":
        reach[constraint[1]] = 0.0
    corner = float(np.linalg.norm(reach))
    if corner < _EPS:
        return ones
    dragged = float(np.linalg.norm(p1 - center) - np.linalg.norm(p0 - center))
    f = max((corner + dragged) / corner, MIN_FACTOR)
    if constraint[0] == "plane":
        factors = np.full(3, f)
        factors[constraint[1]] = 1.0
        return factors
    return np.full(3, f)


@dataclass(frozen=True)
class Handle:
    name: str  # "X", "Y", "Z", "free", or a plane: "YZ", "XZ", "XY"
    constraint: tuple
    color: str
    polyline: np.ndarray  # points drawn and grabbed along; one point for the center handle; a closed square
    kind: str = "arrow"  # "arrow" (move), "arm" (scale), "ring" (rotate), "center", "square"
    hot: bool = False  # under the pointer, or being dragged: drawn brighter


def _ring(center, radius, normal, samples=48):
    normal = normal / np.linalg.norm(normal)
    helper = np.array([1.0, 0, 0]) if abs(normal[0]) < 0.9 else np.array([0, 1.0, 0])
    u = np.cross(normal, helper)
    u /= np.linalg.norm(u)
    w = np.cross(normal, u)
    angles = np.linspace(0, 2 * np.pi, samples + 1)
    return center + radius * (np.cos(angles)[:, None] * u + np.sin(angles)[:, None] * w)


class Gizmo:
    """The controls for the selection. `view` supplies to_display(point) -> (x, y) in widget pixels,
    ray(x, y) -> (origin, direction) and view_direction() -> the unit direction the camera looks."""

    def __init__(self, project, view, pivot=None):
        self.project = project
        self.view = view
        self.pivot = pivot  # Rotate and Scale turn and scale about it (meshmaster.pivot); None: the middle
        self.mode = "move"
        self.matrix = np.eye(4)  # the drag so far; the project is not touched until the drag is released
        self.dragging = False
        self._grip = None
        self._start = None
        self._center = None
        self._size = None
        self._half = None
        self._moved = False
        self.lock = None  # ("axis", i) or ("plane", i) while X, Y or Z is tapped; it overrides the handle
        self._push = None  # during a push or pull: (face, middle, normal, model size, distance)
        self.last_error = ""  # why the last push or pull could not be made, for the window to show
        self._hot = None  # the name of the handle under the pointer
        self._turn = None  # during a turn: (axis, degrees, start vector) for the readout and the swept slice
        self._factors = None  # during a scale: the factors per axis, for the readout

    def set_mode(self, mode):
        """"move", "rotate" or "scale"; None shows no handles (every tool but Move, Rotate and Scale)."""
        if mode is not None and mode not in MODES:
            raise ValueError(f"unknown mode {mode!r}")
        if mode != self.mode:
            self.lock = None
        self.mode = mode

    # ---- locks ---------------------------------------------------------------

    def tap(self, letter):
        """X, Y or Z was tapped: lock to that axis; tap again for the plane across it (move and scale), and
        again to release. In rotate a lock means turning about that axis, so the second tap releases."""
        index = "xyz".index(letter.lower())
        if self.lock is None or self.lock[1] != index:
            self.lock = ("axis", index)
        elif self.lock[0] == "axis" and self.mode != "rotate":
            self.lock = ("plane", index)
        else:
            self.lock = None

    def lock_text(self):
        if self.lock is None:
            return ""
        kind, index = self.lock
        if self.mode == "rotate":
            return f"Turning about {'XYZ'[index]}"
        return f"Locked to {'XYZ'[index]}" if kind == "axis" else f"Locked to the {PLANE_NAMES[index]} plane"

    def lock_color(self):
        if self.lock is None:
            return theme.current.text
        return self._axis_colors()[self.lock[1]]

    def _axis_colors(self):
        return (theme.current.axis_x, theme.current.axis_y, theme.current.axis_z)

    def available(self):
        if self.mode == "push":
            return len(self.project.face_selection) == 1
        if self.mode is None:
            return False
        if self.mode == "scale":
            return self.project.can_scale()
        return bool(self.project.selection or self.project.movable_planes())

    def _keeps_proportions(self):
        """A photo is only ever scaled as a whole, so with one selected every scale handle scales all three axes."""
        return self.mode == "scale" and bool(self.project.movable_planes())

    def handles(self):
        if not self.available():
            return []
        if self.mode == "push":
            return self._push_handles()
        if self.dragging:
            # The geometry has not moved yet, so the handles follow the drag's matrix. The selection's extent
            # was measured when the drag began; measuring it on every step would cost more the bigger the model.
            center, size = geometry.apply(self.matrix, self._center[None, :])[0], self._size
        else:
            center, size = self.project.selection_extent()
            if self._uses_pivot():
                center = self.pivot.point(self.project)
        radius = self._radius(float(np.linalg.norm(size)))
        colors = self._axis_colors()
        hot = self._grip.name if self.dragging and self._grip is not None else self._hot
        handles = []
        for i, name in enumerate(("X", "Y", "Z")):
            axis = AXES[i]
            if self.mode == "rotate":
                line, kind = _ring(center, radius, axis), "ring"
            else:
                line, kind = np.array([center, center + radius * axis]), ("arm" if self.mode == "scale" else "arrow")
            constraint = ("free",) if self._keeps_proportions() else ("axis", i)
            handles.append(Handle(name, constraint, colors[i], line, kind, hot == name))
        if self.mode == "rotate":
            ring = _ring(center, FREE_RING * radius, np.asarray(self.view.view_direction(), dtype=float))
            handles.append(Handle("free", ("free",), theme.current.free_handle, ring, "ring", hot == "free"))
            return handles + self._pivot_marker(center, radius)
        handles.append(Handle("free", ("free",), theme.current.free_handle, np.array([center]), "center",
                              hot == "free"))
        if self._keeps_proportions():
            return handles + self._pivot_marker(center, radius)
        for i, name in enumerate(PLANE_NAMES):
            u, w = AXES[(i + 1) % 3], AXES[(i + 2) % 3]
            a, b = SQUARE_FROM * radius, SQUARE_TO * radius
            corners = [center + a * u + a * w, center + b * u + a * w, center + b * u + b * w, center + a * u + b * w]
            handles.append(Handle(name, ("plane", i), colors[i], np.array(corners + corners[:1]), "square",
                                  hot == name))
        return handles + self._pivot_marker(center, radius)

    def _uses_pivot(self):
        return self.pivot is not None and self.mode in ("rotate", "scale") and not self.pivot.is_middle()

    def _pivot_marker(self, center, radius):
        """A small ring where the handles meet, when they meet at a chosen pivot rather than the middle."""
        if not self._uses_pivot():
            return []
        ring = _ring(center, 0.12 * radius, np.asarray(self.view.view_direction(), dtype=float))
        return [Handle("pivot", ("none",), theme.current.selected, ring, "pivot")]

    def _radius(self, diagonal):
        """How far the handles reach. A selection with no size of its own (a lone plane) borrows the scene's."""
        if diagonal > _EPS:
            return EXTENT_FRACTION * diagonal
        points = [m.mesh.vertices for m in self.project.models]
        points += [np.asarray(p.origin, dtype=float)[None, :] for p in self.project.planes]
        pts = np.vstack(points)
        scene = float(np.linalg.norm(pts.max(axis=0) - pts.min(axis=0)))
        return SCENE_FRACTION * scene if scene > _EPS else 1.0

    def hit(self, x, y):
        """The handle under the pointer, or None. Nearest first; a press inside a square grabs it, unless an
        arrow or ring passes closer."""
        best, best_distance = None, GRAB_PIXELS
        pointer = np.array([x, y], dtype=float)
        for handle in self.handles():
            if handle.kind == "pivot":
                continue  # a marker, not something to drag
            points = [np.asarray(self.view.to_display(p), dtype=float) for p in handle.polyline]
            if len(points) == 1:
                distance = float(np.linalg.norm(pointer - points[0]))
            else:
                distance = min(_distance_to_segment(pointer, a, b) for a, b in zip(points, points[1:]))
            if handle.kind == "square" and _inside(pointer, points[:4]):
                distance = min(distance, GRAB_PIXELS / 2)
            if distance <= best_distance:
                best, best_distance = handle, distance
        return best

    def hover(self, x, y):
        """Light up the handle under the pointer. Says whether that changed, so the view knows to redraw."""
        handle = None if self.dragging else self.hit(x, y)
        name = None if handle is None else handle.name
        changed = name != self._hot
        self._hot = name
        return changed

    def begin(self, x, y):
        handle = self.hit(x, y)
        if handle is None:
            return False
        if self.mode == "push":
            self._grip = handle
            self._start = self.view.ray(x, y)
            self._push = self._face_frame() + (0.0,)
            self.matrix = np.eye(4)
            self.dragging = True
            self._moved = False
            self.last_error = ""
            return True
        self._grip = handle
        self._start = self.view.ray(x, y)
        self._center, self._size = self.project.selection_extent()
        self._half = self._size / 2
        if self._uses_pivot():
            # Turn and scale about the pivot. A scale's edge still follows the pointer: the reach is how far the
            # selection extends from the pivot along each axis.
            point = self.pivot.point(self.project)
            low, high = self._center - self._half, self._center + self._half
            self._half = np.maximum(np.abs(high - point), np.abs(point - low))
            self._center = point
        self.matrix = np.eye(4)
        self.dragging = True
        self._moved = False
        return True

    def move(self, x, y, letter=None, shift=False, snap=False):
        """A drag step. With `snap` (Ctrl held) the change goes in steps from the settings."""
        if not self.dragging:
            return
        if self.mode == "push":
            self._push_move(x, y, snap)
            return
        constraint = self._constraint(letter, shift)
        now = self.view.ray(x, y)
        center = self._center
        view = self.view.view_direction()
        self._constraint_now = constraint
        steps = settings.get()
        if self.mode == "move":
            vector = move_vector(constraint, center, view, self._start, now)
            if snap:
                vector = _round_to(vector, steps.snap_move)
            self.matrix = geometry.move_matrix(vector)
        elif self.mode == "rotate":
            axis, degrees = rotate_angle(constraint, center, view, self._start, now)
            if snap:
                degrees = float(_round_to(degrees, steps.snap_degrees))
            self.matrix = geometry.rotate_matrix(axis, degrees, center)
            self._turn = (axis, degrees, self._start_on_plane(axis))
        else:
            factors = scale_factors(constraint, center, view, self._start, now, self._half)
            if snap:
                factors = np.where(_scaled_axes(constraint), np.maximum(_round_to(factors, steps.snap_scale),
                                                                         steps.snap_scale), 1.0)
            self.matrix = geometry.scale_matrix(factors, center)
            self._factors = factors
        self._moved = True

    def cancel(self):
        """Stop the drag without changing anything."""
        self.dragging = False
        self._grip = None
        self._turn = None
        self._factors = None
        self.matrix = np.eye(4)

    def _start_on_plane(self, normal):
        """Where the drag began, on the plane of the turn, as a direction from the middle."""
        point = _ray_plane(self._start[0], self._start[1], self._center, normal)
        if point is None:
            return None
        vector = point - self._center
        length = float(np.linalg.norm(vector))
        return None if length < _EPS else vector / length

    # ---- what the drag is doing, in words and on screen ------------------------

    def readout(self):
        """(text, color) for the drag so far, or None when nothing is being dragged."""
        if self.mode == "push" and self.dragging:
            if not self._moved:
                return None
            from meshmaster.status import UNIT_SHORT

            distance = self._push[4]
            unit = UNIT_SHORT.get(self.project.unit, self.project.unit)
            word = "Pull" if distance >= 0 else "Push"
            return f"{word} {abs(distance):.{settings.get().length_decimals}f} {unit}", theme.current.selected
        if not self.dragging or not self._moved:
            return None
        from meshmaster.status import UNIT_SHORT

        unit = UNIT_SHORT.get(self.project.unit, self.project.unit)
        length, angle = settings.get().length_decimals, settings.get().angle_decimals
        constraint = self._constraint_now
        color = self._axis_colors()[constraint[1]] if constraint[0] in ("axis", "plane") else theme.current.free_handle
        if self.mode == "move":
            offset = self.matrix[:3, 3]
            if constraint[0] == "axis":
                return f"Δ{'XYZ'[constraint[1]]} {offset[constraint[1]]:.{length}f} {unit}", color
            return f"Δ {', '.join(f'{v:.{length}f}' for v in offset)} {unit}", color
        if self.mode == "rotate":
            axis, degrees, _ = self._turn
            index = next((i for i in range(3) if abs(abs(float(np.dot(axis, AXES[i]))) - 1) < 1e-9), None)
            about = "XYZ"[index] if index is not None else "the view"
            if index is not None and float(np.dot(axis, AXES[index])) < 0:
                degrees = -degrees
            return f"{degrees:.{angle}f}° about {about}", color
        factors, size = self._factors, self._size * self._factors
        if constraint[0] == "axis":
            i = constraint[1]
            return f"{'XYZ'[i]} {size[i]:.{length}f} {unit} (×{factors[i]:.2f})", color
        sizes = " × ".join(f"{v:.{length}f}" for v in size)
        return f"×{max(factors):.2f} ({sizes} {unit})", color

    def sweep(self, samples=32):
        """During a turn: the slice swept so far, as a fan of points starting at the middle; else None."""
        if not self.dragging or self.mode != "rotate" or self._turn is None:
            return None
        axis, degrees, start = self._turn
        if start is None or abs(degrees) < 1e-6:
            return None
        center, size = self._center, self._size
        radius = self._radius(float(np.linalg.norm(size)))
        other = np.cross(axis, start)
        angles = np.radians(np.linspace(0.0, degrees, samples))
        arc = center + radius * (np.cos(angles)[:, None] * start + np.sin(angles)[:, None] * other)
        return np.vstack([center, arc])

    def end(self):
        """Release the drag: the geometry changes now, once, as one undo step. A drag that went nowhere does nothing."""
        if not self.dragging:
            return
        if self.mode == "push":
            self._push_end()
            return
        matrix, moved = self.matrix, self._moved
        self.dragging = False
        self._grip = None
        self._turn = None
        self._factors = None
        self.matrix = np.eye(4)
        if moved and not np.allclose(matrix, np.eye(4)):
            self.project.transform_by(matrix)

    # ---- push or pull: one arrow on the one selected face ---------------------------

    def _face_frame(self):
        """(face, middle, outward normal, model size) of the one selected face."""
        face = self.project.face_selection[0]
        mesh = face.model.mesh
        corners = np.asarray(mesh.vertices, dtype=float)[np.asarray(mesh.triangles)[list(face.triangles)]]
        sides = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
        areas = np.linalg.norm(sides, axis=1)
        middle = (corners.mean(axis=1) * areas[:, None]).sum(axis=0) / max(areas.sum(), _EPS)
        normal = sides.sum(axis=0)
        normal = normal / max(float(np.linalg.norm(normal)), _EPS)
        vertices = np.asarray(mesh.vertices, dtype=float)
        return face, middle, normal, float(np.linalg.norm(np.ptp(vertices, axis=0)))

    def _push_handles(self):
        if self.dragging:
            face, middle, normal, size, distance = self._push
            middle = middle + distance * normal
        else:
            face, middle, normal, size = self._face_frame()
        reach = self._radius(size)
        hot = self.dragging or self._hot == "push"
        return [Handle("push", ("normal",), theme.current.selected, np.array([middle, middle + reach * normal]),
                       "arrow", hot)]

    def _push_move(self, x, y, snap):
        face, middle, normal, size, _ = self._push
        start, now = self._start, self.view.ray(x, y)
        t0 = _axis_param(start[0], start[1], middle, normal)
        t1 = _axis_param(now[0], now[1], middle, normal)
        if t0 is None or t1 is None:
            return
        distance = t1 - t0
        if snap:
            distance = float(_round_to(distance, settings.get().snap_move))
        self._push = (face, middle, normal, size, distance)
        self._moved = True

    def push_distance(self):
        return self._push[4] if self.dragging and self.mode == "push" else 0.0

    def push_preview(self):
        """While the arrow is dragged: the face's triangles where the face would go, to draw as a preview."""
        if not (self.dragging and self.mode == "push"):
            return None
        face, _, normal, _, distance = self._push
        mesh = face.model.mesh
        corners = np.asarray(mesh.vertices, dtype=float)[np.asarray(mesh.triangles)[list(face.triangles)]]
        return corners + distance * normal

    def _push_end(self):
        face, _, _, _, distance = self._push
        moved = self._moved
        self.dragging = False
        self._grip = None
        if not moved or abs(distance) < _EPS:
            return
        try:
            self.project.push_pull(face, distance)
        except ValueError as error:
            self.last_error = str(error)

    def _constraint(self, letter, shift):
        if self._keeps_proportions():
            return ("free",)
        if letter in ("x", "y", "z"):  # a key held during the drag, as before tapping existed
            index = "xyz".index(letter)
            return ("plane", index) if shift else ("axis", index)
        if self.lock is not None:
            return self.lock
        return self._grip.constraint


def _round_to(value, step):
    """The value (a number or an array) rounded to whole steps."""
    if step <= 0:
        return value
    return np.round(np.asarray(value, dtype=float) / step) * step


def _scaled_axes(constraint):
    """Which of X, Y and Z a scale under this constraint changes."""
    if constraint[0] == "axis":
        return np.arange(3) == constraint[1]
    if constraint[0] == "plane":
        return np.arange(3) != constraint[1]
    return np.ones(3, dtype=bool)


def _inside(point, corners):
    """Whether a screen point is inside a convex four-sided shape given by its corners in order."""
    signs = []
    for a, b in zip(corners, corners[1:] + corners[:1]):
        cross = (b[0] - a[0]) * (point[1] - a[1]) - (b[1] - a[1]) * (point[0] - a[0])
        if abs(cross) > 1e-9:
            signs.append(cross > 0)
    return len(signs) == 4 and (all(signs) or not any(signs))


def _distance_to_segment(p, a, b):
    ab = b - a
    length_sq = float(np.dot(ab, ab))
    if length_sq == 0.0:
        return float(np.linalg.norm(p - a))
    t = min(max(float(np.dot(p - a, ab)) / length_sq, 0.0), 1.0)
    return float(np.linalg.norm(p - (a + t * ab)))
