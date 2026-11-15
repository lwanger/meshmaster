"""Flat faces and the closed-surface check. Both need each triangle's neighbors, which is slow to work out
on a large mesh, so the tables are built once per mesh and kept. A Mesh is never edited in place (every
change makes a new one), so a kept table can never go stale."""
from collections import OrderedDict

import numpy as np

from meshmaster import settings

# Above this many triangles a pick takes the single triangle, not the whole flat face: finding the face
# means a first pass over the whole mesh, which is what gets slow. Normally None: the single_triangle_above
# setting decides. A number here overrides the setting (tests set it).
SINGLE_TRIANGLE_ABOVE = None
_KEPT = 6  # meshes whose tables are kept at once

_tables = OrderedDict()   # id(mesh) -> (mesh, normals, starts, neighbors)
_closed = OrderedDict()   # id(mesh) -> (mesh, bool)


def _remember(cache, mesh, value):
    cache[id(mesh)] = (mesh, value)
    cache.move_to_end(id(mesh))
    while len(cache) > _KEPT:
        cache.popitem(last=False)
    return value


def _recall(cache, mesh):
    entry = cache.get(id(mesh))
    if entry is not None and entry[0] is mesh:
        cache.move_to_end(id(mesh))
        return entry[1]
    return None


def _edge_keys(mesh):
    """One whole number per triangle edge (three per triangle), the same for both directions of an edge."""
    tris = np.asarray(mesh.triangles)
    edges = np.sort(np.vstack([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1)
    return edges[:, 0].astype(np.int64) * len(mesh.vertices) + edges[:, 1]


def _build_tables(mesh):
    """Unit normal per triangle, and each triangle's neighbors across an edge (as starts into one long list)."""
    tris = np.asarray(mesh.triangles)
    corners = np.asarray(mesh.vertices, dtype=float)[tris]
    normals = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    lengths = np.linalg.norm(normals, axis=1)
    lengths[lengths == 0] = 1.0
    normals = normals / lengths[:, None]
    keys = _edge_keys(mesh)
    order = np.argsort(keys, kind="stable")
    shared = np.where(keys[order][1:] == keys[order][:-1])[0]
    owners = np.tile(np.arange(len(tris)), 3)
    a, b = owners[order[shared]], owners[order[shared + 1]]
    source = np.concatenate([a, b])
    target = np.concatenate([b, a])
    by_source = np.argsort(source, kind="stable")
    neighbors = target[by_source]
    starts = np.searchsorted(source[by_source], np.arange(len(tris) + 1))
    return normals, starts, neighbors


def flat_face(mesh, index, cos_tol=0.9999, single=False):
    """The triangles of the flat face that triangle `index` belongs to: the connected triangles that face the
    same way, as a sorted tuple of triangle indices. With `single`, or on a mesh over SINGLE_TRIANGLE_ABOVE
    triangles, just that one triangle."""
    limit = SINGLE_TRIANGLE_ABOVE if SINGLE_TRIANGLE_ABOVE is not None else settings.get().single_triangle_above
    if single or len(mesh.triangles) > limit:
        return (int(index),)
    tables = _recall(_tables, mesh)
    if tables is None:
        tables = _remember(_tables, mesh, _build_tables(mesh))
    normals, starts, neighbors = tables
    target = normals[index]
    region, stack = {int(index)}, [int(index)]
    while stack:
        current = stack.pop()
        for other in neighbors[starts[current]:starts[current + 1]].tolist():
            if other not in region and float(np.dot(normals[other], target)) > cos_tol:
                region.add(other)
                stack.append(other)
    return tuple(sorted(region))


def _edge_counts(mesh):
    """How many triangles use each edge."""
    return np.unique(_edge_keys(mesh), return_counts=True)[1]


def is_closed(mesh):
    """True when every edge is shared by exactly two triangles: the surface has no holes and no fins."""
    known = _recall(_closed, mesh)
    if known is None:
        known = _remember(_closed, mesh, bool(np.all(_edge_counts(mesh) == 2)))
    return known
