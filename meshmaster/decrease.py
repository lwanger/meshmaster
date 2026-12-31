"""Fill the creases where shapes meet, so they flow into each other (ticket 60).

The surface is worked out from distances. Every place within `blend` of the shapes is filled (growing the shape), then
everything within `blend` of the space left outside is taken away again (shrinking it back). A bump or a flat face
comes back where it was. A crease does not: a ball of radius `blend` rolled over the outside cannot reach into it, and
what the ball cannot reach stays filled. Several shapes given together come out as one.

The distances are worked out on a grid, and only near the surface, so the time grows with the surface and not with the
space around it. The new surface is then evened out, to take away the small steps the grid leaves. Two things follow
from the grid: sharp outside edges are rounded by about one grid step, and gaps
narrower than twice `blend` are filled too, as creases are.
"""
import os
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import numpy as np
from smlibpy import Mesh

# pyvista and VTK take about a second to load, so they are loaded in the functions that use them, on first use.

USUAL_BLEND = .03       # the blend when none is given, as a share of the longest side
STEPS_PER_BLEND = 4     # grid steps in the blend radius when no detail is given, so that a crease comes out round
MOST_STEPS = 160        # grid steps along the longest side when no detail is given
FEWEST_STEPS = 120      # and no fewer than this, so that a large blend does not lose the small parts
BAND = 2                # grid steps to each side of a surface in which its distances are worked out
MOST_POINTS = 60e6      # the largest grid worked on: about 1 GB of memory
COARSE = 8              # the first look is at every 8th grid point, to find where the surface is
PIECE = 200_000         # points or triangles worked on at a time, between checks for Stop


def usual_detail(size, blend):
    """The grid step used when none is given, for shapes whose longest side is `size`."""
    return min(max(blend / STEPS_PER_BLEND, size / MOST_STEPS), size / FEWEST_STEPS)


@lru_cache(maxsize=1)
def _threads():
    return ThreadPoolExecutor(min(4, os.cpu_count() or 1), thread_name_prefix="decrease")


@lru_cache(maxsize=1)
def _search_on_all_cores():
    """Let VTK search with all cores but one: it uses a single one by default, which takes about four times as long.
    VTK has this setting once for the whole program, so it is made once and stays."""
    from vtkmodules.vtkCommonCore import vtkSMPTools

    vtkSMPTools.SetBackend("STDThread")
    vtkSMPTools.Initialize(max(1, (os.cpu_count() or 1) - 1))


def longest_side(meshes):
    """The longest side of the box around the meshes together."""
    low = np.min([np.min(m.vertices, axis=0) for m in meshes], axis=0)
    return float(np.max(np.max([np.max(m.vertices, axis=0) for m in meshes], axis=0) - low))


def usual_blend(meshes):
    """The blend used when none is given."""
    return longest_side(meshes) * USUAL_BLEND


def _pieces(array, size=PIECE):
    return (array[i:i + size] for i in range(0, len(array), size))


def _solid(mesh):
    """The corners of the mesh's triangles, (n, 3, 3), facing outward. Raises ValueError when it is not closed."""
    vertices, triangles = np.asarray(mesh.vertices, dtype=float), np.asarray(mesh.triangles)
    size = float(np.ptp(vertices, axis=0).max()) if len(vertices) else 0.0
    if not len(triangles) or not size:
        raise ValueError("there is nothing to fill: a model is empty")
    # Points in the same place count as one, and triangles without area are left out.
    _, first, same = np.unique(np.round(vertices / (size * 1e-7)), axis=0, return_index=True, return_inverse=True)
    t = same.ravel()[triangles]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]
    # Closed means each edge is used as often one way as the other.
    ends = np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]).astype(np.int64)
    way = np.where(ends[:, 0] < ends[:, 1], 1, -1)
    ends.sort(axis=1)
    _, edge = np.unique(ends[:, 0] * len(first) + ends[:, 1], return_inverse=True)
    if np.bincount(edge.ravel(), weights=way).any():
        raise ValueError("a model is not closed (its surface has a hole or a flipped triangle), so its inside is "
                         "not known. Check it with is_watertight")
    corners = vertices[first][t]
    volume = np.einsum("ij,ij->i", corners[:, 0], np.cross(corners[:, 1], corners[:, 2])).sum()
    return corners if volume >= 0 else corners[:, ::-1]


class _Grid:
    def __init__(self, low, high, step):
        self.step, self.low = step, low
        self.shape = tuple(int(n) * COARSE + 1 for n in np.ceil((high - low) / step / COARSE))
        if np.prod(self.shape, dtype=float) > MOST_POINTS:
            raise ValueError("the detail is too fine for shapes of this size: give a larger detail")

    def points(self, index):
        return self.low + np.column_stack(np.unravel_index(index, self.shape)) * self.step

    def surface(self, values, level):
        """The surface where the values pass the level, as (vertices, triangles) facing the higher values."""
        import pyvista as pv

        image = pv.ImageData(dimensions=self.shape, spacing=(self.step,) * 3, origin=self.low)
        image["d"] = values.ravel(order="F")
        out = image.contour([level], scalars="d", method="flying_edges", compute_normals=False, compute_scalars=False)
        vertices = np.asarray(out.points, dtype=float)
        triangles = out.faces.reshape(-1, 4)[:, 1:]
        a, b, c = (vertices[triangles[:, k]] for k in range(3))
        inward = np.einsum("ij,ij->", a - self.low, np.cross(b - self.low, c - self.low)) < 0
        return vertices, triangles[:, ::-1] if inward else triangles


def _inside(corners, grid, checkpoint):
    """Which grid points are inside the shapes: along each upright grid line, the surfaces entered but not left."""
    nx, ny, nz = grid.shape
    # Lines a hair beside the grid's own, so that none runs exactly along an edge or through a corner.
    at = (corners - grid.low) / grid.step - [3.1e-5, 4.7e-5, 0]
    count = np.zeros((nx, ny, nz + 1), np.int16)
    low = np.ceil(at[:, :, :2].min(axis=1)).astype(int)
    span = np.floor(at[:, :, :2].max(axis=1)).astype(int) - low + 1
    hits = np.where((span > 0).all(axis=1), span[:, 0] * span[:, 1], 0)
    order = np.flatnonzero(hits)
    total = np.cumsum(hits[order])
    for i in range(int(total[-1] // (PIECE * 5)) + 1 if len(total) else 0):
        checkpoint()
        some = order[(total // (PIECE * 5)) == i]
        which = np.repeat(some, hits[some])
        nth = np.arange(len(which)) - np.repeat(np.cumsum(hits[some]) - hits[some], hits[some])
        x = low[which, 0] + nth // span[which, 1]
        y = low[which, 1] + nth % span[which, 1]
        a, b, c = at[which, 0], at[which, 1], at[which, 2]

        def side(p, q):
            # the same number, but for its sign, for the triangle on the other side of the edge
            flip = (p[:, 0] > q[:, 0]) | ((p[:, 0] == q[:, 0]) & (p[:, 1] > q[:, 1]))
            s, e = np.where(flip[:, None], q, p), np.where(flip[:, None], p, q)
            return np.where(flip, -1, 1) * ((e[:, 0] - s[:, 0]) * (y - s[:, 1]) - (e[:, 1] - s[:, 1]) * (x - s[:, 0]))

        wa, wb, wc = side(b, c), side(c, a), side(a, b)
        up = (wa > 0) & (wb > 0) & (wc > 0)
        hit = up | ((wa < 0) & (wb < 0) & (wc < 0))
        area = (wa + wb + wc)[hit]
        z = (wa[hit] * a[hit, 2] + wb[hit] * b[hit, 2] + wc[hit] * c[hit, 2]) / area
        np.add.at(count, (x[hit], y[hit], np.clip(np.ceil(z).astype(int), 0, nz)), np.where(up[hit], -1, 1))
    return np.cumsum(count, axis=2)[:, :, :nz] > 0


class _Surface:
    """Finds the distance from points to a surface: the nearest corner first, then the triangles around it."""

    def __init__(self, corners, longest, showing=lambda corners: corners):
        import pyvista as pv
        from vtkmodules.vtkCommonDataModel import vtkStaticPointLocator

        done = []
        while len(corners):              # quarter the large triangles, until corners lie close together everywhere
            edge = np.linalg.norm(corners - corners[:, [1, 2, 0]], axis=2).max(axis=1)
            done.append(corners[edge <= longest])
            a, b, c = np.moveaxis(corners[edge > longest], 1, 0)
            ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
            corners = np.concatenate([np.stack(t, axis=1) for t in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])
        self.corners = showing(np.concatenate(done))
        size = float(np.ptp(self.corners.reshape(-1, 3), axis=0).max())
        _, first, same = np.unique(np.round(self.corners.reshape(-1, 3) / (size * 1e-7)).astype(np.int64), axis=0,
                                   return_index=True, return_inverse=True)
        self.vertices = self.corners.reshape(-1, 3)[first]
        same = same.ravel()
        self.around = np.argsort(same, kind="stable") // 3       # the triangles at each vertex, one after another
        self.count = np.bincount(same, minlength=len(first))
        self.start = np.cumsum(self.count) - self.count
        self.poly = pv.PolyData(self.vertices)
        self.poly["i"] = np.arange(len(first), dtype=np.float64)
        self.locator = vtkStaticPointLocator()
        self.locator.SetNumberOfPointsPerBucket(2)

    def _nearest(self, points):
        import pyvista as pv
        from vtkmodules.util.numpy_support import vtk_to_numpy
        from vtkmodules.vtkFiltersPoints import vtkPointInterpolator, vtkVoronoiKernel

        _search_on_all_cores()
        finder = vtkPointInterpolator()
        finder.SetInputData(pv.PolyData(points))
        finder.SetSourceData(self.poly)
        finder.SetKernel(vtkVoronoiKernel())
        finder.SetLocator(self.locator)
        finder.Update()
        return vtk_to_numpy(finder.GetOutput().GetPointData().GetArray("i")).astype(np.int64)

    def distance(self, points):
        near = self._nearest(points)
        count = self.count[near]
        which = np.repeat(np.arange(len(points)), count)
        nth = np.arange(len(which)) - np.repeat(np.cumsum(count) - count, count)
        triangle = self.around[self.start[near][which] + nth]
        # numpy lets other threads work meanwhile, so the triangles are shared out over a few.
        squared = np.concatenate(list(_threads().map(
            lambda some: _to_triangle(points[which[some]], self.corners[triangle[some]]),
            _pieces(np.arange(len(which)), PIECE // 2))) or [np.zeros(0)])
        return np.sqrt(np.minimum.reduceat(squared, np.cumsum(count) - count))


def _showing(corners, inside, grid):
    """The triangles without those buried inside the shapes: the ones with only inside places around them."""
    at = np.floor((corners.mean(axis=1) - grid.low) / grid.step).astype(int)
    buried = np.ones(len(at), bool)
    for corner in np.ndindex(2, 2, 2):
        buried &= inside[tuple((at + corner).T)]
    return corners[~buried]


def _blur(values, radius):
    """The values averaged with those around them, up to `radius` grid steps away, the nearest counting most."""
    weights = np.cos(np.arange(-radius, radius + 1) * np.pi / (2 * radius + 2)) ** 2
    weights = (weights / weights.sum()).astype(np.float32)
    for axis in range(3):
        padded = np.pad(values, [(radius, radius) if k == axis else (0, 0) for k in range(3)], mode="edge")
        n = values.shape[axis]
        values = sum(w * np.take(padded, np.arange(i, i + n), axis) for i, w in enumerate(weights))
    return values


def _even(vertices, triangles):
    """The surface with the small steps left by the grid evened out. Corners move by a fraction of a grid step."""
    import pyvista as pv

    faces = np.hstack([np.full((len(triangles), 1), 3), triangles]).ravel()
    out = pv.PolyData(vertices, faces).smooth_taubin(n_iter=20, pass_band=.05, normalize_coordinates=True)
    return np.asarray(out.points, dtype=float), triangles


def _to_triangle(p, corners):
    """The squared distance from each point to its triangle."""
    a, b, c = corners[:, 0], corners[:, 1], corners[:, 2]
    dot = lambda u, v: np.einsum("ij,ij->i", u, v)  # noqa: E731
    normal = np.cross(b - a, c - a)
    area = np.maximum(dot(normal, normal), 1e-300)
    over = np.ones(len(p), bool)
    best = np.full(len(p), np.inf)
    for s, e in ((a, b), (b, c), (c, a)):
        way, to = e - s, p - s
        over &= dot(np.cross(way, to), normal) >= 0
        t = np.clip(dot(to, way) / np.maximum(dot(way, way), 1e-300), 0, 1)
        gap = to - way * t[:, None]
        best = np.minimum(best, dot(gap, gap))
    return np.where(over, dot(p - a, normal) ** 2 / area, best)


def _distances(surface, grid, near, far, inside, checkpoint):
    """The distance to the shapes at each grid point, negative inside: right between near and far, and on the right
    side of them elsewhere."""
    every = COARSE
    index = np.arange(int(np.prod(grid.shape))).reshape(grid.shape)[::every, ::every, ::every].ravel()
    out = np.full(grid.shape, np.inf, np.float32)
    off = np.zeros(grid.shape, np.float32)        # how far off each value can be: 0 where it was worked out
    sign = np.where(inside, -1, 1).astype(np.float32)
    while True:
        for some in _pieces(index):
            checkpoint()
            out.ravel()[some] = surface.distance(grid.points(some)) * sign.ravel()[some]
            off.ravel()[some] = 0
        if every == 1:
            return out
        # Carry each value to the points around it. It is then off by no more than the way it was carried, over all
        # the looks so far, so what cannot be between near and far is known already, and only the rest is asked for
        # at the next, finer look.
        known, known_off, every = out[::every, ::every, ::every], off[::every, ::every, ::every], every // 2
        shape = tuple(2 * n - 1 for n in known.shape)
        closest = np.ix_(*[np.arange(n) // 2 for n in shape])
        view = out[::every, ::every, ::every]
        view[...] = known[closest]
        slack = off[::every, ::every, ::every]
        moved = sum(np.ix_(*[(np.arange(n) % 2).astype(np.float32) for n in shape]))
        slack[...] = known_off[closest] + every * grid.step * np.sqrt(moved)
        ask = (slack > 0) & (view > near - slack) & (view < far + slack)
        i, j, k = np.nonzero(ask)
        index = np.ravel_multi_index((i * every, j * every, k * every), grid.shape)


def fill_creases(meshes, blend, detail=None, checkpoint=lambda: None):
    """One mesh of all the shapes together, with the creases on it and between them filled.

    Args:
        meshes: closed meshes. They and their parts may overlap.
        blend: the radius the creases are filled to.
        detail: the grid step. None: usual_detail.
        checkpoint: called often, so that the work can be stopped by raising from it.

    Raises:
        ValueError: when blend or detail is not positive, a mesh is not closed, or the detail is too fine.
    """
    if not blend > 0:
        raise ValueError("the blend must be more than 0")
    if detail is not None and not detail > 0:
        raise ValueError("the detail must be more than 0")
    corners = np.concatenate([_solid(mesh) for mesh in meshes])
    low, high = corners.min(axis=(0, 1)), corners.max(axis=(0, 1))
    step = float(detail or usual_detail(float((high - low).max()), blend))
    margin = blend + 3 * step
    grid = _Grid(low - margin, high + margin, step)
    inside = _inside(corners, grid, checkpoint)
    band = BAND * step
    shapes = _Surface(corners, 2 * step, lambda c: _showing(c, inside, grid))
    grown = _distances(shapes, grid, blend - band, blend + band, inside, checkpoint)
    vertices, triangles = grid.surface(grown, blend)
    # Shrink back: a point is in the result when it is at least `blend` deep inside the grown shape. This is right on
    # both sides of the new surface. The distance to the shapes themselves is not: just inside them it can be to a
    # surface hidden close below the outer one, which would leave bumps.
    deep = -_distances(_Surface(vertices[triangles], 2 * step), grid, -blend - band, -blend + band, grown < blend,
                       checkpoint)
    filled = np.clip(blend - deep, -band, band)
    # That leaves a faint line at the rim of each filled crease, and hardly fills a shallow one. Averaging the
    # distances there, and only there, takes both away.
    radius = max(1, round(blend / step * .75))
    checkpoint()
    weight = _blur((~inside & (filled < -.05 * step)).astype(np.float32), radius)
    checkpoint()
    soft = _blur(filled, radius)
    soft = filled + (soft - filled) * np.clip(weight * 4, 0, 1)
    filled = np.where(inside, np.minimum(soft, np.minimum(filled, 0)), soft)      # filling only adds
    return Mesh(*_even(*grid.surface(filled, 0.0)))
