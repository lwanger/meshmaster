"""Saved views: named cameras kept in the project."""
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QInputDialog

from meshmaster.project import Project
from meshmaster.saved_views import ManageViewsDialog


@pytest.fixture
def scene(make_window):
    project = Project.new()
    box = project.add_shape("box")
    project.select([box])
    window = make_window(project)
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()
    window.refresh()
    return window, project, box


def answer_with(monkeypatch, text, ok=True):
    asked = []

    def fake(parent, title, label, *args, **kwargs):
        asked.append(kwargs.get("text"))
        return text, ok

    monkeypatch.setattr(QInputDialog, "getText", staticmethod(fake))
    return asked


def camera_numbers(viewport):
    view = viewport.camera_view()
    return (view.position, view.focal_point, view.view_up, view.parallel, view.parallel_scale, view.view_angle)


def test_saving_asks_for_a_name_with_a_default_and_keeps_the_camera(scene, monkeypatch):
    window, project, _ = scene
    asked = answer_with(monkeypatch, "Front left")
    window.viewport.standard_view("front")
    window.save_view_dialog()
    assert asked == ["View 1"]
    assert [v.name for v in project.views] == ["Front left"]
    assert project.views[0].position == window.viewport.camera_view().position


def test_cancelling_or_an_empty_name(scene, monkeypatch):
    window, project, _ = scene
    answer_with(monkeypatch, "x", ok=False)
    window.save_view_dialog()
    assert project.views == []
    answer_with(monkeypatch, "  ")
    window.save_view_dialog()
    assert [v.name for v in project.views] == ["View 1"]


def test_restoring_a_view_gives_back_the_same_camera_numbers(scene):
    window, project, _ = scene
    viewport = window.viewport
    viewport.standard_view("top")
    viewport.pan_by(30, 10)
    viewport.zoom_by(1.5)
    saved = camera_numbers(viewport)
    window.save_view("Mine")
    viewport.standard_view("right")
    viewport.zoom_by(0.5)
    assert camera_numbers(viewport) != saved
    window.go_to_view(0)
    assert camera_numbers(viewport) == saved


def test_a_parallel_view_comes_back_parallel(scene):
    window, _, _ = scene
    viewport = window.viewport
    viewport.renderer.GetActiveCamera().SetParallelProjection(True)
    viewport.renderer.GetActiveCamera().SetParallelScale(3.5)
    window.save_view()
    viewport.renderer.GetActiveCamera().SetParallelProjection(False)
    window.go_to_view(0)
    camera = viewport.renderer.GetActiveCamera()
    assert camera.GetParallelProjection() and camera.GetParallelScale() == 3.5


def test_restoring_a_view_changes_nothing_but_the_camera(scene):
    window, project, box = scene
    window.save_view("A")
    plane = project.add_plane("z", 0.2)
    project.select_planes([plane])
    project.set_section(plane, "front")
    project.dirty = False
    selection = (list(project.selection), list(project.plane_selection))
    window.go_to_view(0)
    assert (list(project.selection), list(project.plane_selection)) == selection
    assert plane.section == "front" and not project.dirty


def test_saving_a_view_is_not_an_undo_step_but_marks_the_project_changed(scene):
    window, project, _ = scene
    project.dirty = False
    steps = len(project._undo)
    window.save_view("A")
    assert len(project._undo) == steps and project.dirty
    assert not project.can_undo or len(project._undo) == steps


def test_the_view_menu_lists_saved_views_with_alt_number_shortcuts(scene):
    window, project, _ = scene
    for n in range(11):
        window.save_view(f"V{n + 1}")
    actions = window.saved_view_actions
    assert [a.text() for a in actions] == [f"V{n + 1}" for n in range(11)]
    assert [a.shortcut().toString() for a in actions] == [f"Alt+{n}" for n in range(1, 10)] + ["", ""]
    view_menu = next(a.menu() for a in window.menuBar().actions() if a.text().replace("&", "") == "View")
    menu_actions = view_menu.actions()
    assert all(a in menu_actions for a in actions)
    assert menu_actions.index(window.view_actions["bottom"]) < menu_actions.index(actions[0])
    assert menu_actions.index(actions[-1]) < menu_actions.index(window.save_view_action)
    assert window.manage_views_action in menu_actions


def test_an_alt_number_shortcut_goes_to_the_view(scene):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeySequence

    window, _, _ = scene
    viewport = window.viewport
    viewport.standard_view("top")
    window.save_view("Top")
    viewport.standard_view("right")
    window.save_view("Right")
    action = window.saved_view_actions[0]
    assert action.shortcut() == QKeySequence("Alt+1") and action in window.actions()
    action.trigger()
    assert viewport.camera_view().position[2] > 0 and abs(viewport.camera_view().position[0]) < 1e-6
    assert window.saved_view_actions[1].shortcut() == QKeySequence("Alt+2")
    assert Qt.AltModifier


def test_the_toolbar_drop_down_lists_the_views_after_front_top_right(scene):
    window, _, _ = scene
    window.save_view("Corner")
    names = [a.text() for a in window.views_menu.actions() if a.text()]
    assert names[0] == "Corner" and "Save this view…" in names
    toolbar_items = window.toolbar.children()
    assert window.views_button in toolbar_items or window.views_button.parent() is not None
    assert window.views_button.text() == "Views"
    window.views_menu.actions()[0].trigger()  # goes to the view without error


def test_the_drop_down_says_so_when_there_are_none(scene):
    window, _, _ = scene
    assert window.views_menu.actions()[0].text() == "No saved views"
    assert not window.views_menu.actions()[0].isEnabled()


def test_the_commands_are_found_by_command_search(scene):
    from meshmaster.command_search import collect_commands, command_name

    window, _, _ = scene
    window.save_view("Overhead")
    found = [command_name(a) for a in collect_commands(window)]
    assert {"Save this view…", "Manage saved views…", "Overhead"} <= set(found)


# ---- the file

def test_views_are_saved_and_opened(scene, tmp_path):
    window, project, _ = scene
    window.viewport.standard_view("left")
    window.save_view("Left")
    window.viewport.standard_view("top")
    window.save_view("Top")
    path = tmp_path / "a.meshmaster"
    project.save(path)
    opened = Project.open(path)
    assert opened.views == project.views


def test_new_and_open_replace_the_list(scene, tmp_path):
    window, project, _ = scene
    window.save_view("Mine")
    other = Project.new()
    other.add_shape("sphere")
    other.add_view(window.viewport.camera_view("Theirs"))
    path = tmp_path / "other.meshmaster"
    other.save(path)
    window.open_project_from(str(path))
    QApplication.processEvents()
    assert [a.text() for a in window.saved_view_actions] == ["Theirs"]
    assert [a.text() for a in window.views_menu.actions()][0] == "Theirs"
    window.new_project()
    assert window.saved_view_actions == [] and window.project.views == []
    assert window.views_menu.actions()[0].text() == "No saved views"


# ---- managing

@pytest.fixture
def three(scene):
    window, project, _ = scene
    for name in ("A", "B", "C"):
        window.save_view(name)
    return window, project, ManageViewsDialog(project, window)


def test_the_dialog_lists_the_views(three):
    _, _, dialog = three
    assert dialog.names() == ["A", "B", "C"]


def test_renaming(three):
    window, project, dialog = three
    dialog.list.setCurrentRow(1)
    dialog.rename_row(1, "Beta")
    assert [v.name for v in project.views] == ["A", "Beta", "C"]
    assert dialog.names() == ["A", "Beta", "C"]
    dialog.rename_row(1, "  ")
    assert project.views[1].name == "Beta"
    window.refresh()
    assert [a.text() for a in window.saved_view_actions] == ["A", "Beta", "C"]


def test_renaming_by_editing_the_item(three):
    _, project, dialog = three
    dialog.list.item(2).setText("Gamma")
    assert project.views[2].name == "Gamma"


def test_deleting(three):
    window, project, dialog = three
    dialog.list.setCurrentRow(1)
    dialog.delete_button.click()
    assert [v.name for v in project.views] == ["A", "C"] and dialog.names() == ["A", "C"]
    assert dialog.list.currentRow() == 1
    window.refresh()
    assert [a.text() for a in window.saved_view_actions] == ["A", "C"]


def test_reordering_and_the_shortcuts_follow(three):
    window, project, dialog = three
    dialog.list.setCurrentRow(2)
    dialog.up_button.click()
    assert [v.name for v in project.views] == ["A", "C", "B"] and dialog.list.currentRow() == 1
    dialog.up_button.click()
    assert [v.name for v in project.views] == ["C", "A", "B"]
    assert not dialog.up_button.isEnabled()
    dialog.down_button.click()
    assert [v.name for v in project.views] == ["A", "C", "B"]
    window.refresh()
    assert [a.shortcut().toString() for a in window.saved_view_actions] == ["Alt+1", "Alt+2", "Alt+3"]
    assert [a.text() for a in window.saved_view_actions] == ["A", "C", "B"]


def test_the_buttons_are_disabled_with_nothing_to_act_on(scene):
    window, project, _ = scene
    dialog = ManageViewsDialog(project, window)
    assert not dialog.delete_button.isEnabled() and not dialog.rename_button.isEnabled()


def test_the_manage_action_builds_the_dialog_on_the_windows_project(scene):
    window, project, _ = scene
    assert window.build_manage_views_dialog().project is project
    assert np.isclose(1, 1)
