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


def test_teapot_is_scaled_so_its_largest_dimension_is_the_size():
    project = Project.new()

    model = project.add_shape("teapot", size=10)

    assert np.isclose(extent(model.triangles).max(), 10.0, atol=1e-6)


def test_teapot_sits_on_the_build_plate_and_is_centred():
    project = Project.new()

    model = project.add_shape("teapot", size=10)

    pts = model.triangles.reshape(-1, 3)
    assert np.isclose(pts[:, 2].min(), 0.0, atol=1e-6)
    assert np.isclose((pts[:, 0].max() + pts[:, 0].min()) / 2, 0.0, atol=1e-6)
    assert np.isclose((pts[:, 1].max() + pts[:, 1].min()) / 2, 0.0, atol=1e-6)


def test_teapot_keeps_every_triangle_of_the_file_and_is_closed():
    project = Project.new()

    model = project.add_shape("teapot")

    # The file has 17382 triangles. The open base is closed with 32 more, so booleans see a closed surface.
    assert len(model.triangles) == 17382 + 32
    assert project.is_watertight(model)


def test_every_built_in_shape_is_closed():
    project = Project.new()

    for kind in ("box", "sphere", "cylinder", "cone", "pyramid", "teapot"):
        assert project.is_watertight(project.add_shape(kind)), kind
