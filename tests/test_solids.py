"""Exact solids behind models while they are shaped: made from a model's mesh, remembered against the mesh
they produced, and each triangle of that mesh knows the face it belongs to."""
import numpy as np
import pytest

from meshmaster import faces, solids
from meshmaster.project import Project


def box_mesh():
    project = Project.new()
    return project.add_shape("box").mesh  # 1 x 1 x 1, z from 0 to 1


def test_a_closed_mesh_gives_a_solid_with_one_face_per_flat_face():
    mesh = box_mesh()
    solid = solids.solid_of(mesh)
    assert len(solid.part.faces()) == 6
    assert solid.mesh is mesh  # its own mesh is the model's: nothing redrawn
    assert len(solid.face_of_triangle) == len(mesh.triangles)
    # the two triangles of each side belong to the same face, and the six sides to six faces
    assert len(set(solid.face_of_triangle.tolist())) == 6
    assert all(np.count_nonzero(solid.face_of_triangle == f) == 2 for f in range(6))


def test_the_solid_for_a_mesh_is_remembered():
    mesh = box_mesh()
    assert solids.solid_of(mesh) is solids.solid_of(mesh)


def test_a_shaped_solid_gives_a_closed_mesh_that_remembers_it():
    solid = solids.solid_of(box_mesh())
    edge = min(solid.part.edges(), key=lambda e: e.distance_to((0.5, 0, 1)))
    rounded = solids.from_part(solid.part.fillet([edge], 0.2))
    assert faces.is_closed(rounded.mesh)
    assert rounded.mesh.volume == pytest.approx(rounded.part.volume, rel=1e-3)
    assert solids.solid_of(rounded.mesh) is rounded  # the exact solid, not one rebuilt from triangles
    assert len(set(rounded.face_of_triangle.tolist())) == len(rounded.part.faces())


def test_finding_the_faces_of_a_rounded_box_measures_only_the_faces_nearby(monkeypatch):
    part = solids.solid_of(box_mesh()).part
    part = part.fillet(list(part.edges()), 0.1)
    mesh = part.mesh(angle=30.0)
    faces_of_part = list(part.faces())
    kind = type(faces_of_part[0])
    measure, measured = kind.distance_to, []
    monkeypatch.setattr(kind, "distance_to", lambda self, point: measured.append(1) or measure(self, point))
    found = solids.face_ids(part, mesh)
    monkeypatch.undo()
    middles = np.asarray(mesh.vertices)[np.asarray(mesh.triangles)].mean(axis=1)
    flat = {i for i, f in enumerate(faces_of_part) if f.is_planar}
    curved = [i for i in range(len(faces_of_part)) if i not in flat]
    unsure = [t for t in range(len(middles)) if found[t] not in flat]
    assert len(unsure) > 100 and len(curved) == 20
    for t in unsure:  # the same as measuring to every curved face
        assert found[t] == min(curved, key=lambda i: faces_of_part[i].distance_to(tuple(middles[t])))
    assert len(measured) < 4 * len(unsure)  # and not 20 for each


def test_triangles_of_a_split_face_know_which_half_they_are_in():
    import smlibpy

    solid = solids.solid_of(box_mesh())
    split = solids.from_part(solid.part.imprint(smlibpy.Line((-0.5, -0.5, 1), (0.5, 0.5, 1))))
    top = [i for i, t in enumerate(split.mesh.triangles) if np.allclose(split.mesh.vertices[t][:, 2], 1)]
    halves = {int(split.face_of_triangle[i]) for i in top}
    assert len(halves) == 2


def test_the_face_under_a_triangle_and_its_triangles():
    solid = solids.solid_of(box_mesh())
    face = solid.face_at_triangle(0)
    triangles = solid.triangles_of(face)
    assert 0 in triangles and len(triangles) == 2


def test_an_open_mesh_cannot_be_shaped_and_says_why():
    from smlibpy import Mesh

    mesh = box_mesh()
    opened = Mesh(mesh.vertices, mesh.triangles[:-1])
    with pytest.raises(ValueError, match="closed"):
        solids.solid_of(opened)


# ---- a model with a hollow inside, or of several separate parts

def hollow_box():
    """A 2 x 2 x 2 box (z from 0 to 2) with a 1 x 1 x 1 hollow in the middle: two shells, the inner one facing in."""
    from smlibpy import Mesh

    project = Project.new()
    outer = project.add_shape("box", size=(2, 2, 2)).mesh
    inner = project.add_shape("box").mesh
    v_in = np.asarray(inner.vertices) + [0, 0, 0.5]
    t_in = np.asarray(inner.triangles)[:, ::-1] + len(outer.vertices)
    return Mesh(np.vstack([outer.vertices, v_in]), np.vstack([outer.triangles, t_in]))


def test_a_hollow_model_gives_a_solid_with_its_hollow():
    mesh = hollow_box()
    solid = solids.solid_of(mesh)
    assert solid.part.volume == pytest.approx(7.0)
    assert len(solid.faces()) == 12 and len(solid.edges()) == 24  # the edges of the hollow can be picked
    inside = [f for f in solid.faces() if max(abs(v) for v in tuple(f.interior_point())[:2]) < 0.5 + 1e-9]
    assert len(inside) == 6
    for face in inside:  # each face of the hollow is found under its own triangles
        assert solid.triangles_of(face)


def test_an_edge_of_a_closed_hollow_is_picked_but_rounding_it_is_refused_with_the_reason():
    project = Project.new()
    model = project.add_shape("box")
    model.mesh = hollow_box()
    project.select([])
    solid = solids.solid_of(model.mesh)
    inner = min(range(len(solid.edges())), key=lambda i: solid.edges()[i].distance_to((0, 0.5, 1.5)))
    project.select_edge(model, inner)
    assert len(project.edge_selection) == 1
    for operation in (project.chamfer, project.fillet):  # the solid modeler cannot round a sealed hollow
        with pytest.raises(ValueError, match="hollow"):
            operation(0.1)
    assert model.mesh.volume == pytest.approx(7.0)


def test_separate_parts_give_one_solid_of_several_pieces():
    from smlibpy import Mesh

    project = Project.new()
    a = project.add_shape("box").mesh
    mesh = Mesh(np.vstack([a.vertices, np.asarray(a.vertices) + [3, 0, 0]]),
                np.vstack([a.triangles, np.asarray(a.triangles) + len(a.vertices)]))
    solid = solids.solid_of(mesh)
    assert solid.part.volume == pytest.approx(2.0) and len(solid.part.solids()) == 2
