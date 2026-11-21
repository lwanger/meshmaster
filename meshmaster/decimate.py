"""Reduce the number of triangles in a mesh while keeping its shape (ticket 45).

The reduction uses quadric error decimation (VTK's vtkQuadricDecimation), which removes the triangles whose removal
moves the surface least. A closed mesh stays closed: a reduction that would open it is refused. A tolerance, when
given, refuses a reduction that moves the surface further than it allows.
"""
import numpy as np
import pyvista as pv
import vtk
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
        raise ValueError(f"the model has {triangles:,} triangles, not more than {count:,}, so there is nothing to "
                         "remove")
    return 1.0 - count / triangles


def _poly(mesh):
    triangles = np.asarray(mesh.triangles)
    faces = np.hstack([np.full((len(triangles), 1), 3), triangles]).ravel()
    return pv.PolyData(np.asarray(mesh.vertices, dtype=float), faces)


def _samples(poly):
    """Points on the surface: the vertices, the middle of each edge and the middle of each triangle."""
    tri = poly.faces.reshape(-1, 4)[:, 1:]
    v = np.asarray(poly.points, dtype=float)
    a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    return np.vstack([v, (a + b) / 2, (b + c) / 2, (c + a) / 2, (a + b + c) / 3])


def _distances(points, surface):
    """The distance from each point to the nearest place on the surface."""
    locator = vtk.vtkCellLocator()
    locator.SetDataSet(surface)
    locator.BuildLocator()
    closest = [0.0, 0.0, 0.0]
    cell, sub, dist2 = vtk.mutable(0), vtk.mutable(0), vtk.mutable(0.0)
    out = np.empty(len(points))
    for i, point in enumerate(points):
        locator.FindClosestPoint(point, closest, cell, sub, dist2)
        out[i] = float(dist2) ** 0.5
    return out


def farthest_move(original, reduced):
    """How far the surfaces lie from each other: the largest distance from a point of either surface to the
    other. Points on the reduced surface and on the original both count, so a flat face that bulges out or a
    corner that is cut off shows."""
    return float(max(_distances(_samples(reduced), original).max(),
                     _distances(_samples(original), reduced).max()))


def change_of(mesh, reduced):
    """What reducing `mesh` to `reduced` changed: the farthest the surface moved, and the volume before and after."""
    original, result = _poly(mesh), _poly(reduced)
    return {"moved": farthest_move(original, result), "volume_before": float(mesh.volume),
            "volume_after": float(reduced.volume)}


def reduce_mesh(mesh, keep=None, count=None, tolerance=None):
    """A new mesh with fewer triangles (see reduction_for). The input mesh is not changed.

    Args:
        tolerance: the most the surface may move, in the model's units; None means no limit.

    Raises:
        ValueError: as reduction_for; when a closed mesh would be opened; or when the surface would move more than
            the tolerance.
    """
    triangles = np.asarray(mesh.triangles)
    reduction = reduction_for(len(triangles), keep=keep, count=count)
    poly = _poly(mesh)
    reduced = poly.decimate(reduction)
    if poly.is_manifold and not reduced.is_manifold:
        raise ValueError("this reduction would open the surface; keep more triangles")
    if tolerance is not None:
        moved = farthest_move(poly, reduced)
        if moved > tolerance:
            wanted = f"{keep:.0%} of the triangles" if keep is not None else (
                f"{count:,} triangle{'s' if count != 1 else ''}")
            raise ValueError(f"keeping {wanted} would move the surface {moved:.3g}, more than the "
                             f"{tolerance:.3g} allowed; keep more triangles")
    out = reduced.faces.reshape(-1, 4)[:, 1:]
    return Mesh(np.asarray(reduced.points, dtype=float), out)


def reduce_all(meshes, keep=None, count=None, tolerance=None):
    """The reduced meshes of several models, one for each, in the same order.

    With keep, each model keeps that fraction of its own triangles. With count, the count is the total for all of
    them, shared out in proportion to each model's triangles (every model keeps at least one). A model with a single
    triangle is left as it is.

    Raises:
        ValueError: as reduce_mesh, or when the count is not less than the triangles together.
    """
    counts = [len(m.triangles) for m in meshes]
    if count is None:
        return [reduce_mesh(m, keep=keep, tolerance=tolerance) if t > 1 else m
                for m, t in zip(meshes, counts)]
    total = sum(counts)
    if count < 1:
        raise ValueError("the count must be at least 1 triangle")
    if count >= total:
        raise ValueError(f"the models have {total:,} triangles together, not more than {count:,}, so there is "
                         "nothing to remove")
    out = []
    for mesh, t in zip(meshes, counts):
        if t <= 1:
            out.append(mesh)
            continue
        share = max(1, min(t - 1, round(count * t / total)))
        out.append(reduce_mesh(mesh, count=share, tolerance=tolerance))
    return out
