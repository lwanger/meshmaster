"""The example scripts in examples/scripts import and run, and make what their comments say."""
from pathlib import Path

import pytest

from meshmaster.project import Project

FOLDER = Path(__file__).resolve().parent.parent / "examples" / "scripts"
EXPECTED_MODELS = {"box_with_hole": 1, "spiral_stair": 16, "pegged_split": 2}


def test_there_is_an_example_for_each_name_expected():
    assert {p.stem for p in FOLDER.glob("*.py")} == set(EXPECTED_MODELS)


@pytest.mark.parametrize("name", sorted(EXPECTED_MODELS))
def test_an_example_imports_and_runs_as_one_undo_step(name):
    project = Project.new()
    assert project.import_script(FOLDER / f"{name}.py") == name
    project.run_script(name)
    assert len(project.models) == EXPECTED_MODELS[name]
    assert all(project.is_watertight(m) for m in project.models)
    project.undo()
    assert project.models == []
