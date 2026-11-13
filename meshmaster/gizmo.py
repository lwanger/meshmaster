"""On-screen transform controls: drag handles on the selection to move, rotate or scale it.

The drag maths is plain numbers (rays in, a transform out), so it is tested without the window. The Gizmo
class ties it to the project and to the view, which gives screen positions and rays.

A constraint says what a drag may change: ("free",) moves in the plane facing the view; ("axis", i) moves
along axis i (0 = X, 1 = Y, 2 = Z); ("plane", i) moves in the plane perpendicular to axis i. For rotation,
axis and plane both mean turning about that axis, since the plane perpendicular to X is where X turns things.
"""

from dataclasses import dataclass

import numpy as np

AXES = np.eye(3)
AXIS_COLOURS = ("#d1242f", "#1a7f37", "#1f6feb")
FREE_COLOUR = "#55554f"
MODES = ("move", "rotate", "scale")
GRAB_PIXELS = 9
MIN_FACTOR = 0.01
EXTENT_FRACTION = 0.3  # handles reach this fraction of the selection's diagonal from its middle
_EPS = 1e-9


def _ray_plane(origin, direction, point, normal):
    denominator = float(np.dot(direction, normal))
    if abs(denominator) < _EPS:
        return None
    t = float(np.dot(point - origin, normal)) / denominator
    return origin + t * direction


def _axis_param(origin, direction, centre, axis):
    """Where along the axis through centre a ray passes closest to it, as a distance from centre."""
    b = float(np.dot(axis, direction))
    w = origin - centre
    denominator = 1.0 - b * b
    if abs(denominator) < _EPS:
        return None
    return (float(np.dot(axis, w)) - b * float(np.dot(direction, w))) / denominator


def _plane_normal(constraint, view):
    return AXES[constraint[1]] if constraint[0] in ("axis", "plane") else np.asarray(view, dtype=float)


def move_vector(constraint, centre, view, start, now):
    """How far a drag from ray `start` to ray `now` moves, under the constraint."""
    if constraint[0] == "axis":
        axis = AXES[constraint[1]]
        t0 = _axis_param(start[0], start[1], centre, axis)
        t1 = _axis_param(now[0], now[1], centre, axis)
        if t0 is None or t1 is None:
            return np.zeros(3)
        return (t1 - t0) * axis
    normal = _plane_normal(constraint, view)
    p0 = _ray_plane(start[0], start[1], centre, normal)
    p1 = _ray_plane(now[0], now[1], centre, normal)
    if p0 is None or p1 is None:
        return np.zeros(3)
    return p1 - p0


def rotate_angle(constraint, centre, view, start, now):
    """The axis to turn about and the angle in degrees (counterclockwise seen from the axis's tip)."""
    normal = _plane_normal(constraint, view)
    p0 = _ray_plane(start[0], start[1], centre, normal)
    p1 = _ray_plane(now[0], now[1], centre, normal)
    if p0 is None or p1 is None:
        return normal, 0.0
    v0, v1 = p0 - centre, p1 - centre
    if np.linalg.norm(v0) < _EPS or np.linalg.norm(v1) < _EPS:
        return normal, 0.0
    angle = np.arctan2(float(np.dot(normal, np.cross(v0, v1))), float(np.dot(v0, v1)))
    return normal, float(np.degrees(angle))


def scale_factors(constraint, centre, view, start, now):
    """Factors per axis for a drag from `start` to `now`. Along an axis only that factor changes; in a plane,
    the two axes in the plane change together; free scales all three alike. Never flips the shape."""
    ones = np.ones(3)
    if constraint[0] == "axis":
        axis = constraint[1]
        t0 = _axis_param(start[0], start[1], centre, AXES[axis])
        t1 = _axis_param(now[0], now[1], centre, AXES[axis])
        if t0 is None or t1 is None or abs(t0) < _EPS:
            return ones
        factors = ones.copy()
        factors[axis] = max(t1 / t0, MIN_FACTOR)
        return factors
    normal = _plane_normal(constraint, view)
    p0 = _ray_plane(start[0], start[1], centre, normal)
    p1 = _ray_plane(now[0], now[1], centre, normal)
    if p0 is None or p1 is None:
        return ones
    d0, d1 = np.linalg.norm(p0 - centre), np.linalg.norm(p1 - centre)
    if d0 < _EPS:
        return ones
    f = max(d1 / d0, MIN_FACTOR)
    if constraint[0] == "plane":
        factors = np.full(3, f)
        factors[constraint[1]] = 1.0
        return factors
    return np.full(3, f)


def move_change(vector):
    vector = np.asarray(vector, dtype=float)
    return lambda vertices, centre: vertices + vector


def rotate_change(axis, degrees):
    k = np.asarray(axis, dtype=float)
    k = k / np.linalg.norm(k)
    theta = np.radians(degrees)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    R = np.eye(3) + np.sin(theta) * K + (1 - np.cos(theta)) * (K @ K)
    return lambda vertices, centre: (vertices - centre) @ R.T + centre


def scale_change(factors):
    f = np.asarray(factors, dtype=float)
    return lambda vertices, centre: (vertices - centre) * f + centre


@dataclass(frozen=True)
class Handle:
    name: str  # "X", "Y", "Z" or "free"
    constraint: tuple
    colour: str
    polyline: np.ndarray  # points drawn and grabbed along; one point for the centre handle


def _ring(centre, radius, normal, samples=48):
    normal = normal / np.linalg.norm(normal)
    helper = np.array([1.0, 0, 0]) if abs(normal[0]) < 0.9 else np.array([0, 1.0, 0])
    u = np.cross(normal, helper)
    u /= np.linalg.norm(u)
    w = np.cross(normal, u)
    angles = np.linspace(0, 2 * np.pi, samples + 1)
    return centre + radius * (np.cos(angles)[:, None] * u + np.sin(angles)[:, None] * w)


class Gizmo:
    """The controls for the selection. `view` supplies to_display(point) -> (x, y) in widget pixels,
    ray(x, y) -> (origin, direction) and view_direction() -> the unit direction the camera looks."""

    def __init__(self, project, view):
        self.project = project
        self.view = view
        self.mode = "move"
        self._drag = None
        self._grip = None
        self._start = None
        self._moved = False

    def set_mode(self, mode):
        if mode not in MODES:
            raise ValueError(f"unknown mode {mode!r}")
        self.mode = mode

    def available(self):
        has_selection = bool(self.project.selection or self.project.plane_selection)
        return has_selection and not (self.mode == "scale" and self.project.plane_selection)

    def handles(self):
        if not self.available():
            return []
        centre, diagonal = self.project.selection_extent()
        radius = max(EXTENT_FRACTION * diagonal, 1e-3)
        handles = []
        for i, name in enumerate(("X", "Y", "Z")):
            axis = AXES[i]
            if self.mode == "rotate":
                line = _ring(centre, radius, axis)
            else:
                line = np.array([centre, centre + radius * axis])
            handles.append(Handle(name, ("axis", i), AXIS_COLOURS[i], line))
        if self.mode == "rotate":
            handles.append(Handle("free", ("free",), FREE_COLOUR,
                                  _ring(centre, radius, np.asarray(self.view.view_direction(), dtype=float))))
        else:
            handles.append(Handle("free", ("free",), FREE_COLOUR, np.array([centre])))
        return handles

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
        self._drag = self.project.begin_transform()
        self._moved = False
        return True

    def move(self, x, y, letter=None, shift=False):
        """A drag step. Holding X, Y or Z (with Shift for the plane perpendicular to it) overrides the handle."""
        if self._drag is None:
            return
        constraint = self._constraint(letter, shift)
        now = self.view.ray(x, y)
        centre = self._drag["center"]
        view = self.view.view_direction()
        if self.mode == "move":
            change = move_change(move_vector(constraint, centre, view, self._start, now))
        elif self.mode == "rotate":
            axis, degrees = rotate_angle(constraint, centre, view, self._start, now)
            change = rotate_change(axis, degrees)
        else:
            change = scale_change(scale_factors(constraint, centre, view, self._start, now))
        self.project.preview_transform(self._drag, change)
        self._moved = True

    def end(self):
        if self._drag is None:
            return
        self.project.end_transform(self._drag, moved=self._moved)
        self._drag = None
        self._grip = None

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
