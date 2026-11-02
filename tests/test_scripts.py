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

    assert out.read_text() == SCRIPT


def test_opening_a_project_never_runs_its_scripts(tmp_path):
    project = Project.new()
    project.add_script("make base", SCRIPT)
    path = tmp_path / "p.meshproj"
    project.save(path)

    reopened = Project.open(path)

    assert reopened.models == []
