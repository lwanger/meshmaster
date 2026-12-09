"""The project list: selection by click, eyes, filter, rename in place, the right-click menu, dragging."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from smlibpy import Mesh

from meshmaster import theme
from meshmaster.project import Project


@pytest.fixture
def project():
    project = Project.new()
    project.add_shape("box")
    project.add_shape("sphere")
    project.add_shape("cylinder")
    project.add_shape("cone")
    project.select([])
    return project


@pytest.fixture
def window(make_window, project):
    return make_window(project)


def names(items):
    return [i.name for i in items]


def grouped_window(make_window, project):
    """Box 1 and Sphere 1 in "Pair"; rows: Pair, Box 1, Sphere 1, Cylinder 1, Cone 1."""
    project.group(project.models[:2], name="Pair")
    return make_window(project)


def menu_item(window, index, label):
    menu = window.model_list.context_menu(index)
    return next(a for a in menu.actions() if a.data() == label)


# ---- header

def test_the_header_says_project_with_a_count_of_models(window):
    assert window.model_list.header_texts() == ("Project", "4 models")


def test_the_header_counts_planes_and_uses_the_singular(project, make_window):
    project.add_plane("z", 0.0)
    project.select(project.models[1:])
    project.delete()
    window = make_window(project)

    assert window.model_list.header_texts()[1] == "1 model · 1 plane"

    project.add_plane("x", 1.0)
    window.refresh()

    assert window.model_list.header_texts()[1] == "1 model · 2 planes"


def test_the_header_title_is_bold(window):
    assert window.model_list.title.font().bold()


# ---- selection by click

def test_a_plain_click_selects_only_that_row(window):
    window.click_row(0)
    window.click_row(2)

    assert names(window.project.selection) == ["Cylinder 1"]
    assert window.row_selected_states() == [False, False, True, False]


def test_ctrl_click_adds_and_removes_the_row(window):
    window.click_row(0)
    window.click_row(2, Qt.ControlModifier)
    assert names(window.project.selection) == ["Box 1", "Cylinder 1"]

    window.click_row(0, Qt.ControlModifier)
    assert names(window.project.selection) == ["Cylinder 1"]


def test_shift_click_selects_the_range_from_the_anchor(window):
    window.click_row(1)

    window.click_row(3, Qt.ShiftModifier)

    assert names(window.project.selection) == ["Sphere 1", "Cylinder 1", "Cone 1"]

    window.click_row(0, Qt.ShiftModifier)  # the anchor is still row 1

    assert names(window.project.selection) == ["Box 1", "Sphere 1"]


def test_shift_click_range_starts_from_the_last_ctrl_click(window):
    window.click_row(0)
    window.click_row(2, Qt.ControlModifier)

    window.click_row(3, Qt.ShiftModifier)

    assert names(window.project.selection) == ["Cylinder 1", "Cone 1"]


def test_shift_click_without_an_anchor_acts_like_a_plain_click(window):
    window.click_row(2, Qt.ShiftModifier)

    assert names(window.project.selection) == ["Cylinder 1"]


def test_clicking_a_group_row_selects_all_its_members(make_window, project):
    window = grouped_window(make_window, project)
    window.click_row(3)

    window.click_row(0)

    assert names(window.project.selection) == ["Box 1", "Sphere 1"]
    assert window.row_selected_states() == [True, True, True, False, False]


def test_clicking_a_member_selects_just_that_member(make_window, project):
    window = grouped_window(make_window, project)

    window.click_row(1)

    assert names(window.project.selection) == ["Box 1"]
    assert window.row_selected_states() == [False, True, False, False, False]


def test_ctrl_click_on_a_group_row_adds_then_removes_its_members(make_window, project):
    window = grouped_window(make_window, project)
    window.click_row(3)

    window.click_row(0, Qt.ControlModifier)
    assert names(window.project.selection) == ["Box 1", "Sphere 1", "Cylinder 1"]

    window.click_row(0, Qt.ControlModifier)
    assert names(window.project.selection) == ["Cylinder 1"]


def test_shift_click_over_a_group_selects_its_members_too(make_window, project):
    window = grouped_window(make_window, project)
    window.click_row(0)

    window.click_row(3, Qt.ShiftModifier)

    assert names(window.project.selection) == ["Box 1", "Sphere 1", "Cylinder 1"]


def test_the_planes_row_selects_all_planes_and_a_plane_row_just_one(project, make_window):
    project.add_plane("z", 0.0)
    project.add_plane("x", 2.0)
    window = make_window(project)
    planes_row = window.row_kinds().index("planes")

    window.click_row(planes_row)
    assert len(project.plane_selection) == 2
    assert project.selection == []

    window.click_row(planes_row + 1)
    assert project.plane_selection == [project.planes[0]]

    window.click_row(0, Qt.ControlModifier)
    assert project.selection == [project.models[0]]
    assert project.plane_selection == [project.planes[0]]


def test_a_click_shows_in_the_view(window):
    window.click_row(1)

    assert window.project.selection == [window.project.models[1]]
    assert window.viewport.color_of(window.project.models[1]) == window.viewport.color_of(window.project.models[1])
    assert window.viewport.color_of(window.project.models[1]) != window.viewport.color_of(window.project.models[0])


def test_a_selected_row_is_highlighted_with_the_list_selection_color(window, qapp):
    window.show()
    window.click_row(1)
    qapp.processEvents()

    row = window.model_list._rows[1]
    image = row.grab().toImage()

    assert image.pixelColor(row.width() - 1, 1).name() == theme.current.list_selection
    other = window.model_list._rows[0].grab().toImage()
    assert other.pixelColor(row.width() - 1, 1).name() != theme.current.list_selection


# ---- each row's look

def test_the_color_square_follows_how_the_item_is_drawn(project, make_window):
    project.add_plane("z", 0.0)
    project.select([])
    window = make_window(project)
    lst = window.model_list
    plane_row = window.row_kinds().index("plane")

    assert lst.row_swatch_color(0) == theme.current.model
    assert lst.row_swatch_color(plane_row) == theme.current.plane

    window.click_row(0)
    assert lst.row_swatch_color(0) == theme.current.selected
    window.click_row(plane_row)
    assert lst.row_swatch_color(plane_row) == theme.current.plane_selected


def test_subtract_rows_get_keep_and_cut_away_labels_and_colors(window):
    window.project.select_all()
    window.refresh()
    window.boolean_panel.set_operation("difference")
    lst = window.model_list

    assert lst.row_labels(0) == ["keep"]
    assert lst.row_labels(1) == ["cut away"]
    assert lst.row_swatch_color(0) == theme.current.kept
    assert lst.row_swatch_color(1) == theme.current.cut


def test_a_wireframe_model_is_labeled_wire(window):
    window.project.set_appearance(window.project.models[1], wireframe=True)
    window.refresh()

    assert [window.model_list.row_labels(i) for i in range(2)] == [[], ["wire"]]


def test_a_model_that_is_not_closed_is_labeled_open_edges(window):
    model = window.project.models[0]
    model.mesh = Mesh(model.mesh.vertices, model.mesh.triangles[:-1])
    window.refresh()

    assert window.model_list.row_labels(0) == ["open edges"]
    assert window.model_list.row_labels(1) == []


def test_the_open_edges_check_is_kept_between_refreshes(window, monkeypatch):
    from meshmaster import faces

    window.refresh()
    calls = []
    monkeypatch.setattr(faces, "is_closed", lambda mesh: calls.append(mesh) or True)

    window.refresh()
    window.refresh()

    assert calls == []


# ---- eyes

def test_every_row_has_an_eye_and_it_does_not_change_the_selection(make_window, project):
    project.add_plane("z", 0.0)
    window = grouped_window(make_window, project)
    window.click_row(3)

    assert len(window.row_eye_open_states()) == len(window.model_rows()) == 7
    for index in (0, 3, window.row_kinds().index("plane")):
        window.row_eye(index).click()

    assert [m.hidden for m in project.models] == [True, True, True, False]
    assert project.planes[0].hidden
    assert names(project.selection) == ["Cylinder 1"]


def test_the_eye_on_a_group_row_hides_all_members_and_shows_them_again(make_window, project):
    window = grouped_window(make_window, project)

    window.row_eye(0).click()
    assert [m.hidden for m in project.models] == [True, True, False, False]

    window.row_eye(0).click()
    assert not any(m.hidden for m in project.models)


def test_the_eye_on_the_planes_row_hides_all_planes(project, make_window):
    project.add_plane("z", 0.0)
    project.add_plane("x", 2.0)
    window = make_window(project)

    window.row_eye(window.row_kinds().index("planes")).click()

    assert all(p.hidden for p in project.planes)


def test_hiding_with_an_eye_is_not_an_undo_step(window):
    steps = len(window.project._undo)

    window.row_eye(0).click()

    assert len(window.project._undo) == steps


def test_the_header_eye_hides_and_shows_models_and_planes(project, make_window):
    project.add_plane("z", 0.0)
    window = make_window(project)

    window.model_list.header_eye.click()
    assert all(m.hidden for m in project.models) and project.planes[0].hidden

    window.model_list.header_eye.click()
    assert not any(m.hidden for m in project.models) and not project.planes[0].hidden


# ---- filter

def test_the_filter_narrows_rows_to_names_containing_the_text_ignoring_case(window):
    window.model_list.filter.setText("CYL")

    assert window.model_rows() == ["Cylinder 1"]

    window.model_list.filter.setText("")

    assert len(window.model_rows()) == 4


def test_a_group_is_shown_when_a_member_matches(make_window, project):
    window = grouped_window(make_window, project)

    window.model_list.filter.setText("sphere")

    assert window.model_rows() == ["Pair", "Sphere 1"]


def test_a_matching_group_name_shows_all_its_members(make_window, project):
    window = grouped_window(make_window, project)

    window.model_list.filter.setText("pair")

    assert window.model_rows() == ["Pair", "Box 1", "Sphere 1"]


def test_the_filter_narrows_planes_and_survives_a_refresh(project, make_window):
    project.add_plane("z", 0.0)
    project.add_plane("x", 2.0)
    window = make_window(project)

    window.model_list.filter.setText("YZ")
    window.refresh()

    assert window.model_rows() == ["Planes", "Plane 2 (YZ at x = 2.00)"]


def test_the_filter_has_a_placeholder(window):
    assert window.model_list.filter.placeholderText() == "Filter…"


# ---- rename in place

def finish_rename(window, text, key=Qt.Key_Return):
    editor = window.model_list.rename_editor()
    editor.setText(text)
    QTest.keyClick(editor, key)


def test_double_clicking_a_model_name_opens_an_editor_and_enter_renames(window):
    window.model_list.double_click_row(1)

    assert window.model_list.rename_editor() is not None
    assert window.model_list.rename_editor().text() == "Sphere 1"
    finish_rename(window, "Ball")

    assert window.model_rows()[1] == "Ball"
    assert window.project.models[1].name == "Ball"
    assert window.model_list.rename_editor() is None


def test_escape_cancels_the_rename(window):
    window.model_list.double_click_row(1)

    finish_rename(window, "Ball", Qt.Key_Escape)

    assert window.model_rows()[1] == "Sphere 1"
    assert window.model_list.rename_editor() is None


def test_f2_renames_the_one_selected_row(window):
    window.click_row(2)

    window.rename_action.trigger()
    finish_rename(window, "Tube")

    assert window.project.models[2].name == "Tube"
    assert window.rename_action.shortcut().toString() == "F2"


def test_f2_does_nothing_with_several_rows_selected(window):
    window.click_row(0)
    window.click_row(1, Qt.ControlModifier)

    window.rename_action.trigger()

    assert window.model_list.rename_editor() is None


def test_a_group_is_renamed_in_place(make_window, project):
    window = grouped_window(make_window, project)
    window.click_row(0)

    window.rename_action.trigger()
    finish_rename(window, "Twins")

    assert project.groups[0].name == "Twins"
    assert window.model_rows()[0] == "Twins"


def test_a_plane_is_renamed_in_place_and_the_rename_can_be_undone(project, make_window):
    project.add_plane("z", 0.0)
    window = make_window(project)
    index = window.row_kinds().index("plane")

    window.model_list.double_click_row(index)
    finish_rename(window, "Wall")

    assert project.planes[0].name == "Wall"
    assert window.plane_list_texts() == ["Wall"]
    project.undo()
    window.refresh()
    assert window.plane_list_texts() == ["Plane 1 (XY at z = 0.00)"]


def test_an_empty_name_changes_nothing(window):
    window.model_list.double_click_row(0)

    finish_rename(window, "   ")

    assert window.model_rows()[0] == "Box 1"


def test_the_planes_row_cannot_be_renamed(project, make_window):
    project.add_plane("z", 0.0)
    window = make_window(project)

    window.model_list.double_click_row(window.row_kinds().index("planes"))

    assert window.model_list.rename_editor() is None


def test_the_editor_survives_a_refresh_that_changes_no_rows(window):
    window.model_list.double_click_row(1)

    window.refresh()

    assert window.model_list.rename_editor() is not None


# ---- show only / hide / show all

def test_h_hides_the_selection(window):
    window.click_row(0)
    window.click_row(1, Qt.ControlModifier)

    window.hide_action.trigger()

    assert [m.hidden for m in window.project.models] == [True, True, False, False]
    assert window.hide_action.shortcut().toString() == "H"


def test_shift_h_shows_only_the_selection_models_and_planes(project, make_window):
    project.add_plane("z", 0.0)
    project.add_plane("x", 2.0)
    window = make_window(project)
    window.click_row(1)
    window.click_row(window.row_kinds().index("plane"), Qt.ControlModifier)

    window.show_only_action.trigger()

    assert [m.hidden for m in project.models] == [True, False, True, True]
    assert [p.hidden for p in project.planes] == [False, True]
    assert window.show_only_action.shortcut().toString() == "Shift+H"


def test_show_only_shows_a_selected_model_that_was_hidden(window):
    window.project.set_appearance(window.project.models[1], visible=False)
    window.click_row(1)

    window.show_only_action.trigger()

    assert [m.hidden for m in window.project.models] == [True, False, True, True]


def test_alt_h_shows_everything(project, make_window):
    project.add_plane("z", 0.0)
    window = make_window(project)
    window.model_list.header_eye.click()

    window.show_all_action.trigger()

    assert not any(m.hidden for m in project.models) and not project.planes[0].hidden
    assert window.show_all_action.shortcut().toString() == "Alt+H"


def test_the_view_menu_lists_the_hide_actions_and_the_edit_menu_rename(window):
    menus = {a.text(): a.menu() for a in window.menuBar().actions()}

    assert {window.hide_action, window.show_only_action, window.show_all_action} <= set(menus["View"].actions())
    assert window.rename_action in menus["Edit"].actions()


def test_hiding_is_not_an_undo_step(window):
    steps = len(window.project._undo)
    window.click_row(0)

    window.hide_action.trigger()
    window.show_only_action.trigger()
    window.show_all_action.trigger()

    assert len(window.project._undo) == steps


# ---- the right-click menu

def test_the_menu_has_every_item_in_order(window):
    menu = window.model_list.context_menu(0)

    assert [a.data() for a in menu.actions()] == [
        "Rename", "Duplicate", "Show only this", "Hide", "Show as wireframe", "Set color…", "Group", "Ungroup",
        "Lay flat", "Export…", "Delete"]
    assert not menu_item(window, 0, "Lay flat").isEnabled()
    assert "F2" in menu.actions()[0].text() and "Ctrl+D" in menu.actions()[1].text()


def test_right_clicking_an_unselected_row_selects_only_it(window):
    window.click_row(0)
    window.click_row(1, Qt.ControlModifier)

    window.model_list.context_menu(3)

    assert names(window.project.selection) == ["Cone 1"]


def test_right_clicking_a_selected_row_keeps_the_selection(window):
    window.click_row(0)
    window.click_row(1, Qt.ControlModifier)

    window.model_list.context_menu(1)

    assert names(window.project.selection) == ["Box 1", "Sphere 1"]


def test_menu_duplicate_and_delete_act_on_the_selection(window):
    window.click_row(0)
    window.click_row(1, Qt.ControlModifier)

    menu_item(window, 1, "Duplicate").trigger()
    assert len(window.project.models) == 6

    window.click_row(0)
    menu_item(window, 0, "Delete").trigger()
    assert "Box 1" not in window.model_rows()


def test_menu_hide_and_show_only_this(window):
    menu_item(window, 0, "Hide").trigger()
    assert window.project.models[0].hidden

    menu_item(window, 2, "Show only this").trigger()
    assert [m.hidden for m in window.project.models] == [True, True, False, True]


def test_menu_wireframe_toggles_the_selection(window):
    menu_item(window, 0, "Show as wireframe").trigger()
    assert window.project.models[0].wireframe
    assert menu_item(window, 0, "Show as wireframe").isChecked()

    menu_item(window, 0, "Show as wireframe").trigger()
    assert not window.project.models[0].wireframe


def test_menu_group_and_ungroup(window):
    window.click_row(0)
    window.click_row(1, Qt.ControlModifier)

    menu_item(window, 0, "Group").trigger()
    assert window.row_kinds()[0] == "group"

    menu_item(window, 0, "Ungroup").trigger()
    assert "group" not in window.row_kinds()


def test_menu_rename_opens_the_editor(window):
    menu_item(window, 1, "Rename").trigger()

    assert window.model_list.rename_editor() is not None


def test_menu_rename_is_off_with_several_rows_selected(window):
    window.click_row(0)
    window.click_row(1, Qt.ControlModifier)

    assert not menu_item(window, 1, "Rename").isEnabled()


def test_the_menu_export_item_is_the_windows_export_action(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    # Never open the real Export box or a warning: they are modal.
    monkeypatch.setattr(window, "build_export_dialog", lambda: type("Box", (), {"exec": lambda self: 0})())
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)
    fired = []
    window.export_action.triggered.connect(lambda: fired.append(True))

    menu_item(window, 0, "Export…").trigger()

    assert fired == [True]


# ---- dragging

def test_dropping_a_model_on_a_group_row_moves_it_into_the_group(make_window, project):
    window = grouped_window(make_window, project)  # Pair, Box 1, Sphere 1, Cylinder 1, Cone 1

    window.model_list.drop_row(3, 0)

    assert names(project.groups[0].members) == ["Box 1", "Sphere 1", "Cylinder 1"]
    assert window.model_rows() == ["Pair", "Box 1", "Sphere 1", "Cylinder 1", "Cone 1"]


def test_dropping_a_member_on_empty_space_takes_it_out_of_the_group(make_window, project):
    window = grouped_window(make_window, project)

    window.model_list.drop_row(1, None)

    assert names(project.groups[0].members) == ["Sphere 1"]
    assert project.group_of(project.models[0]) is None
    assert window.model_rows() == ["Pair", "Sphere 1", "Box 1", "Cylinder 1", "Cone 1"]


def test_dropping_a_member_on_an_ungrouped_row_takes_it_out_of_the_group(make_window, project):
    window = grouped_window(make_window, project)

    window.model_list.drop_row(1, 3)

    assert project.group_of(project.models[0]) is None


def test_dropping_on_a_member_of_another_group_joins_that_group(make_window, project):
    project.group([project.models[2]], name="Solo")
    window = grouped_window(make_window, project)
    solo_member = window.model_rows().index("Cylinder 1")

    window.model_list.drop_row(window.model_rows().index("Box 1"), solo_member)

    assert names(project.group_of(project.models[2]).members) == ["Cylinder 1", "Box 1"]


def test_dragging_the_last_member_out_removes_the_group(make_window, project):
    project.group([project.models[0]], name="Solo")
    window = make_window(project)

    window.model_list.drop_row(1, None)

    assert project.groups == []


def test_a_drop_can_be_undone(make_window, project):
    window = grouped_window(make_window, project)
    window.model_list.drop_row(3, 0)

    window.undo_action.trigger()

    assert names(project.groups[0].members) == ["Box 1", "Sphere 1"]


def test_dropping_a_group_or_plane_row_does_nothing(project, make_window):
    project.add_plane("z", 0.0)
    window = grouped_window(make_window, project)
    groups = [list(g.members) for g in project.groups]

    window.model_list.drop_row(0, 3)
    window.model_list.drop_row(window.row_kinds().index("plane"), 0)

    assert [list(g.members) for g in project.groups] == groups


def test_dropping_onto_a_group_row_with_a_real_drop_event(make_window, project, qapp):
    from PySide6.QtCore import QMimeData, QPointF
    from PySide6.QtGui import QDropEvent

    from meshmaster.model_list import ROW_MIME

    window = grouped_window(make_window, project)
    window.show()
    qapp.processEvents()
    lst = window.model_list
    mime = QMimeData()
    mime.setData(ROW_MIME, b"3")
    target = lst._rows[0]
    point = QPointF(lst._body.mapFromGlobal(target.mapToGlobal(target.rect().center())))
    event = QDropEvent(point, Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier)

    lst._body.dropEvent(event)

    assert names(project.groups[0].members) == ["Box 1", "Sphere 1", "Cylinder 1"]
