"""On-screen transform controls: drag handles on the selection to move, rotate or scale it.

The drag maths is plain numbers (rays in, a transform out), so it is tested without the window. The Gizmo
class ties it to the project and to the view, which gives screen positions and rays.

A constraint says what a drag may change: ("free",) moves in the plane facing the view; ("axis", i) moves
along axis i (0 = X, 1 = Y, 2 = Z); ("plane", i) moves in the plane perpendicular to axis i. For rotation,
axis and plane both mean turning about that axis, since the plane perpendicular to X is where X turns things.
"""

from dataclasses import dataclass

import numpy as np

from meshmaster import geometry, theme

AXES = np.eye(3)
# New code should read theme.current; these names stay for existing imports.
AXIS_COLORS = (theme.LIGHT.axis_x, theme.LIGHT.axis_y, theme.LIGHT.axis_z)
FREE_COLOR = theme.LIGHT.free_handle
MODES = ("move", "rotate", "scale")
GRAB_PIXELS = 9
MIN_FACTOR = 0.01
EXTENT_FRACTION = 0.3  # handles reach this fraction of the selection's diagonal from its middle
SCENE_FRACTION = 0.15  # for a selection with no size (a lone plane): this fraction of the whole scene instead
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
    name: str  # "X", "Y", "Z" or "free"
    constraint: tuple
    color: str
    polyline: np.ndarray  # points drawn and grabbed along; one point for the center handle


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

    def __init__(self, project, view):
        self.project = project
        self.view = view
        self.mode = "move"
        self.matrix = np.eye(4)  # the drag so far; the project is not touched until the drag is released
        self.dragging = False
        self._grip = None
        self._start = None
        self._center = None
        self._size = None
        self._half = None
        self._moved = False

    def set_mode(self, mode):
        """"move", "rotate" or "scale"; None shows no handles (every tool but Move, Rotate and Scale)."""
        if mode is not None and mode not in MODES:
            raise ValueError(f"unknown mode {mode!r}")
        self.mode = mode

    def available(self):
        has_selection = bool(self.project.selection or self.project.plane_selection)
        return self.mode is not None and has_selection and not (self.mode == "scale" and self.project.plane_selection)

    def handles(self):
        if not self.available():
            return []
        if self.dragging:
            # The geometry has not moved yet, so the handles follow the drag's matrix. The selection's extent
            # was measured when the drag began; measuring it on every step would cost more the bigger the model.
            center, size = geometry.apply(self.matrix, self._center[None, :])[0], self._size
        else:
            center, size = self.project.selection_extent()
        radius = self._radius(float(np.linalg.norm(size)))
        handles = []
        for i, name in enumerate(("X", "Y", "Z")):
            axis = AXES[i]
            if self.mode == "rotate":
                line = _ring(center, radius, axis)
            else:
                line = np.array([center, center + radius * axis])
            handles.append(Handle(name, ("axis", i), (theme.current.axis_x, theme.current.axis_y, theme.current.axis_z)[i], line))
        if self.mode == "rotate":
            handles.append(Handle("free", ("free",), theme.current.free_handle,
                                  _ring(center, radius, np.asarray(self.view.view_direction(), dtype=float))))
        else:
            handles.append(Handle("free", ("free",), theme.current.free_handle, np.array([center])))
        return handles

    def _radius(self, diagonal):
        """How far the handles reach. A selection with no size of its own (a lone plane) borrows the scene's."""
        if diagonal > _EPS:
            return EXTENT_FRACTION * diagonal
        points = [m.mesh.vertices for m in self.project.models]
        points += [np.asarray(p.origin, dtype=float)[None, :] for p in self.project.planes]
        pts = np.vstack(points)
        scene = float(np.linalg.norm(pts.max(axis=0) - pts.min(axis=0)))
        return SCENE_FRACTION * scene if scene > _EPS else 1.0

    def constraint_text(self, letter, shift):
        """What holding a key does in the current mode, in words. Empty with no key held."""
        if letter not in ("x", "y", "z"):
            return ""
        name = letter.upper()
        if self.mode == "rotate":
            return f"About {name}"
        if shift:
            return f"In the {'XYZ'.replace(name, '')} plane"
        return f"Along {name}"

    def hit(self, x, y):
        """The handle under the pointer, or None. Nearest first."""
        best, best_distance = None, GRAB_PIXELS
        for handle in self.handles():
            points = [np.asarray(self.view.to_display(p), dtype=float) for p in handle.polyline]
            pointer = np.array([x, y], dtype=float)
            if len(points) == 1:
                distances = [np.linalg.norm(pointer - points[0])]
            else:
                distances = [_distance_to_segment(pointer, a, b) for a, b in zip(points, points[1:])]
            distance = min(distances)
            if distance <= best_distance:
                best, best_distance = handle, distance
        return best

    def begin(self, x, y):
        handle = self.hit(x, y)
        if handle is None:
            return False
        self._grip = handle
        self._start = self.view.ray(x, y)
        self._center, self._size = self.project.selection_extent()
        self._half = self._size / 2
        self.matrix = np.eye(4)
        self.dragging = True
        self._moved = False
        return True

    def move(self, x, y, letter=None, shift=False):
        """A drag step. Holding X, Y or Z (with Shift for the plane perpendicular to it) overrides the handle."""
        if not self.dragging:
            return
        constraint = self._constraint(letter, shift)
        now = self.view.ray(x, y)
        center = self._center
        view = self.view.view_direction()
        if self.mode == "move":
            self.matrix = geometry.move_matrix(move_vector(constraint, center, view, self._start, now))
        elif self.mode == "rotate":
            axis, degrees = rotate_angle(constraint, center, view, self._start, now)
            self.matrix = geometry.rotate_matrix(axis, degrees, center)
        else:
            factors = scale_factors(constraint, center, view, self._start, now, self._half)
            self.matrix = geometry.scale_matrix(factors, center)
        self._moved = True

    def end(self):
        """Release the drag: the geometry changes now, once, as one undo step. A drag that went nowhere does nothing."""
        if not self.dragging:
            return
        matrix, moved = self.matrix, self._moved
        self.dragging = False
        self._grip = None
        self.matrix = np.eye(4)
        if moved and not np.allclose(matrix, np.eye(4)):
            self.project.transform_by(matrix)

    def _constraint(self, letter, shift):
        if letter in ("x", "y", "z"):
            index = "xyz".index(letter)
            return ("plane", index) if shift else ("axis", index)
        return self._grip.constraint


def _distance_to_segment(p, a, b):
    ab = b - a
    length_sq = float(np.dot(ab, ab))
    if length_sq == 0.0:
        return float(np.linalg.norm(p - a))
    t = min(max(float(np.dot(p - a, ab)) / length_sq, 0.0), 1.0)
    return float(np.linalg.norm(p - (a + t * ab)))
