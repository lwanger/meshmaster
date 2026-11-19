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
    project.set_appearance(b, visible=False)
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


# ---- a script run keeps its variables, like a REPL

def test_variables_from_a_run_can_be_used_by_later_lines():
    project = Project.new()
    project.run_source("box = project.add_shape('box', name='a')")
    assert project.run_line("box.name") == "'a'"
    project.run_line("foo = project.find('all')[0]")
    assert project.run_line("foo.name") == "'a'"
    assert project.run_line("foo = 3") is None and project.run_line("foo") == "3"


def test_a_new_run_of_the_editor_starts_from_nothing_so_a_script_stands_on_its_own():
    project = Project.new()
    project.run_source("x = 1")
    project.run_source("y = 2")
    assert project.run_line("'x' in dir()") == "False" or project.run_line("y") == "2"
    with pytest.raises(NameError):
        project.run_line("x")


def test_print_output_is_kept_for_the_window_to_show():
    project = Project.new()
    assert project.run_line("print('hi')") is None
    assert project.last_output == "hi\n"
    project.run_source("print('a')\nprint('b')")
    assert project.last_output == "a\nb\n"
    project.run_line("1 + 1")
    assert project.last_output == ""


def test_a_name_taken_by_a_group_or_plane_gets_a_number_so_a_script_can_run_again():
    project = Project.new()
    box = project.add_shape("box", name="a")
    first = project.group([box], name="halves")
    p1 = project.add_plane("x", 0, name="middle")
    p2 = project.add_plane("x", 1, name="middle")
    p3 = project.add_plane_at((0, 0, 0), (0, 0, 1), name="middle")
    other = project.add_shape("box", name="b")
    second = project.group([other], name="halves")
    assert (first.name, second.name) == ("halves", "halves 2")
    assert [p1.name, p2.name, p3.name] == ["middle", "middle 2", "middle 3"]


def test_the_project_prints_readably():
    project = Project.new()
    project.add_shape("box")
    project.add_plane("x", 0)
    assert repr(project) == "<Project: 1 model, 1 plane, 0 groups, 0 scripts>"
    assert str(project) == repr(project)
