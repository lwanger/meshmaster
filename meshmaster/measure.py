"""Measurements between two selected faces. Worked out from the mesh each time; never stored."""

from dataclasses import dataclass

import numpy as np

from meshmaster import theme

# New code should read theme.current; these names stay for existing imports.
MINIMUM_COLOR = theme.LIGHT.measure_minimum
MAXIMUM_COLOR = theme.LIGHT.measure_maximum
CENTER_COLOR = theme.LIGHT.measure_center
ANGLE_COLOR = theme.LIGHT.measure_angle
PARALLEL_COS = 0.9999  # the same tolerance a flat face is picked with


@dataclass(frozen=True)
class Distance:
    label: str
    value: float
    start: tuple
    end: tuple
    color: str


@dataclass(frozen=True)
class Measurement:
    kind: str  # "faces", "face-plane" or "planes"
    angle: float  # degrees between the two, ignoring which way each faces; 0 when parallel
    parallel: bool
    distances: tuple  # see measure(): empty when the two only cross


@dataclass(frozen=True)
class Item:
    """A face (its triangles and center) or a plane (a point on it, and its normal)."""
    kind: str  # "face" or "plane"
    normal: np.ndarray
    center: np.ndarray  # a face's center, or a plane's origin
    triangles: np.ndarray | None  # faces only: (n, 3, 3) corner points
    outline: np.ndarray | None = None  # faces only: (m, 2, 3) the edges around the face


def face_item(model, region):
    vertices = np.asarray(model.mesh.vertices, dtype=float)
    indices = np.asarray(model.mesh.triangles)[list(region)]
    triangles = vertices[indices]
    first = triangles[0]
    normal = np.cross(first[1] - first[0], first[2] - first[0])
    normal = normal / np.linalg.norm(normal)
    center = np.unique(triangles.reshape(-1, 3), axis=0).mean(axis=0)
    # The outline is every edge used by just one of the face's triangles.
    edges = np.vstack([indices[:, [0, 1]], indices[:, [1, 2]], indices[:, [2, 0]]])
    ordered = np.sort(edges, axis=1)
    keys = ordered[:, 0].astype(np.int64) * len(vertices) + ordered[:, 1]
    _, first_use, uses = np.unique(keys, return_index=True, return_counts=True)
    outline = vertices[edges[first_use[uses == 1]]]
    return Item("face", normal, center, triangles, outline)


def face_middle(item):
    """The middle of a face's extent, on its plane: the center of its bounding box, moved along the normal onto the
    face. Unlike the average of the corners it does not shift toward a notch or a cluster of corners."""
    points = item.triangles.reshape(-1, 3)
    middle = (points.min(axis=0) + points.max(axis=0)) / 2
    return middle - np.dot(middle - points[0], item.normal) * item.normal


def plane_item(plane):
    return Item("plane", np.asarray(plane.normal, dtype=float), np.asarray(plane.origin, dtype=float), None)


def measure(first, second):
    """Angle and distances between two items. Two faces: angle, and when parallel one center-to-center
    distance, otherwise minimum, maximum and center-to-center distances. A face and a plane: angle, and when
    the face is parallel to the plane the distance from the face center to the plane (the gap). Two planes:
    angle, and when parallel the distance between them. Planes that cross only have an angle."""
    kinds = sorted([first.kind, second.kind])
    if kinds == ["face", "face"]:
        return _faces(first, second)
    if kinds == ["face", "plane"]:
        face, plane = (first, second) if first.kind == "face" else (second, first)
        return _face_plane(face, plane)
    return _planes(first, second)


def _angle(a, b):
    cos = abs(float(np.dot(a.normal, b.normal)))
    return float(np.degrees(np.arccos(min(cos, 1.0)))), cos >= PARALLEL_COS


def _faces(face_a, face_b):
    angle, parallel = _angle(face_a, face_b)
    center = _distance("Center to center", face_a.center, face_b.center, theme.current.measure_center)
    if parallel:
        return Measurement("faces", angle, True, (center,))
    minimum_value, closest_a, closest_b = _minimum(face_a, face_b)
    maximum_value, far_a, far_b = _maximum(face_a.triangles, face_b.triangles)
    return Measurement(
        "faces", angle, False,
        (
            Distance("Minimum", minimum_value, tuple(closest_a), tuple(closest_b), theme.current.measure_minimum),
            Distance("Maximum", maximum_value, tuple(far_a), tuple(far_b), theme.current.measure_maximum),
            center,
        ),
    )


def _face_plane(face, plane):
    angle, parallel = _angle(face, plane)
    if not parallel:
        return Measurement("face-plane", angle, False, ())
    offset = float(np.dot(face.center - plane.center, plane.normal))
    foot = face.center - offset * plane.normal
    gap = Distance("Center to plane", abs(offset), tuple(face.center), tuple(foot), theme.current.measure_center)
    return Measurement("face-plane", angle, True, (gap,))


def _planes(first, second):
    angle, parallel = _angle(first, second)
    if not parallel:
        return Measurement("planes", angle, False, ())
    offset = float(np.dot(second.center - first.center, second.normal))
    foot = first.center + offset * second.normal  # the first origin, moved onto the second plane
    gap = Distance("Between planes", abs(offset), tuple(first.center), tuple(foot), theme.current.measure_center)
    return Measurement("planes", angle, True, (gap,))


def _distance(label, a, b, color):
    return Distance(label, float(np.linalg.norm(b - a)), tuple(a), tuple(b), color)


def _maximum(triangles_a, triangles_b):
    corners_a = np.unique(triangles_a.reshape(-1, 3), axis=0)
    corners_b = np.unique(triangles_b.reshape(-1, 3), axis=0)
    gaps = np.linalg.norm(corners_a[:, None, :] - corners_b[None, :, :], axis=2)
    i, j = np.unravel_index(np.argmax(gaps), gaps.shape)
    return float(gaps[i, j]), corners_a[i], corners_b[j]


# The minimum distance between two flat faces that are not parallel.
#
# Unless the faces cross, the closest pair of points has at least one point on an outline: two points both
# inside their faces could only be closest if the faces were parallel. So it is enough to compare outline
# against outline, and each outline's corners against the inside of the other face. All of it is done on
# whole arrays, which is what makes it quick: the earlier version compared every pair of triangles in turn.

_CHUNK = 200_000  # corner-triangle pairs tested at once, to keep memory modest on very large faces


def _minimum(face_a, face_b):
    hit = _crossing(face_a.outline, face_b)
    if hit is None:
        hit = _crossing(face_b.outline, face_a)
    if hit is not None:
        return 0.0, hit, hit
    best = _closest_segments(face_a.outline, face_b.outline)
    value, corner, foot = _closest_corner(np.unique(face_a.outline.reshape(-1, 3), axis=0), face_b)
    if value < best[0]:
        best = (value, corner, foot)
    value, corner, foot = _closest_corner(np.unique(face_b.outline.reshape(-1, 3), axis=0), face_a)
    if value < best[0]:
        best = (value, foot, corner)
    return best


def _inside_face(points, face):
    """For points lying in the face's plane: which of them are inside the face (inside any of its triangles)."""
    triangles = face.triangles
    edges = triangles[:, [1, 2, 0]] - triangles  # (t, 3, 3): the edge leaving each corner
    scale = max(float(np.abs(edges).max()), 1e-12)
    tolerance = 1e-9 * scale * scale
    inside = np.zeros(len(points), dtype=bool)
    step = max(1, _CHUNK // max(len(triangles), 1))
    for start in range(0, len(points), step):
        chunk = points[start:start + step]
        to_point = chunk[:, None, None, :] - triangles[None]            # (p, t, 3, 3)
        side = np.cross(edges[None], to_point) @ face.normal            # (p, t, 3)
        # A triangle may be wound either way relative to the face normal, so accept all-left or all-right.
        within = (side >= -tolerance).all(axis=2) | (side <= tolerance).all(axis=2)
        inside[start:start + step] = within.any(axis=1)
    return inside


def _crossing(outline, face):
    """A point where an edge of the outline passes through the face, or None."""
    anchor = face.triangles[0, 0]
    start, end = outline[:, 0], outline[:, 1]
    d0 = (start - anchor) @ face.normal
    d1 = (end - anchor) @ face.normal
    crosses = (d0 * d1 <= 0) & (d0 != d1)
    if not crosses.any():
        return None
    t = d0[crosses] / (d0[crosses] - d1[crosses])
    points = start[crosses] + t[:, None] * (end[crosses] - start[crosses])
    inside = _inside_face(points, face)
    return points[np.argmax(inside)] if inside.any() else None


def _closest_corner(corners, face):
    """The corner nearest to the inside of the face, measured straight down onto it:
    (distance, corner, the point on the face below it). The distance is infinite if no corner is over the face."""
    height = (corners - face.triangles[0, 0]) @ face.normal
    feet = corners - height[:, None] * face.normal
    distance = np.where(_inside_face(feet, face), np.abs(height), np.inf)
    i = int(np.argmin(distance))
    return float(distance[i]), corners[i], feet[i]


def _closest_segments(first, second):
    """The closest pair of points between two sets of segments, (n, 2, 3) and (m, 2, 3):
    (distance, point on the first, point on the second). The standard clamped solution, for all pairs at once."""
    eps = 1e-12
    p1, d1 = first[:, None, 0], first[:, None, 1] - first[:, None, 0]
    p2, d2 = second[None, :, 0], second[None, :, 1] - second[None, :, 0]
    r = p1 - p2
    a = (d1 * d1).sum(-1)
    e = (d2 * d2).sum(-1)
    f = (d2 * r).sum(-1)
    c = (d1 * r).sum(-1)
    b = (d1 * d2).sum(-1)
    safe_a = np.where(a > eps, a, 1.0)
    safe_e = np.where(e > eps, e, 1.0)
    denominator = a * e - b * b
    usable = denominator > eps
    s = np.where(usable, np.clip((b * f - c * e) / np.where(usable, denominator, 1.0), 0.0, 1.0), 0.0)
    t = (b * s + f) / safe_e
    s = np.where(t < 0, np.clip(-c / safe_a, 0.0, 1.0), np.where(t > 1, np.clip((b - c) / safe_a, 0.0, 1.0), s))
    t = np.clip(t, 0.0, 1.0)
    on_first = p1 + s[..., None] * d1
    on_second = p2 + t[..., None] * d2
    gaps = np.linalg.norm(on_first - on_second, axis=-1)
    i, j = np.unravel_index(int(np.argmin(gaps)), gaps.shape)
    return float(gaps[i, j]), on_first[i, j], on_second[i, j]
