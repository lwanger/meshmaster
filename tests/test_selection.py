import numpy as np

from meshmaster.project import Project
from tests.test_load_export import write_binary_cube, extent


def two_model_project(tmp_path):
    project = Project.new()
    a = tmp_path / "a.stl"
    b = tmp_path / "b.stl"
    write_binary_cube(a, 1.0)
    write_binary_cube(b, 3.0)
    first = project.load_stl(a, unit="centimeter")
    second = project.load_stl(b, unit="centimeter")
    return project, first, second


def test_select_one_model_replaces_the_selection(tmp_path):
    project, first, second = two_model_project(tmp_path)

    project.select([first])
    project.select([second])

    assert project.selection == [second]


def test_select_all_selects_every_model(tmp_path):
    project, first, second = two_model_project(tmp_path)

    project.select_all()

    assert project.selection == [first, second]


def test_invert_selection_selects_the_other_models(tmp_path):
    project, first, second = two_model_project(tmp_path)
    project.select([first])

    project.invert_selection()

    assert project.selection == [second]


def test_operations_are_disabled_when_nothing_is_selected(tmp_path):
    project, first, second = two_model_project(tmp_path)
    assert project.can_operate() is False

    project.select([first])

    assert project.can_operate() is True


def test_hiding_a_model_keeps_its_geometry(tmp_path):
    project, first, second = two_model_project(tmp_path)
    before = first.triangles.copy()

    project.hide(first)

    assert first.hidden is True
    assert np.array_equal(first.triangles, before)
    project.show(first)
    assert first.hidden is False


def test_selection_and_hidden_state_are_saved_in_the_project(tmp_path):
    project, first, second = two_model_project(tmp_path)
    project.hide(first)
    project.select([second])
    path = tmp_path / "p.meshproj"
    project.save(path)

    reopened = Project.open(path)

    assert reopened.models[0].hidden is True
    assert reopened.models[1].hidden is False
    assert reopened.selection == [reopened.models[1]]
