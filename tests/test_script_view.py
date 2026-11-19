"""Scripts can set the view; the window applies it once the script has run."""
import numpy as np
import pytest

from meshmaster.project import Project


def test_a_model_knows_whether_it_is_visible_and_the_project_whether_it_is_selected():
    project = Project.new()
    a = project.add_shape("box", name="a")
    b = project.add_shape("box", name="b")
    project.select([a])
    assert a.visible and project.is_selected(a) and not project.is_selected("b")
    project.hide(b)
    assert not b.visible


def test_set_view_takes_the_standard_views_fit_and_saved_view_names():
    project = Project.new()
    for name in ("top", "front", "fit", "fit selection"):
        project.set_view(name)
    with pytest.raises(ValueError, match="top"):
        project.set_view("sideways")


def test_a_view_asked_for_in_a_script_is_given_to_listeners_only_if_the_script_succeeds():
    project = Project.new()
    seen = []
    project.subscribe(lambda what: seen.append(what))
    project.run_source('project.set_view("top")')
    assert any("view" in what for what in seen)
    assert project.take_view_requests() == ["top"]
    assert project.take_view_requests() == []
    seen.clear()
    with pytest.raises(ZeroDivisionError):
        project.run_source('project.set_view("front")\n1 / 0')
    assert project.take_view_requests() == [] and not any("view" in what for what in seen)


def test_set_view_does_not_change_the_project_or_the_undo_steps():
    project = Project.new()
    project.add_shape("box")
    project.dirty = False
    steps = len(project._undo)
    project.set_view("top")
    assert not project.dirty and len(project._undo) == steps


def test_the_window_shows_the_view_after_a_script(make_window):
    project = Project.new()
    window = make_window(project)
    window.show()
    project.run_source('project.add_shape("box")\nproject.set_view("top")')
    window.refresh()
    assert np.allclose(window.viewport.view_direction(), (0, 0, 1), atol=1e-6)
    project.run_source('project.set_view("front")')
    window.refresh()
    assert np.allclose(window.viewport.view_direction(), (0, -1, 0), atol=1e-6)


def test_a_saved_view_can_be_asked_for_by_name(make_window):
    project = Project.new()
    window = make_window(project)
    window.show()
    window.viewport.standard_view("right")
    window.save_view("mine")
    window.viewport.standard_view("top")
    project.run_source('project.set_view("mine")')
    window.refresh()
    assert np.allclose(window.viewport.view_direction(), (1, 0, 0), atol=1e-6)


# ---- run one line

def test_run_line_gives_back_the_value_of_an_expression():
    project = Project.new()
    project.add_shape("box", name="a")
    assert project.run_line("project.find()") == "[<Model 'a'>]"
    assert project.run_line("1 + 1") == "2"
    assert project.run_line("project.add_shape('box', name='b')") == "<Model 'b'>"
    assert [m.name for m in project.models] == ["a", "b"]


def test_run_line_runs_a_statement_and_gives_back_nothing():
    project = Project.new()
    assert project.run_line("x = project.add_shape('box')") is None
    assert len(project.models) == 1


def test_a_line_is_one_undo_step_and_a_failure_changes_nothing():
    project = Project.new()
    project.run_line("project.add_shape('box')")
    project.undo()
    assert project.models == []
    with pytest.raises(NameError):
        project.run_line("project.add_shape('box'); nope")
    assert project.models == []
