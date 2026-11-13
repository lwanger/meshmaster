"""Measurements between two selected faces. Worked out from the mesh each time; never stored."""

from dataclasses import dataclass

import numpy as np

MINIMUM_COLOR = "#1f6feb"
MAXIMUM_COLOR = "#d1242f"
CENTRE_COLOR = "#1a7f37"
ANGLE_COLOR = "#55554f"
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
    """A face (its triangles and centre) or a plane (a point on it, and its normal)."""
    kind: str  # "face" or "plane"
    normal: np.ndarray
    centre: np.ndarray  # a face's centre, or a plane's origin
    triangles: np.ndarray | None  # faces only


def face_item(model, region):
    triangles = np.asarray(model.mesh.vertices)[np.asarray(model.mesh.triangles)[list(region)]]
    first = triangles[0]
    normal = np.cross(first[1] - first[0], first[2] - first[0])
    normal = normal / np.linalg.norm(normal)
    centre = np.unique(triangles.reshape(-1, 3), axis=0).mean(axis=0)
    return Item("face", normal, centre, triangles)


def plane_item(plane):
    return Item("plane", np.asarray(plane.normal, dtype=float), np.asarray(plane.origin, dtype=float), None)


def measure(first, second):
    """Angle and distances between two items. Two faces: angle, and when parallel one centre-to-centre
    distance, otherwise minimum, maximum and centre-to-centre distances. A face and a plane: angle, and when
    the face is parallel to the plane the distance from the face centre to the plane (the gap). Two planes:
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
    centre = _distance("Centre to centre", face_a.centre, face_b.centre, CENTRE_COLOR)
    if parallel:
        return Measurement("faces", angle, True, (centre,))
    minimum_value, closest_a, closest_b = _minimum(face_a.triangles, face_b.triangles)
    maximum_value, far_a, far_b = _maximum(face_a.triangles, face_b.triangles)
    return Measurement(
        "faces", angle, False,
        (
            Distance("Minimum", minimum_value, tuple(closest_a), tuple(closest_b), MINIMUM_COLOR),
            Distance("Maximum", maximum_value, tuple(far_a), tuple(far_b), MAXIMUM_COLOR),
            centre,
        ),
    )


def _face_plane(face, plane):
    angle, parallel = _angle(face, plane)
    if not parallel:
        return Measurement("face-plane", angle, False, ())
    offset = float(np.dot(face.centre - plane.centre, plane.normal))
    foot = face.centre - offset * plane.normal
    gap = Distance("Centre to plane", abs(offset), tuple(face.centre), tuple(foot), CENTRE_COLOR)
    return Measurement("face-plane", angle, True, (gap,))


def _planes(first, second):
    angle, parallel = _angle(first, second)
    if not parallel:
        return Measurement("planes", angle, False, ())
    offset = float(np.dot(second.centre - first.centre, second.normal))
    foot = first.centre + offset * second.normal  # the first origin, moved onto the second plane
    gap = Distance("Between planes", abs(offset), tuple(first.centre), tuple(foot), CENTRE_COLOR)
    return Measurement("planes", angle, True, (gap,))


def _distance(label, a, b, color):
    return Distance(label, float(np.linalg.norm(b - a)), tuple(a), tuple(b), color)


def _maximum(triangles_a, triangles_b):
    corners_a = np.unique(triangles_a.reshape(-1, 3), axis=0)
    corners_b = np.unique(triangles_b.reshape(-1, 3), axis=0)
    gaps = np.linalg.norm(corners_a[:, None, :] - corners_b[None, :, :], axis=2)
    i, j = np.unravel_index(np.argmax(gaps), gaps.shape)
    return float(gaps[i, j]), corners_a[i], corners_b[j]


def _minimum(triangles_a, triangles_b):
    best = None
    for tri_a in triangles_a:
        for tri_b in triangles_b:
            value, a, b = _triangle_distance(tri_a, tri_b)
            if best is None or value < best[0]:
                best = (value, a, b)
            if value == 0.0:
                return best
    return best


# Distances between triangles. Each returns (distance, point on the first, point on the second).

def _triangle_distance(tri_a, tri_b):
    for p, q in _edges(tri_a):
        hit = _segment_hits_triangle(p, q, tri_b)
        if hit is not None:
            return 0.0, hit, hit
    for p, q in _edges(tri_b):
        hit = _segment_hits_triangle(p, q, tri_a)
        if hit is not None:
            return 0.0, hit, hit
    candidates = []
    for p in tri_a:
        candidates.append((p, _closest_on_triangle(p, tri_b)))
    for q in tri_b:
        candidates.append((_closest_on_triangle(q, tri_a), q))
    for p, q in _edges(tri_a):
        for r, s in _edges(tri_b):
            candidates.append(_closest_between_segments(p, q, r, s))
    value, a, b = min(((float(np.linalg.norm(b - a)), a, b) for a, b in candidates), key=lambda c: c[0])
    return value, a, b


def _edges(tri):
    return [(tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])]


def _inside(point, tri, normal):
    for u, v in _edges(tri):
        if np.dot(np.cross(v - u, point - u), normal) < -1e-9:
            return False
    return True


def _closest_on_segment(p, a, b):
    ab = b - a
    length_sq = float(np.dot(ab, ab))
    if length_sq == 0.0:
        return a
    t = min(max(float(np.dot(p - a, ab)) / length_sq, 0.0), 1.0)
    return a + t * ab


def _closest_on_triangle(p, tri):
    a, b, c = tri
    normal = np.cross(b - a, c - a)
    normal = normal / np.linalg.norm(normal)
    flat = p - np.dot(p - a, normal) * normal
    if _inside(flat, tri, normal):
        return flat
    options = [_closest_on_segment(p, u, v) for u, v in _edges(tri)]
    return min(options, key=lambda q: np.linalg.norm(p - q))


def _segment_hits_triangle(p, q, tri):
    a, b, c = tri
    normal = np.cross(b - a, c - a)
    normal = normal / np.linalg.norm(normal)
    direction = q - p
    denominator = float(np.dot(normal, direction))
    if abs(denominator) < 1e-12:
        return None
    t = float(np.dot(normal, a - p)) / denominator
    if t < 0.0 or t > 1.0:
        return None
    hit = p + t * direction
    return hit if _inside(hit, tri, normal) else None


def _closest_between_segments(p1, q1, p2, q2):
    """Closest points between two segments (the standard clamped solution)."""
    d1, d2 = q1 - p1, q2 - p2
    r = p1 - p2
    a = float(np.dot(d1, d1))
    e = float(np.dot(d2, d2))
    f = float(np.dot(d2, r))
    if a <= 1e-12 and e <= 1e-12:
        s = t = 0.0
    elif a <= 1e-12:
        s, t = 0.0, min(max(f / e, 0.0), 1.0)
    else:
        c = float(np.dot(d1, r))
        if e <= 1e-12:
            t, s = 0.0, min(max(-c / a, 0.0), 1.0)
        else:
            b = float(np.dot(d1, d2))
            denominator = a * e - b * b
            s = min(max((b * f - c * e) / denominator, 0.0), 1.0) if denominator > 1e-12 else 0.0
            t = (b * s + f) / e
            if t < 0.0:
                t, s = 0.0, min(max(-c / a, 0.0), 1.0)
            elif t > 1.0:
                t, s = 1.0, min(max((b - c) / a, 0.0), 1.0)
    return p1 + s * d1, p2 + t * d2
