"""Finds parts of one mesh that cross each other. A boolean needs a surface that does not cut through itself."""
import numpy as np
from smlibpy import Mesh

# pyvista and VTK take about a second to load and only the check for crossing parts uses them, so they are
# loaded there, on first use: a script run with no window, or the MCP server, starts without them.


def _polydata(vertices, triangles):
    import pyvista as pv

    faces = np.hstack([np.full((len(triangles), 1), 3), np.asarray(triangles)]).ravel()
    return pv.PolyData(np.asarray(vertices, dtype=float), faces)


def overlapping_shells(mesh):
    """Pairs (i, j) of separate parts (shells) of the mesh whose surfaces intersect.

    Parts whose bounding boxes do not overlap are skipped, so a mesh made of separate, apart parts
    costs almost nothing to check. Overlap of one part with itself is not checked here.
    """
    if len(mesh.triangles) == 0:
        return []
    from vtkmodules.vtkFiltersGeneral import vtkIntersectionPolyDataFilter

    shells = [body.extract_surface(algorithm="dataset_surface") for body in _polydata(mesh.vertices, mesh.triangles).split_bodies()]
    pairs = []
    for i in range(len(shells)):
        for j in range(i + 1, len(shells)):
            if not _boxes_overlap(shells[i].bounds, shells[j].bounds):
                continue
            filter_ = vtkIntersectionPolyDataFilter()
            filter_.SetInputData(0, shells[i])
            filter_.SetInputData(1, shells[j])
            filter_.Update()
            if filter_.GetOutput().GetNumberOfCells() > 0:
                pairs.append((i, j))
    return pairs


def _boxes_overlap(a, b):
    return all(a[2 * k] <= b[2 * k + 1] and b[2 * k] <= a[2 * k + 1] for k in range(3))


def split_shells(mesh):
    """One Mesh per separate part (shell) of the mesh: parts that share no vertex."""
    vertices, triangles = np.asarray(mesh.vertices), np.asarray(mesh.triangles)
    parent = np.arange(len(vertices))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b, c in triangles:
        for u, v in ((a, b), (b, c)):
            ru, rv = find(u), find(v)
            if ru != rv:
                parent[ru] = rv
    roots = np.array([find(i) for i in range(len(vertices))])
    shells = []
    for root in np.unique(roots[triangles[:, 0]]):
        mask = roots[triangles[:, 0]] == root
        used = np.unique(triangles[mask])
        remap = -np.ones(len(vertices), int)
        remap[used] = np.arange(len(used))
        shells.append(Mesh(vertices[used], remap[triangles[mask]]))
    return shells
