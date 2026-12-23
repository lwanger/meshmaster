import numpy as np
import pytest

from meshmaster.project import Project
from tests.test_load_export import extent


def test_box_defaults_to_one_by_one_by_one():
    project = Project.new()

    model = project.add_shape("box")

    assert np.allclose(extent(model.triangles), 1.0, atol=1e-6)


def test_box_takes_typed_sizes():
    project = Project.new()

    model = project.add_shape("box", size=(2, 3, 5))

    assert np.allclose(extent(model.triangles), [2, 3, 5], atol=1e-6)


def test_cylinder_takes_diameter_and_height():
    project = Project.new()

    model = project.add_shape("cylinder", diameter=2, height=4)

    assert np.allclose(extent(model.triangles), [2, 2, 4], atol=1e-3)


def test_four_sided_pyramid_takes_base_and_height():
    project = Project.new()

    model = project.add_shape("pyramid", sides=4, base=2, height=3)

    assert np.allclose(extent(model.triangles), [2, 2, 3], atol=1e-3)


def test_cone_takes_diameter_and_height():
    project = Project.new()

    model = project.add_shape("cone", diameter=2, height=4)

    assert np.allclose(extent(model.triangles), [2, 2, 4], atol=1e-3)


def test_sphere_takes_diameter():
    project = Project.new()

    model = project.add_shape("sphere", diameter=2)

    assert np.allclose(extent(model.triangles), 2, atol=1e-3)


def test_new_shape_becomes_the_selection():
    project = Project.new()

    model = project.add_shape("box")

    assert project.selection == [model]


def test_unknown_shape_is_an_error():
    project = Project.new()

    with pytest.raises(ValueError):
        project.add_shape("dodecahedron")


def test_every_built_in_shape_is_closed():
    project = Project.new()

    for kind in ("box", "sphere", "cylinder", "cone", "pyramid"):
        assert project.is_watertight(project.add_shape(kind)), kind


def test_more_segments_make_a_sphere_rounder_from_top_to_bottom_too():
    """Ticket 62: there were always 16 bands from top to bottom, however many segments were asked for."""
    project = Project.new()
    heights = lambda n: len(np.unique(project.add_shape("sphere", segments=n).mesh.vertices[:, 2].round(6)))
    assert heights(96) == 49 and heights(12) == 17 and heights(256) == 129
