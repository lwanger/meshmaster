import pytest
from meshmaster import __version__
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
    assert shortcuts["Import STL..."] == "Ctrl+Shift+I"
    assert shortcuts["Export..."] == "Ctrl+E"
    assert not hasattr(window, "export_each_action")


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

    assert sorted(p.name for p in tmp_path.iterdir()) == ["Box 1.stl", "Box 2.stl"]


def test_a_change_marks_the_project_unsaved_and_saving_clears_it(window, tmp_path):
    assert window.project.dirty is True  # two boxes were added after the window was made
    window.save_project_to(str(tmp_path / "work.meshmaster"))
    assert window.project.dirty is False

    window.project.set_appearance(window.project.models[0], visible=False)

    assert window.project.dirty is True


def test_new_asks_before_throwing_away_unsaved_changes(window, monkeypatch):
    asked = []
    monkeypatch.setattr(MainWindow, "_choose_unsaved", lambda self: asked.append(True) or "cancel")

    window.new_project()

    assert asked == [True]
    assert len(window.project.models) == 2


def test_new_goes_ahead_when_the_user_discards(window, monkeypatch):
    monkeypatch.setattr(MainWindow, "_choose_unsaved", lambda self: "discard")

    window.new_project()

    assert window.project.models == []


def test_saving_at_the_prompt_writes_the_file_then_clears(window, tmp_path, monkeypatch):
    path = tmp_path / "work.meshmaster"
    window.save_project_to(str(path))
    window.project.add_shape("sphere")
    monkeypatch.setattr(MainWindow, "_choose_unsaved", lambda self: "save")

    window.new_project()

    assert window.project.models == []
    window.open_project_from(str(path))
    assert len(window.project.models) == 3


def test_a_clean_project_does_not_ask(window, tmp_path, monkeypatch):
    window.save_project_to(str(tmp_path / "work.meshmaster"))

    def must_not_ask(self):
        raise AssertionError("asked about a saved project")

    monkeypatch.setattr(MainWindow, "_choose_unsaved", must_not_ask)
    window.new_project()

    assert window.project.models == []


def test_closing_the_window_asks_and_can_be_canceled(window, monkeypatch):
    from PySide6.QtGui import QCloseEvent

    monkeypatch.setattr(MainWindow, "_choose_unsaved", lambda self: "cancel")
    event = QCloseEvent()

    window.closeEvent(event)

    assert event.isAccepted() is False


def test_quit_is_in_the_file_menu(window):
    assert window.quit_action.text() == "Quit"
    assert dict(window.keyboard_shortcuts())["Quit"] == "Ctrl+Q"


def test_the_help_menu_has_about_with_name_version_and_license(window):
    text = window.about_text()

    assert window.about_action.text() == "About MeshMaster"
    assert "MeshMaster" in text and __version__ in text and "MIT License" in text


def test_importing_the_same_stl_twice_gives_each_model_its_own_name(window, tmp_path):
    window.project.select([window.project.models[0]])
    window.export_selection_to(str(tmp_path / "box.stl"))

    window.import_stl_from(str(tmp_path / "box.stl"), "millimeter")
    window.import_stl_from(str(tmp_path / "box.stl"), "millimeter")

    assert [m.name for m in window.project.models][-2:] == ["box", "box 2"]


def test_export_each_keeps_a_selected_group_in_one_file(window, tmp_path):
    window.project.group(window.project.models, name="Pair")
    window.project.select(window.project.models)

    window.export_each_to(str(tmp_path), keep_groups=True)

    assert sorted(p.name for p in tmp_path.iterdir()) == ["Pair.stl"]


def test_export_each_can_split_a_group_into_one_file_per_model(window, tmp_path):
    window.project.group(window.project.models, name="Pair")
    window.project.select(window.project.models)

    window.export_each_to(str(tmp_path), keep_groups=False)

    assert sorted(p.name for p in tmp_path.iterdir()) == ["Box 1.stl", "Box 2.stl"]


def test_save_picture_writes_the_view_the_window_shows(make_window, monkeypatch, tmp_path):
    from pathlib import Path

    from PySide6.QtWidgets import QFileDialog
    window = make_window(Project.new())
    target = tmp_path / "look"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(target), "")))
    monkeypatch.setattr(window.viewport, "screenshot", lambda path: Path(path).write_bytes(b"png"))
    window.save_picture_action.trigger()
    assert (tmp_path / "look.png").read_bytes() == b"png"
    assert window.save_picture_action in window.menuBar().actions()[0].menu().actions()
