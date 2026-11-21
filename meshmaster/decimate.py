"""Reduce the number of triangles in a mesh while keeping its shape (ticket 45).

The reduction keeps the surface closed: a closed mesh stays closed, and an open one keeps its edges. The result is
a plain mesh with fewer triangles; the shape moves a little on flat-to-curved faces.
"""
import numpy as np
import pyvista as pv
from smlibpy import Mesh


def reduction_for(triangles, keep=None, count=None):
    """The fraction of triangles to remove, from either the fraction to keep or the number of triangles wanted.

    Raises:
        ValueError: when neither or both are given, when `keep` is not between 0 and 1 (not including 0), or when
            `count` is not less than the current number of triangles, or is less than 1.
    """
    if (keep is None) == (count is None):
        raise ValueError("give either keep (a fraction, such as 0.5) or count (a number of triangles), not both")
    if keep is not None:
        if not 0 < keep < 1:
            raise ValueError("keep must be more than 0 and less than 1; use 50% for half the triangles")
        return 1.0 - float(keep)
    if count < 1:
        raise ValueError("the count must be at least 1 triangle")
    if count >= triangles:
        raise ValueError(f"the model has {triangles:,} triangles, so a count of {count:,} would not reduce it")
    return 1.0 - count / triangles


def reduce_mesh(mesh, keep=None, count=None):
    """A new mesh with fewer triangles (see reduction_for). The input mesh is not changed."""
    triangles = np.asarray(mesh.triangles)
    reduction = reduction_for(len(triangles), keep=keep, count=count)
    faces = np.hstack([np.full((len(triangles), 1), 3), triangles]).ravel()
    poly = pv.PolyData(np.asarray(mesh.vertices, dtype=float), faces)
    reduced = poly.decimate_pro(reduction, preserve_topology=True)
    out = reduced.faces.reshape(-1, 4)[:, 1:]
    return Mesh(np.asarray(reduced.points, dtype=float), out)
