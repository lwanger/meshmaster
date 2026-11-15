import json
import zipfile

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

    with zipfile.ZipFile(path) as archive:
        data = json.loads(archive.read("project.json"))
    assert set(data) == {"format", "app", "unit", "models", "selection", "scripts", "groups", "transform_groups",
                         "planes"}


def test_saving_twice_writes_the_same_content(tmp_path):
    project = Project.new()
    project.add_shape("box")
    path = tmp_path / "skeleton.meshmaster"

    project.save(path)
    first = path.read_bytes()
    project.save(path)

    assert path.read_bytes() == first


def test_preferences_have_defaults_and_stay_out_of_the_project_file(tmp_path):
    prefs = Preferences.defaults()
    assert prefs.size_warning_mb == 25
    assert prefs.default_unit == "centimeter"
    assert prefs.default_export_format == "binary"

    project = Project.new()
    project.add_shape("box")
    path = tmp_path / "skeleton.meshmaster"
    project.save(path)

    with zipfile.ZipFile(path) as archive:
        assert "size_warning_mb" not in archive.read("project.json").decode()
