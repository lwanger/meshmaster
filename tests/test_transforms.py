import numpy as np
import pytest

from meshmaster.project import Project
from tests.test_load_export import extent


def points(model):
    return model.triangles.reshape(-1, 3)


def bbox_center(model):
    pts = points(model)
    return (pts.max(axis=0) + pts.min(axis=0)) / 2


def test_translate_moves_only_the_selected_models():
    project = Project.new()
    moved = project.add_shape("box", size=(1, 1, 1))
    still = project.add_shape("box", size=(1, 1, 1))
    project.select([moved])
    before = bbox_center(still).copy()

    project.translate(x=1.0)

    assert np.allclose(bbox_center(still), before)
    assert np.isclose(bbox_center(moved)[0], before[0] + 1.0)


def test_rotate_90_about_z_swaps_x_and_y_extents():
    project = Project.new()
    model = project.add_shape("box", size=(2, 4, 2))
    project.select([model])

    project.rotate(axis="z", degrees=90)

    assert np.allclose(extent(model.triangles), [4, 2, 2], atol=1e-6)


def test_rotation_keeps_the_selection_center_fixed():
    project = Project.new()
    model = project.add_shape("box", size=(2, 4, 2))
    project.select([model])
    center = bbox_center(model).copy()

    project.rotate(axis="z", degrees=37)

    assert np.allclose(bbox_center(model), center, atol=1e-6)


def test_uniform_scale_is_the_default():
    project = Project.new()
    model = project.add_shape("box", size=(2, 3, 4))
    project.select([model])

    project.scale(1.25)

    assert np.allclose(extent(model.triangles), [2.5, 3.75, 5.0], atol=1e-6)


def test_non_uniform_scale_per_axis():
    project = Project.new()
    model = project.add_shape("box", size=(2, 3, 4))
    project.select([model])

    project.scale(x=2, y=1, z=1)

    assert np.allclose(extent(model.triangles), [4, 3, 4], atol=1e-6)


def test_undo_and_redo_a_transform():
    project = Project.new()
    model = project.add_shape("box", size=(2, 3, 4))
    project.select([model])
    original = extent(model.triangles).copy()

    project.scale(2)
    assert np.allclose(extent(model.triangles), original * 2, atol=1e-6)

    project.undo()
    assert np.allclose(extent(model.triangles), original, atol=1e-6)

    project.redo()
    assert np.allclose(extent(model.triangles), original * 2, atol=1e-6)


def test_transform_with_nothing_selected_is_an_error():
    project = Project.new()
    project.add_shape("box")
    project.selection = []

    with pytest.raises(ValueError):
        project.translate(x=1)


def test_undo_history_is_cleared_when_a_project_is_reopened(tmp_path):
    project = Project.new()
    model = project.add_shape("box")
    project.select([model])
    project.translate(x=1)
    path = tmp_path / "p.meshproj"
    project.save(path)

    reopened = Project.open(path)

    assert reopened.can_undo() is False
