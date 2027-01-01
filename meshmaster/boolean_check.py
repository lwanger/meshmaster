"""Checks that a Boolean on meshes kept what it should, since the kernel can lose a whole part without saying so.

When two surfaces come very close without touching, the kernel's triangle Boolean can return only one of the two
models, or nothing. The result is closed and its volume is possible, so neither gives it away. What does is where the
corners of the inputs ended up: outside the other model, a corner of a joined model must lie on the result's surface.
No Qt and no Project here, so the worker process can import it cheaply. VTK is loaded when it is first needed.
"""
import numpy as np

_SAMPLE = 2000  # the most corners looked at for each separate part of a model
_STRAY = 0.01  # the share of a part's corners that may look wrong: the inside tests err on a corner now and then


def kept(operation, a, b, result):
    """Whether `result` can be the union, difference (a - b) or intersection of the meshes a and b."""
    near = 1e-4 * max(_diagonal(a), _diagonal(b))
    surface = _polydata(result)
    for mesh, other, first in ((a, b, True), (b, a, False)):
        points, part = _corners(mesh)
        inside, outside = _sides(points, _polydata(other), near)
        stays = outside if operation == "union" or (operation == "difference" and first) else inside
        if _many(stays & ~_on(points, surface, 2 * near), stays, part):
            return False
        if operation == "difference" and first and _many(inside & _on(points, surface, near), inside, part):
            return False  # what should have been cut away is still there
    return True


def apart(a, b):
    """Whether the two meshes share nothing: their surfaces do not cross and neither holds a part of the other."""
    if np.any(np.min(a.vertices, axis=0) > np.max(b.vertices, axis=0)) or \
            np.any(np.min(b.vertices, axis=0) > np.max(a.vertices, axis=0)):
        return True
    first, second = _polydata(a), _polydata(b)
    if _touch(first, second):
        return False
    for mesh, other in ((a, second), (b, first)):
        points, part = _corners(mesh)
        inside, _ = _sides(points, other, 0.0)
        if _many(inside, np.ones(len(points), dtype=bool), part):
            return False
    return True


def _touch(first, second):
    """Whether the two surfaces cross or touch anywhere. vtkIntersectionPolyDataFilter answers this too, but it can
    take the whole process down when faces lie exactly flush."""
    from vtkmodules.vtkCommonTransforms import vtkTransform
    from vtkmodules.vtkFiltersModeling import vtkCollisionDetectionFilter

    collision = vtkCollisionDetectionFilter()
    for i, surface in enumerate((first, second)):
        collision.SetInputData(i, surface)
        collision.SetTransform(i, vtkTransform())
    collision.SetCollisionModeToFirstContact()
    collision.Update()
    return collision.GetNumberOfContacts() > 0


def _diagonal(mesh):
    vertices = np.asarray(mesh.vertices)
    return float(np.linalg.norm(np.ptp(vertices, axis=0))) if len(vertices) else 0.0


def _many(wrong, of, part):
    """Whether, in any one part, more than a stray few of the corners `of` are `wrong`."""
    return any(np.count_nonzero(wrong[part == p]) > _STRAY * np.count_nonzero(of[part == p]) for p in np.unique(part))


def _polydata(mesh):
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData

    points, cells, surface = vtkPoints(), vtkCellArray(), vtkPolyData()
    points.SetData(numpy_to_vtk(np.ascontiguousarray(mesh.vertices, dtype=np.float64).reshape(-1, 3), deep=True))
    triangles = np.asarray(mesh.triangles, dtype=np.int64).reshape(-1, 3)
    rows = np.column_stack([np.full(len(triangles), 3, dtype=np.int64), triangles])
    cells.ImportLegacyFormat(numpy_to_vtkIdTypeArray(rows.ravel(), deep=True))
    surface.SetPoints(points)
    surface.SetPolys(cells)
    return surface


def _corners(mesh):
    """Corners spread evenly over each separate part of the mesh, and the number of the part each belongs to."""
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkFiltersCore import vtkPolyDataConnectivityFilter

    parts = vtkPolyDataConnectivityFilter()
    parts.SetInputData(_polydata(mesh))
    parts.SetExtractionModeToAllRegions()
    parts.ColorRegionsOn()
    parts.Update()
    found = parts.GetOutput()
    points = vtk_to_numpy(found.GetPoints().GetData()).astype(float)
    part = vtk_to_numpy(found.GetPointData().GetArray("RegionId"))
    chosen = []
    for p in np.unique(part):
        own = np.flatnonzero(part == p)
        chosen.append(own[::-(-len(own) // _SAMPLE)])
    chosen = np.concatenate(chosen)
    return points[chosen], part[chosen]


def _distances(points, surface):
    """How far each point is from the surface; negative inside it."""
    from vtkmodules.util.numpy_support import numpy_to_vtk, vtk_to_numpy
    from vtkmodules.vtkCommonCore import vtkDoubleArray
    from vtkmodules.vtkFiltersCore import vtkImplicitPolyDataDistance

    if surface.GetNumberOfCells() == 0:
        return np.full(len(points), np.inf)
    distance, answer = vtkImplicitPolyDataDistance(), vtkDoubleArray()
    distance.SetInput(surface)
    distance.FunctionValue(numpy_to_vtk(np.ascontiguousarray(points), deep=True), answer)
    return vtk_to_numpy(answer).copy()


def _on(points, surface, near):
    return np.abs(_distances(points, surface)) <= near


def _sides(points, surface, near):
    """(inside, outside): the points clearly inside the closed surface, and those clearly outside it. A point counts
    only when two ways of telling agree, since each is now and then wrong, near a sharp crease or along an edge."""
    from vtkmodules.util.numpy_support import numpy_to_vtk, vtk_to_numpy
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkPolyData
    from vtkmodules.vtkFiltersModeling import vtkSelectEnclosedPoints

    distance = _distances(points, surface)
    if surface.GetNumberOfCells() == 0:
        return np.zeros(len(points), dtype=bool), np.ones(len(points), dtype=bool)
    cloud, holder = vtkPoints(), vtkPolyData()
    cloud.SetData(numpy_to_vtk(np.ascontiguousarray(points), deep=True))
    holder.SetPoints(cloud)
    enclosed = vtkSelectEnclosedPoints()
    enclosed.SetInputData(holder)
    enclosed.SetSurfaceData(surface)
    enclosed.SetTolerance(1e-6)
    enclosed.Update()
    within = vtk_to_numpy(enclosed.GetOutput().GetPointData().GetArray("SelectedPoints")).astype(bool)
    return within & (distance < -near), ~within & (distance > near)
