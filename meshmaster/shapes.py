"""Built-in shapes. Each shape sits on z = 0 and is centered on x and y."""
import numpy as np

from meshmaster import settings

# Normally None: round shapes use the shape_segments setting. A number here overrides the setting (tests
# set it to get a fine or coarse shape no matter what the user's settings say).
SEGMENTS = None


def _segments(sides=None):
    """How many sides a round shape has: `sides` when given (this shape only), else the module override or the setting."""
    if sides is not None:
        sides = int(sides)
        if not 3 <= sides <= 256:
            raise ValueError("Sides must be between 3 and 256.")
        return sides
    return SEGMENTS if SEGMENTS is not None else settings.get().shape_segments


def _orient_outward(vertices, triangles):
    center = vertices.mean(axis=0)
    a, b, c = (vertices[triangles[:, i]] for i in range(3))
    normals = np.cross(b - a, c - a)
    flip = np.einsum("ij,ij->i", normals, (a + b + c) / 3 - center) < 0
    triangles = triangles.copy()
    triangles[flip] = triangles[flip][:, [0, 2, 1]]
    return triangles


def _fan(ring_indices, center_index):
    n = len(ring_indices)
    return [(center_index, ring_indices[i], ring_indices[(i + 1) % n]) for i in range(n)]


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


def cylinder(diameter, height, segments=None):
    r = diameter / 2
    segments = _segments(segments)
    bottom = _ring(r, 0.0, segments)
    top = _ring(r, height, segments)
    vertices = np.vstack([bottom, top, [[0, 0, 0]], [[0, 0, height]]])
    center_bottom, center_top = 2 * segments, 2 * segments + 1
    b = list(range(segments))
    t = list(range(segments, 2 * segments))
    faces = []
    for i in range(segments):
        j = (i + 1) % segments
        faces += [(b[i], b[j], t[j]), (b[i], t[j], t[i])]
    faces += _fan(b, center_bottom) + _fan(t, center_top)
    return vertices, _orient_outward(vertices, np.array(faces))


def _pyramid_like(sides, base_radius, height):
    ring = _ring(base_radius, 0.0, sides)
    apex = np.array([[0, 0, height]])
    center = np.array([[0, 0, 0]])
    vertices = np.vstack([ring, apex, center])
    apex_i, center_i = sides, sides + 1
    faces = [(i, (i + 1) % sides, apex_i) for i in range(sides)]
    faces += _fan(list(range(sides)), center_i)
    return vertices, _orient_outward(vertices, np.array(faces))


def pyramid(sides, base, height):
    return _pyramid_like(sides, base / 2, height)


def cone(diameter, height, segments=None):
    return _pyramid_like(_segments(segments), diameter / 2, height)


def sphere(diameter, segments=None):
    """A closed sphere. Each pole is a single vertex, so the faces around it meet exactly.

    There are half as many bands from bottom to top as sides around, so the triangles near the middle are about as
    tall as they are wide; never fewer than 16, nor more than 128, past which only the file gets bigger."""
    r = diameter / 2
    segments = _segments(segments)
    bands = min(max(16, segments // 2), 128)
    rings = []
    for lat in range(1, bands):
        phi = -np.pi / 2 + lat * np.pi / bands
        ring_radius = r * np.cos(phi)
        z = r + r * np.sin(phi)
        for lon in range(segments):
            theta = lon * 2 * np.pi / segments
            rings.append([ring_radius * np.cos(theta), ring_radius * np.sin(theta), z])
    vertices = np.array([[0.0, 0.0, 0.0]] + rings + [[0.0, 0.0, 2 * r]])
    bottom, top = 0, len(vertices) - 1

    def ring(k, j):
        return 1 + (k - 1) * segments + (j % segments)

    faces = []
    for j in range(segments):
        faces.append((bottom, ring(1, j + 1), ring(1, j)))
        faces.append((top, ring(bands - 1, j), ring(bands - 1, j + 1)))
    for k in range(1, bands - 1):
        for j in range(segments):
            a, b = ring(k, j), ring(k, j + 1)
            c, d = ring(k + 1, j), ring(k + 1, j + 1)
            faces.append((a, b, d))
            faces.append((a, d, c))
    return vertices, _orient_outward(vertices, np.array(faces))


def _lathe(profile, segments, closed):
    """Turn a profile of (radius, z) points about the z axis into a closed surface.

    The profile runs counterclockwise in the (radius, z) plane, so the solid is on its left and every triangle
    faces outward. `closed` joins its last point back to its first (tube, torus); otherwise it runs from a point
    on the axis to another point on the axis (capsule). Points on the axis become one shared vertex."""
    profile = np.asarray(profile, dtype=float)
    n = len(profile)
    vertices, index = [], {}
    for k, (radius, z) in enumerate(profile):
        if radius <= 1e-12:
            index[k] = [len(vertices)] * segments
            vertices.append([0.0, 0.0, z])
        else:
            index[k] = []
            for j in range(segments):
                angle = j * 2 * np.pi / segments
                index[k].append(len(vertices))
                vertices.append([radius * np.cos(angle), radius * np.sin(angle), z])
    faces = []
    for k in range(n if closed else n - 1):
        k2 = (k + 1) % n
        for j in range(segments):
            j2 = (j + 1) % segments
            a, b, c, d = index[k][j], index[k][j2], index[k2][j], index[k2][j2]
            for tri in ((a, b, d), (a, d, c)):
                if len(set(tri)) == 3:
                    faces.append(tri)
    return np.array(vertices), np.array(faces, dtype=int)


def tube(outer_diameter, inner_diameter, height, segments=None):
    """A pipe: a cylinder with a round hole all the way through."""
    if inner_diameter <= 0 or outer_diameter <= 0 or height <= 0:
        raise ValueError("Diameters and height must be more than zero.")
    if inner_diameter >= outer_diameter:
        raise ValueError("The inner diameter must be smaller than the outer diameter.")
    ro, ri = outer_diameter / 2, inner_diameter / 2
    return _lathe([(ro, 0.0), (ro, height), (ri, height), (ri, 0.0)], _segments(segments), closed=True)


def torus(ring_diameter, thickness, segments=None):
    """A ring: a tube of the given thickness bent round a circle whose diameter is measured along its center line."""
    if ring_diameter <= 0 or thickness <= 0:
        raise ValueError("The ring diameter and thickness must be more than zero.")
    if thickness >= ring_diameter:
        raise ValueError("The thickness must be less than the ring diameter.")
    sides = _segments(segments)
    major, minor = ring_diameter / 2, thickness / 2
    around = max(8, sides // 2)
    phi = np.arange(around) * 2 * np.pi / around
    profile = np.column_stack([major + minor * np.cos(phi), minor + minor * np.sin(phi)])
    return _lathe(profile, sides, closed=True)


def capsule(diameter, length, segments=None):
    """A cylinder with a half sphere on each end. `length` is overall, tip to tip."""
    if diameter <= 0:
        raise ValueError("The diameter must be more than zero.")
    if length < diameter:
        raise ValueError("The length must be at least the diameter.")
    sides = _segments(segments)
    r = diameter / 2
    steps = max(3, sides // 4)
    low = [(r * np.cos(a), r + r * np.sin(a)) for a in np.linspace(-np.pi / 2, 0, steps + 1)]
    high = [(r * np.cos(a), length - r + r * np.sin(a)) for a in np.linspace(0, np.pi / 2, steps + 1)]
    profile = low + (high if length > diameter else high[1:])
    profile[0] = (0.0, 0.0)
    profile[-1] = (0.0, float(length))
    return _lathe(profile, sides, closed=False)


def close_holes(vertices, triangles):
    """Cap every open boundary loop with a fan of triangles around the loop's center, so booleans see a closed surface."""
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
        center = next_index
        next_index += 1
        n = len(loop)
        new_triangles += [(loop[i], loop[(i + 1) % n], center) for i in range(n)]
    if new_vertices:
        vertices = np.vstack([vertices, np.array(new_vertices)])
        triangles = np.vstack([triangles, np.array(new_triangles, dtype=int)])
    return vertices, triangles
