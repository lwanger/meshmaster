import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp):
    project = Project.new()
    project.add_shape("box")
    project.add_shape("sphere")
    project.add_shape("cylinder")
    project.select([])
    win = MainWindow(project)
    yield win
    win.close()


def test_the_model_list_shows_every_model_by_name(window):
    assert window.model_rows() == ["Box 1", "Sphere 1", "Cylinder 1"]


def test_checking_a_row_adds_that_model_to_the_selection(window):
    window.set_row_checked(1, True)

    assert [m.name for m in window.project.selection] == ["Sphere 1"]


def test_unchecking_a_row_removes_that_model_from_the_selection(window):
    window.set_row_checked(0, True)
    window.set_row_checked(1, True)

    window.set_row_checked(0, False)

    assert [m.name for m in window.project.selection] == ["Sphere 1"]


def test_select_all_checks_every_row_and_clicking_again_clears_them(window):
    window.select_all_box.click()

    assert window.project.selection == window.project.models
    assert window.row_checked_states() == [True, True, True]

    window.select_all_box.click()

    assert window.project.selection == []
    assert window.row_checked_states() == [False, False, False]


def test_the_list_follows_the_project_when_a_shape_is_added(window):
    window.project.add_shape("cone")
    window.refresh()

    assert window.model_rows() == ["Box 1", "Sphere 1", "Cylinder 1", "Cone 1"]


def test_undo_from_the_edit_menu_reverts_the_last_change(window):
    window.project.add_shape("cone")
    window.refresh()

    window.undo_action.trigger()

    assert window.model_rows() == ["Box 1", "Sphere 1", "Cylinder 1"]


def test_a_row_eye_shows_whether_its_model_is_visible(window):
    assert window.row_eye_open_states() == [True, True, True]

    window.project.hide(window.project.models[1])
    window.refresh()

    assert window.row_eye_open_states() == [True, False, True]


def test_clicking_a_row_eye_hides_and_shows_that_model(window):
    window.row_eye(0).click()

    assert window.project.models[0].hidden is True
    assert window.row_eye_open_states() == [False, True, True]

    window.row_eye(0).click()

    assert window.project.models[0].hidden is False


def test_the_header_eye_hides_every_model_then_shows_every_model(window):
    window.all_eye.click()

    assert all(m.hidden for m in window.project.models)
    assert window.row_eye_open_states() == [False, False, False]

    window.all_eye.click()

    assert not any(m.hidden for m in window.project.models)
    assert window.row_eye_open_states() == [True, True, True]


def test_hidden_models_show_their_name_without_a_marker(window):
    window.row_eye(2).click()

    assert window.model_rows() == ["Box 1", "Sphere 1", "Cylinder 1"]


def test_groups_show_as_a_parent_row_with_members_below(window):
    project = window.project
    project.group([project.models[0], project.models[1]], name="Pair")
    window.refresh()

    assert window.model_rows() == ["Pair", "Box 1", "Sphere 1", "Cylinder 1"]
    assert window.row_kinds() == ["group", "model", "model", "model"]


def test_checking_a_group_row_selects_its_members(window):
    project = window.project
    project.group([project.models[0], project.models[1]], name="Pair")
    window.refresh()

    window.set_row_checked(0, True)

    assert [m.name for m in project.selection] == ["Box 1", "Sphere 1"]


def test_renaming_a_group_or_a_model_from_its_row(window):
    project = window.project
    project.group([project.models[0], project.models[1]], name="Pair")
    window.refresh()

    window.rename_row(0, "Left pair")
    window.rename_row(1, "Left box")

    assert window.model_rows()[:2] == ["Left pair", "Left box"]
    assert project.groups[0].name == "Left pair"
    assert project.models[0].name == "Left box"


def test_delete_removes_only_the_selected_models(window):
    window.set_row_checked(0, True)

    window.delete_action.trigger()

    assert window.model_rows() == ["Sphere 1", "Cylinder 1"]


def test_delete_on_a_selected_group_row_removes_the_group_and_its_members(window):
    project = window.project
    project.group([project.models[0], project.models[1]], name="Pair")
    window.refresh()
    window.set_row_checked(0, True)

    window.delete_action.trigger()

    assert window.model_rows() == ["Cylinder 1"]


def test_group_action_groups_the_selection(window):
    window.set_row_checked(0, True)
    window.set_row_checked(1, True)

    window.group_action.trigger()

    assert window.model_rows() == ["Group 1", "Box 1", "Sphere 1", "Cylinder 1"]


def test_ungroup_action_removes_the_group_row_and_keeps_its_models(window):
    project = window.project
    project.group([project.models[0], project.models[1]], name="Pair")
    window.refresh()
    window.set_row_checked(0, True)

    window.ungroup_action.trigger()

    assert window.model_rows() == ["Box 1", "Sphere 1", "Cylinder 1"]


def test_duplicate_on_a_selected_group_row_copies_the_whole_group(window):
    project = window.project
    project.group([project.models[0], project.models[1]], name="Pair")
    window.refresh()
    window.set_row_checked(0, True)

    window.duplicate_action.trigger()

    assert window.model_rows() == [
        "Pair", "Box 1", "Sphere 1", "Group 1", "Box 2", "Sphere 2", "Cylinder 1",
    ]


def test_the_help_menu_lists_every_wired_shortcut(window):
    shortcuts = dict(window.keyboard_shortcuts())

    assert shortcuts["Duplicate"] == "Ctrl+D"
    assert shortcuts["Group"] == "Ctrl+G"
    assert shortcuts["Ungroup"] == "Ctrl+Shift+G"
    assert shortcuts["Select all"] == "Ctrl+A"
    assert shortcuts["Delete"] == "Del"
    assert shortcuts["Undo"] == "Ctrl+Z"


def test_the_shortcut_dialog_has_one_row_per_shortcut(window):
    dialog = window.build_shortcuts_dialog()

    assert dialog.table.rowCount() == len(window.keyboard_shortcuts())
    assert dialog.windowTitle() == "Keyboard shortcuts"


def test_the_help_menu_has_the_shortcuts_entry():
    project = Project.new()
    win = MainWindow(project)
    menus = [action.text() for action in win.menuBar().actions()]

    assert "Help" in menus
    win.close()


def test_ctrl_i_inverts_the_selection(window):
    window.set_row_checked(0, True)

    window.invert_action.trigger()

    assert [m.name for m in window.project.selection] == ["Sphere 1", "Cylinder 1"]
    assert dict(window.keyboard_shortcuts())["Invert selection"] == "Ctrl+I"


def test_ctrl_shift_a_selects_none(window):
    window.project.select_all()
    window.refresh()

    window.select_none_action.trigger()

    assert window.project.selection == []
    assert dict(window.keyboard_shortcuts())["Select none"] == "Ctrl+Shift+A"


def test_the_model_panel_fits_plane_labels_and_the_viewport_is_wide(window):
    window.resize(1280, 800)
    window.show()

    side, view, panel = window.splitter.sizes()

    assert 280 <= side <= 400  # wide enough for a plane row's label, tag and eye
    assert view > side
    assert view > panel


def test_subtract_tags_the_kept_and_cut_rows(window):
    window.project.select_all()
    window.refresh()
    window.boolean_panel.set_operation("difference")

    assert [row.tag.text() for row in window._rows] == ["[kept]", "[subtracted]", "[subtracted]"]


def test_rows_have_no_subtract_tags_for_union(window):
    window.project.select_all()
    window.refresh()

    assert [row.tag.text() for row in window._rows] == ["", "", ""]


def test_changing_the_base_moves_the_tags(window):
    window.project.select_all()
    window.refresh()
    window.boolean_panel.set_operation("difference")
    window.boolean_panel.set_base(window.project.models[1])

    assert [row.tag.text() for row in window._rows] == ["[subtracted]", "[kept]", "[subtracted]"]


def test_kept_and_cut_models_are_coloured_in_the_viewport(window):
    from meshmaster.viewport import CUT_COLOUR, KEPT_COLOUR

    window.project.select_all()
    window.refresh()
    window.boolean_panel.set_operation("difference")
    window.boolean_panel.set_base(window.project.models[0])

    assert window.viewport.colour_of(window.project.models[0]) == KEPT_COLOUR
    assert window.viewport.colour_of(window.project.models[1]) == CUT_COLOUR


def test_the_right_panel_fits_its_contents_without_clipping(window):
    window.resize(1280, 800)
    window.show()
    QApplication.processEvents()

    assert window.right_panel.widget().minimumSizeHint().width() <= window.right_panel.viewport().width()
    window.close()


def test_undoing_a_subtract_restores_the_kept_and_subtracted_tags(qapp):
    from meshmaster.viewport import CUT_COLOUR, KEPT_COLOUR

    project = Project.new()
    project.add_shape("box")
    second = project.add_shape("box")
    project.select([second])
    project.translate(x=10)
    project.select([])
    win = MainWindow(project)
    win.project.select_all()
    win.refresh()
    win.boolean_panel.set_operation("difference")
    win.boolean_panel.apply()
    import time
    deadline = time.time() + 60
    while win._boolean is not None and time.time() < deadline:
        QApplication.processEvents()
        time.sleep(0.02)

    win._undo()

    assert [row.tag.text() for row in win._rows] == ["[kept]", "[subtracted]"]
    assert win.viewport.colour_of(win.project.models[0]) == KEPT_COLOUR
    assert win.viewport.colour_of(win.project.models[1]) == CUT_COLOUR
    win.close()


def test_ctrl_z_undoes_the_project_from_a_number_field(qapp):
    from PySide6.QtTest import QTest

    project = Project.new()
    project.add_shape("box")
    project.add_shape("sphere")
    project.select([])
    win = MainWindow(project)
    win.show()
    QApplication.processEvents()
    project.select([project.models[0]])
    project.translate(x=3)
    project.select([])
    win.refresh()
    field = win.transform_panel.move_fields[0]
    field.setFocus()
    QApplication.processEvents()

    QTest.keyClick(field, Qt.Key_Z, Qt.ControlModifier)

    assert project.models[0].mesh.vertices[:, 0].min() < 0.5
    win.close()


def test_ctrl_z_still_undoes_typing_inside_a_number_field(qapp):
    from PySide6.QtTest import QTest

    project = Project.new()
    project.add_shape("box")
    project.add_shape("sphere")
    project.select([])
    win = MainWindow(project)
    win.show()
    QApplication.processEvents()
    field = win.transform_panel.move_fields[0]
    field.setFocus()
    QApplication.processEvents()
    QTest.keyClicks(field, "9")
    before = len(project._undo)

    QTest.keyClick(field, Qt.Key_Z, Qt.ControlModifier)

    assert field.text() == "0"
    assert len(project._undo) == before
    win.close()
