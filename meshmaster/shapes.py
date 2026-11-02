"""Built-in shapes. Each shape sits on the build plate (z = 0) and is centred on x and y."""
from pathlib import Path

import numpy as np

SEGMENTS = 32


def _orient_outward(vertices, triangles):
    centre = vertices.mean(axis=0)
    a, b, c = (vertices[triangles[:, i]] for i in range(3))
    normals = np.cross(b - a, c - a)
    flip = np.einsum("ij,ij->i", normals, (a + b + c) / 3 - centre) < 0
    triangles = triangles.copy()
    triangles[flip] = triangles[flip][:, [0, 2, 1]]
    return triangles


def _fan(ring_indices, centre_index):
    n = len(ring_indices)
    return [(centre_index, ring_indices[i], ring_indices[(i + 1) % n]) for i in range(n)]


def box(size):
    x, y, z = size
    vertices = np.array([[0, 0, 0], [x, 0, 0], [x, y, 0], [0, y, 0],
                         [0, 0, z], [x, 0, z], [x, y, z], [0, y, z]], dtype=float)
    vertices[:, 0] -= x / 2
    vertices[:, 1] -= y / 2
    faces = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
             (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    return vertices, _orient_outward(vertices, np.array(faces))


def _ring(radius, z, count, offset=0.0):
    angles = offset + np.arange(count) * 2 * np.pi / count
    return np.column_stack([radius * np.cos(angles), radius * np.sin(angles), np.full(count, z)])


def cylinder(diameter, height):
    r = diameter / 2
    bottom = _ring(r, 0.0, SEGMENTS)
    top = _ring(r, height, SEGMENTS)
    vertices = np.vstack([bottom, top, [[0, 0, 0]], [[0, 0, height]]])
    centre_bottom, centre_top = 2 * SEGMENTS, 2 * SEGMENTS + 1
    b = list(range(SEGMENTS))
    t = list(range(SEGMENTS, 2 * SEGMENTS))
    faces = []
    for i in range(SEGMENTS):
        j = (i + 1) % SEGMENTS
        faces += [(b[i], b[j], t[j]), (b[i], t[j], t[i])]
    faces += _fan(b, centre_bottom) + _fan(t, centre_top)
    return vertices, _orient_outward(vertices, np.array(faces))


def _pyramid_like(sides, base_radius, height, apex_at_top=True):
    ring = _ring(base_radius, 0.0, sides)
    apex = np.array([[0, 0, height]])
    centre = np.array([[0, 0, 0]])
    vertices = np.vstack([ring, apex, centre])
    apex_i, centre_i = sides, sides + 1
    faces = [(i, (i + 1) % sides, apex_i) for i in range(sides)]
    faces += _fan(list(range(sides)), centre_i)
    return vertices, _orient_outward(vertices, np.array(faces))


def pyramid(sides, base, height):
    return _pyramid_like(sides, base / 2, height)


def cone(diameter, height):
    return _pyramid_like(SEGMENTS, diameter / 2, height)


def sphere(diameter):
    r = diameter / 2
    bands = 16
    vertices = []
    for lat in range(bands + 1):
        phi = -np.pi / 2 + lat * np.pi / bands
        ring_radius = r * np.cos(phi)
        z = r + r * np.sin(phi)
        for lon in range(SEGMENTS):
            theta = lon * 2 * np.pi / SEGMENTS
            vertices.append([ring_radius * np.cos(theta), ring_radius * np.sin(theta), z])
    vertices = np.array(vertices)
    faces = []
    for lat in range(bands):
        for lon in range(SEGMENTS):
            a = lat * SEGMENTS + lon
            b = lat * SEGMENTS + (lon + 1) % SEGMENTS
            c = a + SEGMENTS
            d = b + SEGMENTS
            if lat != 0:
                faces.append((a, b, d))
            if lat != bands - 1:
                faces.append((a, d, c))
    return vertices, _orient_outward(vertices, np.array(faces))


TEAPOT_PATH = Path(__file__).resolve().parents[1] / "assets" / "teapot.stl"


def teapot(size=1.0):
    """The Utah teapot, scaled so its largest dimension is `size`."""
    from smlibpy import import_stl

    mesh = import_stl(str(TEAPOT_PATH))
    vertices = np.asarray(mesh.vertices, dtype=float).copy()
    triangles = np.asarray(mesh.triangles, dtype=int).copy()
    low, high = vertices.min(axis=0), vertices.max(axis=0)
    vertices *= size / (high - low).max()
    low, high = vertices.min(axis=0), vertices.max(axis=0)
    vertices -= [(low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2]]
    return vertices, triangles
