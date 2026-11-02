import numpy as np
import pytest

from meshmaster.project import Project
from tests.test_load_export import extent


def selection_extent(project):
    pts = np.vstack([m.triangles.reshape(-1, 3) for m in project.selection])
    return pts.max(axis=0) - pts.min(axis=0)


def test_array_makes_separate_copies_spaced_by_the_gap():
    project = Project.new()
    box = project.add_shape("box", size=(1, 1, 1))
    project.select([box])

    project.array(count=(3, 1, 1), gap=(0.5, 0, 0))

    assert len(project.models) == 3
    assert np.allclose(selection_extent(project), [4.0, 1.0, 1.0], atol=1e-6)


def test_zero_gap_makes_copies_touch():
    project = Project.new()
    box = project.add_shape("box", size=(1, 1, 1))
    project.select([box])

    project.array(count=(2, 2, 1), gap=(0, 0, 0))

    assert len(project.models) == 4
    assert np.allclose(selection_extent(project), [2.0, 2.0, 1.0], atol=1e-6)


def test_the_whole_array_becomes_the_selection():
    project = Project.new()
    box = project.add_shape("box", size=(1, 1, 1))
    project.select([box])

    project.array(count=(2, 2, 1), gap=(0.2, 0.2, 0))

    assert len(project.selection) == 4


def test_a_group_of_selected_models_is_copied_together():
    project = Project.new()
    a = project.add_shape("box", size=(1, 1, 1))
    b = project.add_shape("box", size=(1, 1, 1))
    project.select([b])
    project.translate(x=2.0)
    project.select([a, b])

    project.array(count=(2, 1, 1), gap=(0, 0, 0))

    assert len(project.models) == 4
    assert np.allclose(selection_extent(project), [6.0, 1.0, 1.0], atol=1e-6)


def test_undo_removes_the_array_copies():
    project = Project.new()
    box = project.add_shape("box", size=(1, 1, 1))
    project.select([box])
    project.array(count=(3, 1, 1), gap=(0.5, 0, 0))

    project.undo()

    assert project.models == [box]


def test_array_with_nothing_selected_is_an_error():
    project = Project.new()
    project.add_shape("box")
    project.selection = []

    with pytest.raises(ValueError):
        project.array(count=(2, 1, 1), gap=(0, 0, 0))
