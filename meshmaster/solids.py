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
    for t in np.flatnonzero(~single):
        candidates = np.flatnonzero(on_plane[t]).tolist() or curved or list(range(len(faces)))
        point = tuple(middles[t])
        result[t] = min(candidates, key=lambda i: faces[i].distance_to(point))
    return result


def adopt(part, mesh):
    """Remember `part` as the exact solid of an existing mesh (one read back from a project file): the mesh stays
    as it is, and each of its triangles is matched to a face of the part."""
    return _remember(Solid(part, mesh, face_ids(part, mesh)))
