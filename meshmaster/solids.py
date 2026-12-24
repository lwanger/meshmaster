"""Exact solids behind models while they are shaped.

Pushing or pulling a face, splitting one, chamfers and fillets work on an exact solid (an smlibpy Part), not on
triangles. A model's solid is made from its mesh the first time it is shaped: every set of triangles lying in
one plane becomes one face. The result of a shaping step is meshed again for drawing, and the solid is
remembered against that mesh, so the next step starts from the exact solid (a split face stays split, a
fillet stays round). Undo brings back an older mesh, and with it the solid remembered for it. Anything else
that makes a new mesh (a move, a boolean) starts again from the triangles.

Each triangle of a solid's mesh knows which face of the solid it belongs to, so a click picks a face of the
solid, half of a split face included."""
from collections import OrderedDict

import numpy as np
from smlibpy import KernelError, Mesh, ModelingError

MAX_FACES = 5000  # beyond this, exact operations get slow: a mesh with more flat faces is refused
REMEMBERED = 64  # solids kept; older ones are made again from their mesh if needed
ANGLE = _ANGLE = 10.0  # degrees between neighboring triangles on a curved face when meshing a solid
_known = OrderedDict()  # id(mesh) -> Solid (the Solid keeps its mesh alive, so the id stays its own)


class Solid:
    """An exact solid, the mesh drawn for it, and for each triangle of that mesh the index of its face."""

    def __init__(self, part, mesh, face_of_triangle):
        self.part = part
        self.mesh = mesh
        self.face_of_triangle = np.asarray(face_of_triangle, dtype=int)
        self._faces = None
        self._edges = None
        self._ends = None  # where each edge starts and ends, worked out once (see _edge_ends)

    def edges(self):
        if self._edges is None:
            self._edges = list(self.part.edges())
        return self._edges

    def edge_points(self, index, samples=24):
        """Points along an edge, to draw it: its two ends for a straight edge, `samples` along a curve."""
        edge = self.edges()[index]
        count = 2 if edge.geom_type == "line" else samples
        return np.array([tuple(edge.point_at(t)) for t in np.linspace(0.0, 1.0, count)], dtype=float)

    def faces(self):
        if self._faces is None:
            self._faces = list(self.part.faces())
        return self._faces

    def face_at_triangle(self, triangle):
        """The face of the solid that a triangle of its mesh lies on."""
        return self.faces()[int(self.face_of_triangle[triangle])]

    def index_of(self, face):
        return next(i for i, f in enumerate(self.faces()) if f is face or f == face)

    def triangles_of(self, face):
        """The triangles of the mesh that make up a face, in order."""
        index = face if isinstance(face, (int, np.integer)) else self.index_of(face)
        return np.flatnonzero(self.face_of_triangle == index).tolist()


def solid_of(mesh):
    """The exact solid for a model's mesh: the one remembered for it, or one made from its triangles."""
    known = _known.get(id(mesh))
    if known is not None and known.mesh is mesh:
        _known.move_to_end(id(mesh))
        return known
    try:
        part = mesh.to_part(max_faces=MAX_FACES)
    except (ModelingError, KernelError) as error:
        part = _from_shells(mesh)
        if part is None:
            raise ValueError(_why(error)) from error
    return _remember(Solid(part, mesh, face_ids(part, mesh)))


def inside_a_hollow(solid, edges):
    """Whether any of the edges lies on the wall of a hollow sealed inside the solid."""
    try:
        hollows = list(solid.part.voids())
    except (ModelingError, KernelError):
        return False
    if not hollows:
        return False
    size = float(np.max(np.ptp(np.asarray(solid.mesh.vertices, dtype=float), axis=0))) or 1.0
    return any(h.distance_to(tuple(e.point_at(0.5))) < 1e-6 * size for e in edges for h in hollows)


def _from_shells(mesh):
    """The solid for a mesh of several shells, one of them at least a hollow (a shell facing inward, as the
    inside of a hollow box does): each outward shell made a solid and joined, each hollow cut out of them.
    None when that does not give the mesh's volume either."""
    from meshmaster.shells import split_shells

    shells = split_shells(mesh)
    if len(shells) < 2:
        return None
    solid, hollows = None, []
    try:
        for shell in shells:
            if shell.volume < 0:  # facing inward: a hollow
                turned = Mesh(np.asarray(shell.vertices), np.asarray(shell.triangles)[:, ::-1])
                hollows.append(turned.to_part(max_faces=MAX_FACES))
            else:
                part = shell.to_part(max_faces=MAX_FACES)
                solid = part if solid is None else solid.fuse(part)
        if solid is None:
            return None
        if hollows:
            solid = solid.cut(*hollows)
    except (ModelingError, KernelError):
        return None
    if solid is None or not solid.is_valid() or abs(solid.volume - mesh.volume) > 1e-6 * max(abs(mesh.volume), 1e-12):
        return None
    return solid


# ---- loops of edges ------------------------------------------------------------------
#
# A loop is found by walking: from an edge, go on to the edge at its end that carries straight on most nearly,
# and stop at a corner. A round hole made of many flat strips turns a few degrees at each step, so the walk goes
# all the way around its rim; the edge up the wall is a 90 degree turn and is never taken.

LOOP_TURN = 30.0  # degrees: the sharpest turn a loop follows from one edge to the next


def _edge_ends(solid):
    """For every edge: where it starts and ends, and which way it is heading as it leaves each of them."""
    if solid._ends is None:
        edges = solid.edges()
        at = lambda t: np.array([tuple(edge.point_at(t)) for edge in edges], dtype=float).reshape(-1, 3)  # noqa: E731
        start, end = at(0.0), at(1.0)
        solid._ends = (start, end, _units(at(0.02) - start), _units(end - at(0.98)))
    return solid._ends


def _units(vectors):
    length = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.where(length > 0, length, 1.0)


def _tolerance(solid):
    return 1e-6 * (float(np.max(np.ptp(np.asarray(solid.mesh.vertices, dtype=float), axis=0))) or 1.0)


def _next_edge(solid, index, forward, max_turn):
    """The edge that carries on from one end of an edge (its end when `forward`, else its start), and whether
    that one is then walked forward; None at a corner sharper than `max_turn` or where nothing joins."""
    start, end, leaving, arriving = _edge_ends(solid)
    point = end[index] if forward else start[index]
    heading = arriving[index] if forward else -leaving[index]
    near = _tolerance(solid)
    best, best_cos = None, np.cos(np.radians(max_turn)) - 1e-9
    for begins, onward, way in ((start, leaving, True), (end, -arriving, False)):
        for other in np.flatnonzero(np.linalg.norm(begins - point, axis=1) < near):
            if other != index and float(onward[other] @ heading) > best_cos:
                best, best_cos = (int(other), way), float(onward[other] @ heading)
    return best


def edge_loop(solid, index, max_turn=LOOP_TURN):
    """The edges that run on from edge `index` without a sharp corner, in order, and whether they close into a
    loop. An edge that is a whole circle is a loop by itself."""
    start, end, _, _ = _edge_ends(solid)
    index = int(index)
    if not 0 <= index < len(start):
        raise ValueError(f"there is no edge {index}: the edges are numbered 0 to {len(start) - 1}")
    if np.linalg.norm(start[index] - end[index]) < _tolerance(solid):
        return [index], True
    chain, seen = [index], {index}
    for forward in (True, False):
        at, way = index, forward
        while True:
            found = _next_edge(solid, at, way, max_turn)
            if found is None:
                break
            at, way = found
            if at == index:
                return chain, True
            if at in seen:  # ran into itself somewhere else: not a simple loop, stop here
                break
            seen.add(at)
            chain.append(at) if forward else chain.insert(0, at)
    return chain, False


def face_outline(solid, index, direction):
    """The edges of the outline that edge `index` belongs to, on the face beside it that points most nearly
    along `direction`: the way around a box's top from one of its edges."""
    edge = solid.edges()[int(index)]
    index_of = {e: i for i, e in enumerate(solid.edges())}
    direction = np.asarray(direction, dtype=float)
    vertices = np.asarray(solid.mesh.vertices, dtype=float)
    triangles = np.asarray(solid.mesh.triangles)

    def facing(face):
        corners = vertices[triangles[solid.triangles_of(face)]]
        normal = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]).sum(axis=0)
        size = np.linalg.norm(normal)
        return float(normal @ direction) / size if size else -2.0

    beside = [face for face in solid.faces() if edge in face.edges()]
    if not beside:
        return [int(index)]
    face = max(beside, key=facing)
    for wire in face.wires():
        if edge in wire.edges():
            return sorted({index_of[e] for e in wire.edges() if e in index_of})
    return [int(index)]


def nearest_edge(solid, point):
    """The index of the edge nearest a point. Where several are equally near (the point is on a corner), the
    one that belongs to the longest closed loop."""
    point = tuple(float(v) for v in point)
    gaps = np.array([edge.distance_to(point) for edge in solid.edges()], dtype=float)
    if not len(gaps):
        raise ValueError("the model has no edges")
    tied = np.flatnonzero(gaps <= gaps.min() + _tolerance(solid))
    if len(tied) == 1:
        return int(tied[0])

    def rank(index):
        chain, closed = edge_loop(solid, index)
        return (closed, len(chain))

    return int(max(tied, key=rank))


def closed_loops(solid):
    """Every closed loop of edges of the solid, each as its edge indexes in order."""
    loops, seen = [], set()
    for index in range(len(solid.edges())):
        if index in seen:
            continue
        chain, closed = edge_loop(solid, index)
        seen.update(chain)
        if closed:
            loops.append(chain)
    return loops


def loop_facts(solid, chain):
    """What a loop is like, as plain numbers: its middle, its extent, its length, the direction it faces when
    it is flat, and its diameter when it is round."""
    edges = solid.edges()
    points = np.vstack([solid.edge_points(i, samples=25)[:-1] if len(chain) == 1 else solid.edge_points(i, samples=5)
                        for i in chain])
    middle = points.mean(axis=0)
    spread = points - middle
    _, sizes, axes = np.linalg.svd(spread, full_matrices=False)
    flat = sizes[2] <= 1e-6 * max(sizes[0], 1e-12)
    axis = axes[2] * (1.0 if axes[2][np.argmax(np.abs(axes[2]))] > 0 else -1.0)
    corners = np.array([solid.edge_points(i, samples=25)[:-1] if len(chain) == 1 else _edge_ends(solid)[0][[i]]
                        for i in chain]).reshape(-1, 3)
    reach = np.linalg.norm(corners - corners.mean(axis=0), axis=1)
    round_ = bool(flat and len(corners) >= 8 and np.ptp(reach) <= 0.02 * reach.mean())
    return {"edge": int(chain[0]), "edges": len(chain), "center": middle, "size": np.ptp(points, axis=0),
            "length": float(sum(float(edges[i].length) for i in chain)),
            "axis": axis if flat else None, "diameter": 2.0 * float(reach.mean()) if round_ else None}


def line(a, b):
    """A straight edge from a to b, to divide a face with."""
    from smlibpy import Line

    return Line(tuple(float(v) for v in a), tuple(float(v) for v in b))


def known(mesh):
    """The solid remembered for a mesh, or None. Does not make one."""
    solid = _known.get(id(mesh))
    return solid if solid is not None and solid.mesh is mesh else None


def push_pull(solid, face, distance):
    """A new exact solid with the face moved `distance` along its outward normal: out (positive) or in.
    The faces around it are extended or trimmed to meet it. A face that shares its plane with a neighbor (one
    half of a split face) is pushed or pulled on its own: its outline is extruded and added or taken away."""
    part = solid.part
    normal = np.array(tuple(face.normal_at()), dtype=float)
    inside = np.array(tuple(face.interior_point()), dtype=float)
    size = float(np.max(np.ptp(np.asarray(solid.mesh.vertices, dtype=float), axis=0))) or 1.0

    def same_plane(other):
        other_normal = np.array(tuple(other.normal_at()), dtype=float)
        other_inside = np.array(tuple(other.interior_point()), dtype=float)
        return (abs(abs(float(np.dot(other_normal, normal))) - 1) < 1e-9
                and abs(float(np.dot(other_inside - inside, normal))) < 1e-9 * size)

    def as_block():  # the face's outline extruded, added or taken away: its neighbors stay where they are
        block = face.extrude(abs(distance), direction=tuple(normal if distance > 0 else -normal))
        return part.fuse(block) if distance > 0 else part.cut(block)

    def checked(result):
        if result is None or not result.is_valid() or result.volume <= 0:
            raise ValueError("The face cannot be moved that far: the model would turn inside out.")
        if len(result.solids()) != len(part.solids()):
            raise ValueError("The face cannot be moved that far: the model would come apart.")
        return result

    beside = [n for n in face.neighbors() if face.is_planar and n.is_planar and same_plane(n)]
    try:
        if beside:
            return checked(as_block())
        try:
            return checked(part.offset_faces([face], distance))
        except (ModelingError, KernelError, ValueError):
            if not face.is_planar:
                raise
            # the faces around it cannot follow (a facet of a round shape made of flat faces): pull the face
            # out, or push it in, as a block of its own outline instead
            return checked(as_block())
    except (ModelingError, KernelError) as error:
        raise ValueError(f"The face cannot be moved that far: {error}") from error


def from_part(part):
    """A solid made by a shaping step: meshed for drawing, and remembered against that mesh."""
    try:
        mesh = part.mesh(angle=_ANGLE)
    except (ModelingError, KernelError) as error:
        raise ValueError(f"The shape could not be meshed: {error}") from error
    return _remember(Solid(part, mesh, face_ids(part, mesh)))


def _remember(solid):
    _known[id(solid.mesh)] = solid
    while len(_known) > REMEMBERED:
        _known.popitem(last=False)
    return solid


def _why(error):
    text = str(error)
    if "closed" in text.lower() or "open" in text.lower():
        return "Only a closed model can be shaped: this one has gaps in its surface. Repair it first."
    if "faces" in text.lower():
        return (f"This model has too many flat faces to shape (more than {MAX_FACES}). Shaping works on models "
                "made of flat faces, such as parts from a CAD program, not on scans or very round shapes.")
    return f"This model cannot be shaped: {text}"


def face_ids(part, mesh):
    """For each triangle of the mesh, the index of the face of the part it lies on.

    Flat faces are matched by their plane: a triangle whose corners lie in exactly one face's plane belongs to
    it. Where several faces share a plane (a split face) or a triangle is on a curved face, the face nearest
    the triangle's middle decides."""
    faces = list(part.faces())
    triangles = np.asarray(mesh.vertices, dtype=float)[np.asarray(mesh.triangles)]
    middles = triangles.mean(axis=1)
    size = float(np.ptp(triangles.reshape(-1, 3), axis=0).max()) or 1.0
    tolerance = 1e-6 * size
    planar = [i for i, f in enumerate(faces) if f.is_planar]
    on_plane = np.zeros((len(triangles), len(faces)), dtype=bool)
    for i in planar:
        plane = faces[i].plane
        normal = np.array(tuple(plane.z_dir), dtype=float)
        origin = np.array(tuple(plane.origin), dtype=float)
        distances = np.abs((triangles - origin) @ normal)  # (t, 3): each corner's distance from the plane
        on_plane[:, i] = (distances < tolerance).all(axis=1)
    result = np.full(len(triangles), -1, dtype=int)
    single = on_plane.sum(axis=1) == 1
    result[single] = on_plane[single].argmax(axis=1)
    curved = [i for i, f in enumerate(faces) if not f.is_planar]
    unsure = np.flatnonzero(~single)
    if len(unsure) == 0:
        return result
    # Measuring to a face is slow, and a box with rounded edges needs it for thousands of triangles against dozens of
    # faces. No point of a face is nearer than the box around it, so the faces are tried nearest box first, and
    # those whose box is farther than the best face so far are never measured. The answer is the same.
    boxes = [f.bbox() for f in faces]
    low = np.array([tuple(b.min) for b in boxes], dtype=float) - tolerance
    high = np.array([tuple(b.max) for b in boxes], dtype=float) + tolerance
    for t in unsure:
        candidates = np.flatnonzero(on_plane[t]).tolist() or curved or list(range(len(faces)))
        point = tuple(middles[t])
        outside = np.maximum(0.0, np.maximum(low[candidates] - point, point - high[candidates]))
        at_least = np.sqrt((outside ** 2).sum(axis=1))
        best = (np.inf, -1)
        for k in np.argsort(at_least, kind="stable"):
            if at_least[k] > best[0]:
                break
            best = min(best, (faces[candidates[k]].distance_to(point), candidates[k]))
        result[t] = best[1]
    return result


def adopt(part, mesh):
    """Remember `part` as the exact solid of an existing mesh (one read back from a project file): the mesh stays
    as it is, and each of its triangles is matched to a face of the part."""
    return _remember(Solid(part, mesh, face_ids(part, mesh)))
