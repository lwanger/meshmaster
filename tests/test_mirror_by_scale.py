import numpy as np

from meshmaster.project import Project
from smlibpy import Mesh


def test_scaling_by_a_negative_factor_keeps_the_surface_pointing_outward():
    project = Project.new()
    box = project.add_shape("box")
    project.select([box])

    project.scale(z=-1)

    assert box.mesh.volume > 0


def test_a_union_works_with_a_model_that_was_turned_inside_out():
    project = Project.new()
    a = project.add_shape("box")
    b = project.add_shape("box")
    b.mesh = Mesh(b.mesh.vertices + [10, 0, 0], b.mesh.triangles[:, [0, 2, 1]])
    project.select([a, b])

    result = project.boolean("union")

    assert result.mesh.volume > 0
    assert np.isclose(result.mesh.volume, 2.0)
