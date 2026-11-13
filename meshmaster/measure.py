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
    angle: float  # degrees between the faces, ignoring which way each faces; 0 for parallel faces
    parallel: bool
    distances: tuple  # one distance for parallel faces; minimum, maximum and centre otherwise


def measure_faces(model_a, region_a, model_b, region_b):
    triangles_a, normal_a, centre_a = _face(model_a, region_a)
    triangles_b, normal_b, centre_b = _face(model_b, region_b)
    cos = abs(float(np.dot(normal_a, normal_b)))
    angle = float(np.degrees(np.arccos(min(cos, 1.0))))
    parallel = cos >= PARALLEL_COS
    centre = _distance("Centre to centre", centre_a, centre_b, CENTRE_COLOR)
    if parallel:
        return Measurement(angle=angle, parallel=True, distances=(centre,))
    minimum_value, closest_a, closest_b = _minimum(triangles_a, triangles_b)
    maximum_value, far_a, far_b = _maximum(triangles_a, triangles_b)
    return Measurement(
        angle=angle, parallel=False,
        distances=(
            Distance("Minimum", minimum_value, tuple(closest_a), tuple(closest_b), MINIMUM_COLOR),
            Distance("Maximum", maximum_value, tuple(far_a), tuple(far_b), MAXIMUM_COLOR),
            centre,
        ),
    )


def _face(model, region):
    triangles = np.asarray(model.mesh.vertices)[np.asarray(model.mesh.triangles)[list(region)]]
    first = triangles[0]
    normal = np.cross(first[1] - first[0], first[2] - first[0])
    normal = normal / np.linalg.norm(normal)
    centre = np.unique(triangles.reshape(-1, 3), axis=0).mean(axis=0)
    return triangles, normal, centre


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
