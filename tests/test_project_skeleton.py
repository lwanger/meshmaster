import json

from meshmaster.preferences import Preferences
from meshmaster.project import Project


def test_new_project_is_empty():
    project = Project.new()

    assert project.models == []


def test_a_saved_project_holds_only_the_current_models_and_settings(tmp_path):
    project = Project.new()
    project.add_shape("box")
    path = tmp_path / "skeleton.meshmaster"

    project.save(path)

    data = json.loads(path.read_text())
    assert set(data) == {"format", "unit", "current", "selection", "scripts", "groups", "transform_groups", "planes"}


def test_saving_twice_writes_the_same_content(tmp_path):
    project = Project.new()
    project.add_shape("box")
    path = tmp_path / "skeleton.meshmaster"

    project.save(path)
    first = path.read_text()
    project.save(path)

    assert path.read_text() == first


def test_preferences_have_defaults_and_stay_out_of_the_project_file(tmp_path):
    prefs = Preferences.defaults()
    assert prefs.size_warning_mb == 25
    assert prefs.default_unit == "centimeter"
    assert prefs.default_export_format == "binary"

    project = Project.new()
    project.add_shape("box")
    path = tmp_path / "skeleton.meshmaster"
    project.save(path)

    assert "size_warning_mb" not in path.read_text()
