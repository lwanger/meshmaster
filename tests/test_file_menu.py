import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp):
    project = Project.new()
    project.add_shape("box")
    second = project.add_shape("box")
    project.select([second])
    project.translate(x=10)
    project.select([])
    win = MainWindow(project)
    yield win
    win.close()


def test_the_file_menu_has_the_project_and_import_export_commands(window):
    shortcuts = dict(window.keyboard_shortcuts())

    assert shortcuts["New"] == "Ctrl+N"
    assert shortcuts["Open..."] == "Ctrl+O"
    assert shortcuts["Save"] == "Ctrl+S"
    assert shortcuts["Save as..."] == "Ctrl+Shift+S"
    assert window.import_action.text() == "Import STL..."
    assert window.export_action.text() == "Export selection as STL..."


def test_save_then_open_restores_the_models_and_their_names(window, tmp_path):
    path = tmp_path / "work.meshmaster"
    window.save_project_to(str(path))

    window.new_project()
    assert window.project.models == []

    window.open_project_from(str(path))

    assert [m.name for m in window.project.models] == ["Box 1", "Box 2"]
    assert window.windowTitle() == "MeshMaster - work.meshmaster"


def test_save_writes_to_the_current_file_without_asking_again(window, tmp_path):
    path = tmp_path / "work.meshmaster"
    window.save_project_to(str(path))
    window.project.add_shape("sphere")

    window.save_project()

    window.open_project_from(str(path))
    assert len(window.project.models) == 3


def test_new_clears_the_project_and_the_file_name(window, tmp_path):
    window.save_project_to(str(tmp_path / "work.meshmaster"))

    window.new_project()

    assert window.project.models == []
    assert window.windowTitle() == "MeshMaster"


def test_import_stl_adds_the_model_and_can_be_undone(window, tmp_path):
    window.project.select([window.project.models[0]])
    window.export_selection_to(str(tmp_path / "box.stl"))
    before = len(window.project.models)

    window.import_stl_from(str(tmp_path / "box.stl"), "millimeter")

    assert len(window.project.models) == before + 1
    assert window.project.models[-1].name == "box"
    assert window.project.models[-1].load_unit == "millimeter"
    window._undo()
    assert len(window.project.models) == before


def test_export_each_selected_writes_one_file_per_model(window, tmp_path):
    window.project.select(window.project.models)

    window.export_each_to(str(tmp_path))

    assert sorted(p.name for p in tmp_path.iterdir()) == ["model-1.stl", "model-2.stl"]
