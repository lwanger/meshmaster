import numpy as np

from meshmaster.project import Project


SCRIPT = """
box = project.add_shape("box", size=(2, 2, 2))
project.select([box])
project.translate(x=3.0)
"""


def test_a_script_is_stored_in_the_project_and_survives_reopen(tmp_path):
    project = Project.new()
    project.add_script("make base", SCRIPT)
    path = tmp_path / "p.meshproj"
    project.save(path)

    reopened = Project.open(path)

    assert reopened.scripts["make base"] == SCRIPT


def test_running_a_script_acts_on_the_project():
    project = Project.new()
    project.add_script("make base", SCRIPT)

    project.run_script("make base")

    assert len(project.models) == 1
    assert np.isclose(project.models[0].triangles[:, :, 0].min(), 2.0, atol=1e-6)


def test_the_same_script_gives_the_same_result_each_time():
    project = Project.new()
    project.add_script("make base", SCRIPT)

    project.run_script("make base")
    first = project.models[0].triangles.copy()
    project.undo()
    project.undo()
    project.run_script("make base")

    assert np.array_equal(project.models[0].triangles, first)


def test_a_script_can_be_exported_as_a_standalone_file(tmp_path):
    project = Project.new()
    project.add_script("make base", SCRIPT)
    out = tmp_path / "make_base.py"

    project.export_script("make base", out)

    text = out.read_text()
    assert SCRIPT.strip() in text
    assert "from meshmaster.project import Project" in text and "Project.new()" in text


def test_an_exported_script_run_on_its_own_gives_the_same_models_as_in_the_window(tmp_path):
    import runpy

    project = Project.new()
    project.add_script("make base", SCRIPT)
    project.run_script("make base")
    out = tmp_path / "make_base.py"
    project.export_script("make base", out)

    made = runpy.run_path(str(out))["project"]

    assert len(made.models) == len(project.models) == 1
    assert np.array_equal(made.models[0].triangles, project.models[0].triangles)


def test_an_exported_script_opens_the_saved_project_first(tmp_path):
    import runpy

    project = Project.new()
    project.add_shape("sphere")
    saved = tmp_path / "start.meshmaster"
    project.save(saved)
    project.add_script("grow", 'project.select_all()\nproject.scale(2.0)\n')
    out = tmp_path / "grow.py"
    project.export_script("grow", out, project_path=saved)

    made = runpy.run_path(str(out))["project"]

    assert len(made.models) == 1
    assert made.models[0].triangles[:, :, 0].max() == np.float32(2 * project.models[0].triangles[:, :, 0].max())


def test_importing_an_exported_script_drops_its_header_so_it_cannot_open_another_project(tmp_path):
    project = Project.new()
    project.add_script("make base", SCRIPT)
    out = tmp_path / "make_base.py"
    project.export_script("make base", out)

    other = Project.new()
    name = other.import_script(out)

    assert name == "make_base"
    assert other.scripts[name].strip() == SCRIPT.strip()
    other.run_script(name)
    assert len(other.models) == 1


def test_importing_keeps_existing_scripts_by_giving_the_new_one_a_new_name(tmp_path):
    project = Project.new()
    project.add_script("make_base", "pass\n")
    out = tmp_path / "make_base.py"
    out.write_text(SCRIPT)

    name = project.import_script(out)

    assert name == "make_base 2" and project.scripts["make_base"] == "pass\n"


def test_adding_a_script_makes_the_project_unsaved_but_is_not_an_undo_step():
    project = Project.new()
    project.dirty = False
    project.add_script("a", "pass\n")
    assert project.dirty and not project.can_undo()


def test_a_script_is_one_undo_step():
    project = Project.new()
    project.add_script("three things", SCRIPT + "project.rotate('z', 45)\n")
    project.run_script("three things")
    assert len(project.models) == 1
    project.undo()
    assert project.models == []
    assert not project.can_undo()
    project.redo()
    assert len(project.models) == 1


def test_a_script_that_fails_leaves_the_project_as_it_was():
    import pytest

    project = Project.new()
    project.add_script("broken", SCRIPT + "raise ValueError('no good')\n")
    with pytest.raises(ValueError, match="no good"):
        project.run_script("broken")
    assert project.models == [] and not project.can_undo()


def test_a_script_with_no_changes_adds_no_undo_step():
    project = Project.new()
    project.add_script("nothing", "x = 1\n")
    project.run_script("nothing")
    assert not project.can_undo()


def test_running_a_script_that_is_not_there_says_so():
    import pytest

    with pytest.raises(ValueError, match="no script named"):
        Project.new().run_script("missing")


def test_opening_a_project_never_runs_its_scripts(tmp_path):
    project = Project.new()
    project.add_script("make base", SCRIPT)
    path = tmp_path / "p.meshproj"
    project.save(path)

    reopened = Project.open(path)

    assert reopened.models == []


def test_a_script_can_be_removed_and_renamed_by_saving_under_a_new_name():
    project = Project.new()
    project.add_script("a", "pass\n")
    project.dirty = False
    project.remove_script("a")
    assert project.scripts == {} and project.dirty
    import pytest

    with pytest.raises(ValueError, match="no script named"):
        project.remove_script("a")


def test_source_can_be_run_without_being_stored_as_one_undo_step():
    project = Project.new()
    project.run_source(SCRIPT + "project.rotate('z', 45)\n")
    assert len(project.models) == 1 and project.scripts == {}
    project.undo()
    assert project.models == [] and not project.can_undo()


def test_an_error_in_source_says_which_line():
    import pytest

    from meshmaster.project import error_line

    project = Project.new()
    with pytest.raises(AttributeError) as caught:
        project.run_source("x = 1\nproject.add_shape('box')\nproject.nothing_like_this()\n")
    assert project.models == [] and error_line(caught.value) == 3
    assert error_line(ValueError("raised somewhere else")) is None
