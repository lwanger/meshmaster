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
    """A closed sphere. Each pole is a single vertex, so the faces around it meet exactly."""
    r = diameter / 2
    bands = 16
    rings = []
    for lat in range(1, bands):
        phi = -np.pi / 2 + lat * np.pi / bands
        ring_radius = r * np.cos(phi)
        z = r + r * np.sin(phi)
        for lon in range(SEGMENTS):
            theta = lon * 2 * np.pi / SEGMENTS
            rings.append([ring_radius * np.cos(theta), ring_radius * np.sin(theta), z])
    vertices = np.array([[0.0, 0.0, 0.0]] + rings + [[0.0, 0.0, 2 * r]])
    bottom, top = 0, len(vertices) - 1

    def ring(k, j):
        return 1 + (k - 1) * SEGMENTS + (j % SEGMENTS)

    faces = []
    for j in range(SEGMENTS):
        faces.append((bottom, ring(1, j + 1), ring(1, j)))
        faces.append((top, ring(bands - 1, j), ring(bands - 1, j + 1)))
    for k in range(1, bands - 1):
        for j in range(SEGMENTS):
            a, b = ring(k, j), ring(k, j + 1)
            c, d = ring(k + 1, j), ring(k + 1, j + 1)
            faces.append((a, b, d))
            faces.append((a, d, c))
    return vertices, _orient_outward(vertices, np.array(faces))


def close_holes(vertices, triangles):
    """Cap every open boundary loop with a fan of triangles around the loop's centre, so booleans see a closed surface."""
    triangles = np.asarray(triangles, dtype=int)
    directed = np.vstack([triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [2, 0]]])
    _, inverse, counts = np.unique(np.sort(directed, axis=1), axis=0, return_inverse=True, return_counts=True)
    boundary = directed[counts[inverse.ravel()] == 1]
    if len(boundary) == 0:
        return vertices, triangles
    # The cap runs the opposite way to the open edge, so each edge ends up used once in each direction.
    cap_next = {int(b): int(a) for a, b in boundary}
    refused = ValueError("The open edges do not form a single closed loop, so the holes cannot be capped.")
    if len({int(a) for a, _ in boundary}) != len(boundary) or len(cap_next) != len(boundary):
        raise refused  # a vertex with two open edges leaving it, so the loops are not simple
    vertices = np.asarray(vertices, dtype=float)
    new_vertices, new_triangles = [], []
    next_index = len(vertices)
    seen = set()
    for start in cap_next:
        if start in seen:
            continue
        loop = [start]
        seen.add(start)
        cur = cap_next[start]
        while cur != start:
            if cur in seen:
                raise refused  # the walk ran into a loop that does not come back to its start
            loop.append(cur)
            seen.add(cur)
            cur = cap_next[cur]
        new_vertices.append(vertices[loop].mean(axis=0))
        centre = next_index
        next_index += 1
        n = len(loop)
        new_triangles += [(loop[i], loop[(i + 1) % n], centre) for i in range(n)]
    if new_vertices:
        vertices = np.vstack([vertices, np.array(new_vertices)])
        triangles = np.vstack([triangles, np.array(new_triangles, dtype=int)])
    return vertices, triangles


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
    return close_holes(vertices, triangles)
