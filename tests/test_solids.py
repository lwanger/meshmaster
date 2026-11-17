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
