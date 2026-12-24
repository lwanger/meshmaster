"""Marks drawn on the view to show the assistant what is meant: drawing them, what they cover, and sending them."""
import json
import threading
import time

import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from meshmaster import agent_api, marks, session, session_cli, settings, theme
from meshmaster.project import Project
from tests.test_agent_panel import FAKE, wait_until_done


@pytest.fixture
def window(make_window, qapp):
    """A small box in front of a big one, seen from the front, and a third off to the side."""
    project = Project.new()
    project.add_shape("box", name="big", size=(4, 1, 4))
    small = project.add_shape("box", name="small", size=(1, 1, 1))
    project.select([small])
    project.translate(y=-3)
    side = project.add_shape("box", name="side", size=(1, 1, 1))
    project.select([side])
    project.translate(x=6)
    project.select([])
    window = make_window(project)
    window.resize(1200, 800)
    window.show()
    qapp.processEvents()
    window.refresh()
    window.view_actions["front"].trigger()
    window._fit_everything()
    window.markup_action.setChecked(True)
    window.agent_dock.hide()  # the whole height for the view
    qapp.processEvents()
    return window


def drag(window, start, end):
    """Drag with the left button between two places given as points of the model's space."""
    view = window.viewport
    a, b = (QPoint(*(round(v) for v in view.to_display(p))) for p in (start, end))
    QTest.mousePress(view, Qt.LeftButton, Qt.NoModifier, a)
    QTest.mouseMove(view, (a + b) / 2)
    QTest.mouseMove(view, b)
    QTest.mouseRelease(view, Qt.LeftButton, Qt.NoModifier, b)


def circle_small(window, note=""):
    window.viewport.marks.set_on(True)
    window.viewport.marks.set_tool("circle")
    middle = window.project.find(name="small")[0].mesh.vertices.mean(axis=0)
    drag(window, middle + (-0.4, 0, 0.4), middle + (0.4, 0, -0.4))
    if note:
        QTest.keyClicks(window.viewport.marks.note_box, note)
    QTest.keyClick(window.viewport.marks.note_box, Qt.Key_Return)


# ---- drawing --------------------------------------------------------------------------------

def test_a_drag_draws_and_does_not_turn_the_view_or_change_the_project(window):
    layer, before = window.viewport.marks, window.viewport.camera_view()
    steps, dirty = window.project.undo_steps, window.project.dirty
    window.agent_panel.markup_button.click()
    assert layer.on and not layer.bar.isHidden() and window.agent_panel.markup_button.isChecked()
    circle_small(window, "too thin")
    assert [(m.kind, m.note) for m in layer.marks] == [("circle", "too thin")]
    assert marks.same_view(before, window.viewport.camera_view())
    assert (window.project.undo_steps, window.project.dirty) == (steps, dirty)
    assert window.project.selection == []


def test_a_click_that_did_not_drag_draws_nothing(window):
    window.viewport.marks.set_on(True)
    drag(window, (0, 0, 0), (0, 0, 0))
    assert window.viewport.marks.marks == []


def test_undo_and_delete_take_back_marks_and_leave_the_project_alone(window):
    layer, models = window.viewport.marks, len(window.project.models)
    circle_small(window)
    circle_small(window)
    window.project.select([window.project.models[0]])
    QTest.keyClick(window.viewport, Qt.Key_Z, Qt.ControlModifier)
    assert len(layer.marks) == 1
    QTest.keyClick(window.viewport, Qt.Key_Delete)
    QTest.keyClick(window.viewport, Qt.Key_Z, Qt.ControlModifier)  # nothing left to take back
    assert layer.marks == [] and len(window.project.models) == models
    circle_small(window)
    circle_small(window)
    layer.bar.clear_button.click()
    assert layer.marks == []


def test_esc_ends_marking_up_and_keeps_the_tool_and_the_marks(window):
    window.choose_tool("move")
    circle_small(window)
    QTest.keyClick(window.viewport, Qt.Key_Escape)
    assert not window.viewport.marks.on and window.active_tool() == "move"
    assert len(window.viewport.marks.marks) == 1
    window.viewport.marks.set_on(True)
    window.choose_tool("rotate")  # a tool needs the mouse
    assert not window.viewport.marks.on


def test_a_note_can_be_left_out_with_esc(window):
    layer = window.viewport.marks
    layer.set_on(True)
    drag(window, (-1, 0, 1), (1, 0, -1))
    QTest.keyClicks(layer.note_box, "no")
    QTest.keyClick(layer.note_box, Qt.Key_Escape)
    assert layer.on and layer.marks[0].note == "" and layer.note_box.isHidden()


def test_clicking_in_the_request_box_keeps_the_note_and_the_cursor_there(window, qapp):
    layer, box = window.viewport.marks, window.agent_panel.box
    window.show_assistant()
    window.activateWindow()
    layer.set_on(True)
    drag(window, (-1, 0, 1), (1, 0, -1))
    QTest.keyClicks(layer.note_box, "wider")
    box.setFocus()
    qapp.processEvents()
    assert layer.marks[0].note == "wider" and layer.note_box.isHidden()
    assert window.focusWidget() is box


def test_marks_show_only_in_their_own_view_and_a_click_goes_back(window, qapp):
    layer = window.viewport.marks
    circle_small(window)
    front = window.viewport.camera_view()
    window.view_actions["top"].trigger()
    layer.set_on(True)
    assert not layer.is_shown(layer.marks[0]) and not layer.bar.show_button.isHidden()
    layer.bar.show_button.click()
    assert marks.same_view(front, window.viewport.camera_view()) and layer.is_shown(layer.marks[0])
    assert layer.bar.show_button.isHidden()


def test_a_new_project_has_no_marks_and_an_empty_one_cannot_be_marked(window):
    circle_small(window)
    window._replace_project(Project.new())
    assert window.viewport.marks.marks == [] and not window.viewport.marks.on
    assert window.viewport.marks.bar.isHidden()


# ---- the Tools menu, the project list and the colors ---------------------------------------------

def rows(window):
    return dict(zip(window.model_list.row_names(), range(100)))


def menu_items(window, index):
    return {a.data(): a for a in window.model_list.context_menu(index).actions()}


def test_there_is_no_mark_up_button_until_it_is_ticked_in_the_tools_menu(make_window, qapp):
    project = Project.new()
    project.add_shape("box")
    window = make_window(project)
    window.show()
    window.show_assistant()
    layer, button = window.viewport.marks, window.agent_panel.markup_button
    assert not window.markup_action.isChecked() and button.isHidden() and layer.bar.isHidden()
    window.agent_dock.close()
    layer.set_on(True)
    assert not layer.on
    window.markup_action.trigger()
    assert not button.isHidden() and not window.agent_dock.isHidden() and settings.get().mark_up
    assert not layer.on and layer.bar.isHidden()  # a drag still turns the view
    button.click()
    assert layer.on and not layer.bar.isHidden()
    QTest.keyClick(window.viewport, Qt.Key_Escape)
    assert not layer.on and layer.bar.isHidden() and not button.isHidden()
    button.click()
    layer.bar.done_button.click()
    assert not layer.on
    button.click()
    window.agent_dock.close()
    qapp.processEvents()
    assert not layer.on
    again = make_window(project)
    assert again.markup_action.isChecked() and again.viewport.marks.enabled and not again.viewport.marks.on


def test_unticking_mark_up_puts_the_marks_away_and_ticking_brings_them_back(window, tmp_path):
    layer = window.viewport.marks
    circle_small(window, "too thin")
    window.markup_action.trigger()
    assert layer._actors == [] and layer.unsent() == [] and "Marks" not in rows(window)
    assert layer.report(tmp_path, window.project)["views"] == [] and window.agent_panel.marks_box.isHidden()
    window.markup_action.trigger()
    assert layer._actors and len(layer.unsent()) == 1 and "1: too thin" in rows(window)


def test_a_note_can_be_changed_in_the_list_and_goes_again(window):
    layer = window.viewport.marks
    circle_small(window, "too thin")
    circle_small(window)
    assert window.model_list.row_names()[-3:] == ["Marks", "1: too thin", "2: circle"]
    layer.set_sent(layer.marks)
    assert window.model_list.row_labels(rows(window)["1: too thin"]) == ["sent"]
    window.click_row(rows(window)["1: too thin"])
    window.rename_action.trigger()
    editor = window.model_list.rename_editor()
    assert editor.text() == "too thin"  # without the number
    editor.setText("  too   wide ")
    QTest.keyClick(editor, Qt.Key_Return)
    assert [m.note for m in layer.marks] == ["too wide", ""] and layer.unsent() == layer.marks[:1]
    window.model_list.rename_row(rows(window)["1: too wide"], "")  # a note may be taken away
    assert "1: circle" in rows(window)


def test_one_mark_is_deleted_and_the_others_keep_their_numbers(window, tmp_path):
    layer, models = window.viewport.marks, len(window.project.models)
    for note in "abc":
        circle_small(window, note)
    window.project.select([window.project.models[0]])
    window.refresh()
    window.click_row(rows(window)["2: b"])
    assert window.project.selection == [] and [m.note for m in layer.selected] == ["b"]
    window.delete_action.trigger()
    assert [m.number for m in layer.marks] == [1, 3] and len(window.project.models) == models
    report = layer.report(tmp_path, window.project)
    assert [(m["number"], m["note"]) for m in report["views"][0]["marks"]] == [(1, "a"), (3, "c")]
    menu_items(window, rows(window)["3: c"])["Delete"].trigger()
    menu_items(window, rows(window)["Marks"])["Delete"].trigger()
    assert layer.marks == [] and "Marks" not in rows(window)


def test_delete_means_what_was_chosen_last(window):
    layer = window.viewport.marks
    circle_small(window)
    layer.set_on(False)
    window.click_row(rows(window)["1: circle"])
    window.click_row(rows(window)["side"])
    assert layer.selected == []
    window.delete_action.trigger()
    assert len(layer.marks) == 1 and "side" not in rows(window)


def test_delete_while_marking_up_takes_the_chosen_mark_before_the_last_one(window):
    layer = window.viewport.marks
    circle_small(window, "a")
    circle_small(window, "b")
    window.click_row(rows(window)["1: a"])
    QTest.keyClick(window.viewport, Qt.Key_Delete)
    assert [m.note for m in layer.marks] == ["b"]


def test_ctrl_and_shift_choose_several_marks(window):
    layer = window.viewport.marks
    for note in "abc":
        circle_small(window, note)
    at = rows(window)
    window.click_row(at["1: a"])
    window.click_row(at["3: c"], Qt.ControlModifier)
    assert [m.note for m in layer.selected] == ["a", "c"]
    window.click_row(at["1: a"], Qt.ControlModifier)
    assert [m.note for m in layer.selected] == ["c"]
    window.click_row(at["2: b"], Qt.ShiftModifier)
    assert {m.note for m in layer.selected} == {"a", "b"}  # from the last one Ctrl-clicked
    window.click_row(at["Marks"])
    assert len(layer.selected) == 3 and window.row_selected_states()[at["Marks"]]


def test_a_hidden_mark_is_not_drawn_or_sent(window, tmp_path):
    layer = window.viewport.marks
    circle_small(window, "a")
    circle_small(window, "b")
    window.row_eye(rows(window)["1: a"]).click()
    assert [m.note for m in layer.unsent()] == ["b"] and {m.note for m, _ in layer._actors} == {"b"}
    assert [m["number"] for m in layer.report(tmp_path, window.project)["views"][0]["marks"]] == [2]
    window.row_eye(rows(window)["Marks"]).click()
    window.row_eye(rows(window)["Marks"]).click()
    assert len(layer.unsent()) == 2 and all(not m.hidden for m in window.project.models)


def test_each_view_has_its_own_list_of_marks(window, qapp):
    layer = window.viewport.marks
    circle_small(window, "a")
    window.viewport.zoom_by(0.8)
    circle_small(window, "b")  # the same view, nearer
    assert window.model_list.row_names()[-3:] == ["Marks", "1: a", "2: b"]
    window.view_actions["top"].trigger()
    layer.set_on(True)
    drag(window, (-1, 0, 0), (1, 0.4, 0))
    layer.finish_note()
    assert window.model_list.row_names()[-5:] == ["Marks, view 1", "1: a", "2: b", "Marks, view 2", "3: circle"]
    at = rows(window)
    assert [window.model_list.row_labels(at[f"Marks, view {n}"]) for n in (1, 2)] == [["other view"], []]
    window.click_row(at["Marks, view 1"])
    assert [m.note for m in layer.selected] == ["a", "b"]
    menu_items(window, at["Marks, view 1"])["Go to its view"].trigger()
    assert marks.same_view(layer.marks[0].view, window.viewport.camera_view())
    window.model_list.fold_button(rows(window)["Marks, view 1"]).click()
    assert window.model_list.row_names()[-3:] == ["Marks, view 1", "Marks, view 2", "3: circle"]
    window.row_eye(rows(window)["Marks, view 1"]).click()
    assert [m.number for m in layer.unsent()] == [3]
    menu_items(window, rows(window)["Marks, view 1"])["Delete"].trigger()
    assert [m.number for m in layer.marks] == [3] and window.model_list.row_names()[-2:] == ["Marks", "3: circle"]


def test_marks_stay_on_what_they_were_drawn_on_when_the_view_is_zoomed_or_slid(window):
    view, layer = window.viewport, window.viewport.marks
    circle_small(window)
    mark = layer.marks[0]
    low, _ = window.project.find(name="small")[0].bounds
    corners = [low + (0.1, 0, 0.9), low + (0.9, 0, 0.1)]  # on the face that is seen, where the circle's box is

    def gaps():
        scale, shift = marks.carry(mark, view.camera_view())
        drawn = marks.to_pixels(scale * np.asarray(mark.points) + shift, view.width(), view.height())
        return np.abs(drawn - [view.to_display(corner) for corner in corners])

    start = gaps().max()  # the drag was aimed at the middle of the box, a little behind its face
    for change in (lambda: view.zoom_by(0.6), lambda: view.pan_by(50, -30), lambda: view.zoom_by(3)):
        change()
        assert layer.is_shown(mark) and gaps().max() < 2 * start + 2
    view.zoom_by(1e-4)  # past the face
    view.pan_by(0, 0)
    window.view_actions["top"].trigger()
    assert not layer.is_shown(mark)


@pytest.mark.parametrize("parallel", [False, True])
def test_a_carried_mark_lands_where_the_space_it_was_drawn_on_does(parallel):
    from meshmaster.model import SavedView

    then = SavedView("", (1, -20, 2), (1, 0, 2), (0, 0, 1), parallel, 6.0, 30.0)
    now = SavedView("", (3, -9, 1), (3, 5, 1), (0, 0, 1), parallel, 2.5, 40.0)
    point = np.array([1.5, -4.0, 3.0])

    def place(view):  # (u, v) of the point in a camera that looks along y
        x, depth, z = point - view.position
        half = view.parallel_scale if parallel else depth * np.tan(np.radians(view.view_angle) / 2)
        return np.array([x, -z]) / (2 * half)

    mark = marks.Mark("pen", [tuple(place(then))], then, depth=16.0)
    scale, shift = marks.carry(mark, now)
    np.testing.assert_allclose(scale * place(then) + shift, place(now), atol=1e-9)
    if not parallel:
        assert marks.carry(mark, SavedView("", (1, -3, 2), (1, 5, 2), (0, 0, 1))) is None  # in front of the point


def test_shift_drag_turns_the_view_while_marking_up(window):
    layer, view = window.viewport.marks, window.viewport
    layer.set_on(True)
    view.render_window.SetSize(view.width(), view.height())  # nothing is drawn in the tests, so it has none
    before = view.camera_view()
    a, b = QPoint(300, 300), QPoint(360, 330)
    QTest.mousePress(view, Qt.LeftButton, Qt.ShiftModifier, a)
    QTest.mouseMove(view, b)
    QTest.mouseRelease(view, Qt.LeftButton, Qt.ShiftModifier, b)
    assert layer.marks == [] and layer.on and window.project.face_selection == []
    assert np.isfinite(view.camera_view().position).all()
    assert not marks.same_direction(before, view.camera_view())
    circle_small(window)  # and a plain drag draws again
    assert len(layer.marks) == 1


def test_a_mark_of_another_view_says_so_and_its_menu_goes_there(window, qapp):
    layer = window.viewport.marks
    circle_small(window)
    window.view_actions["top"].trigger()
    layer.changed.emit()  # the tests draw nothing, so nothing notices the camera moved
    index = rows(window)["Marks"]
    assert window.model_list.row_labels(index) == ["other view"]
    menu_items(window, index)["Go to its view"].trigger()
    assert layer.is_shown(layer.marks[0]) and window.model_list.row_labels(rows(window)["Marks"]) == []


def test_marks_have_colors_that_are_kept_for_the_next_and_can_be_changed(window, tmp_path):
    layer = window.viewport.marks
    circle_small(window)
    colors = {a.text(): a for a in layer.bar.color_menu.actions()}
    colors["Blue"].trigger()
    circle_small(window)
    assert settings.get().mark_color == theme.MARK_COLORS[4][1] == layer.marks[1].color

    def inks():
        view = layer.report(tmp_path, window.project)["views"][0]
        picture = np.asarray(Image.open(view["marked"])).reshape(-1, 3)
        found = {name for name, ink in theme.MARK_COLORS
                 if (picture == [int(ink[i:i + 2], 16) for i in (1, 3, 5)]).all(axis=1).any()}
        return [m["color"] for m in view["marks"]], found

    assert inks()[0] == ["pink", "blue"] and "Blue" in inks()[1]
    recolor = menu_items(window, rows(window)["1: circle"])["Set color"].menu()
    next(a for a in recolor.actions() if a.text() == "Green").trigger()
    assert inks()[0] == ["green", "blue"]
    assert window.model_list.row_swatch_color(rows(window)["1: circle"]) == theme.MARK_COLORS[3][1]


def test_a_color_that_makes_no_sense_in_the_settings_file_is_not_used(window):
    settings.update(mark_color="sky")
    assert window.viewport.marks.ink == theme.current.mark
    circle_small(window)


# ---- what they cover -------------------------------------------------------------------------

def test_a_circle_names_the_model_in_front_and_the_one_behind_it(window, tmp_path):
    circle_small(window, "round this")
    report = window.viewport.marks.report(tmp_path, window.project)
    mark = report["views"][0]["marks"][0]
    assert (mark["number"], mark["kind"], mark["note"]) == (1, "circle", "round this")
    assert [(m["name"], m["in_front"]) for m in mark["models"]] == [("small", True), ("big", False)]
    low, high = window.project.find(name="small")[0].bounds
    for point in mark["models"][0]["points"]:
        assert np.all(point >= low - 1e-3) and np.all(point <= high + 1e-3)
        assert abs(point[1] - low[1]) < 1e-3  # on the face that is seen


def test_an_arrow_gives_the_place_at_its_tip_even_when_it_stops_just_short(window, tmp_path):
    layer = window.viewport.marks
    layer.set_on(True)
    layer.set_tool("arrow")
    middle = window.project.find(name="side")[0].mesh.vertices.mean(axis=0)
    face = middle - (0, 0.5, 0)  # the side that is seen
    drag(window, middle + (0, 0, 2), face)
    edge = window.viewport.to_display(middle + (0, -0.5, 0.5))
    layer._end_note(False)
    layer.press(edge[0], edge[1] - 80)
    layer.release(edge[0], edge[1] - 9)
    first, second = layer.report(tmp_path, window.project)["views"][0]["marks"]
    assert [m["name"] for m in first["models"]] == ["side"] and "near" not in first
    np.testing.assert_allclose(first["models"][0]["points"][0], face, atol=0.05)
    assert [m["name"] for m in second["models"]] == ["side"] and second["near"]


def test_a_pen_loop_means_what_is_inside_and_a_line_what_is_under_it():
    turn = np.linspace(0, 6, 40)
    loop = marks.Mark("pen", list(map(tuple, np.column_stack([np.cos(turn), np.sin(turn)]))))
    line = marks.Mark("pen", [(x, 0.0) for x in np.linspace(0, 1, 10)])
    assert min(np.hypot(*p) for p in marks.samples(loop)) < 0.2
    assert marks.encloses(line) is None and all(p[1] == 0 for p in marks.samples(line))


def test_marks_in_two_views_come_with_a_pair_of_pictures_each_and_the_view_is_put_back(window, tmp_path):
    circle_small(window)
    window.view_actions["top"].trigger()
    window.viewport.marks.set_on(True)
    drag(window, (-1, 0, 0), (1, 0.4, 0))
    window.view_actions["right"].trigger()
    now = window.viewport.camera_view()
    report = window.viewport.marks.report(tmp_path, window.project)
    assert marks.same_view(now, window.viewport.camera_view())
    assert [[m["number"] for m in v["marks"]] for v in report["views"]] == [[1], [2]]
    for view in report["views"]:
        marked, plain = (np.asarray(Image.open(view[k])) for k in ("marked", "plain"))
        assert marked.shape == plain.shape == (view["size"][1], view["size"][0], 3)
        assert (marked != plain).any()
    json.dumps(report)


def test_the_same_view_can_be_drawn_again_from_its_camera(window, tmp_path):
    circle_small(window)
    view = window.viewport.marks.report(tmp_path, window.project)["views"][0]
    again = tmp_path / "again.png"
    window.project.render(again, size=tuple(view["size"]), camera=view["camera"])
    np.testing.assert_allclose(np.asarray(Image.open(again).convert("RGB")).astype(int),
                               np.asarray(Image.open(view["plain"])).astype(int), atol=3)


@pytest.mark.parametrize("camera", [
    "front", {}, {"position": (0, 0), "look_at": (0, 0, 0), "up": (0, 0, 1)},
    {"position": (0, 0, 5), "look_at": (0, 0, 0), "up": (0, 0, 1)},
    {"position": (0, -5, 0), "look_at": (0, 0, 0), "up": (0, 0, 1), "view_angle": 0},
    {"position": (0, -5, 0), "look_at": (0, 0, 0), "up": (0, 0, 1), "zoom": 2}])
def test_a_camera_that_cannot_be_used_is_refused_in_words(camera, tmp_path):
    project = Project.new()
    project.add_shape("box")
    with pytest.raises(ValueError, match="camera"):
        project.render(tmp_path / "x.png", camera=camera)


# ---- sending them ----------------------------------------------------------------------------

@pytest.fixture
def panel(window, tmp_path):
    import sys
    fake = tmp_path / "fake_claude.py"
    fake.write_text(FAKE.replace('"plain" in request', '"plainly" in request'))  # a word the marks come with
    settings.update(assistant_command=f'"{sys.executable}" "{fake}"', assistant_notice_accepted=True)
    return window.agent_panel


def test_marks_go_with_the_request_even_without_words_and_only_once(panel, qapp):
    window = panel.window
    circle_small(window, "too thin")
    assert not panel.marks_box.isHidden() and "1 mark" in panel.marks_box.text()
    panel.send()
    wait_until_done(qapp, panel)
    said = panel.log.toPlainText()
    assert "You: (with 1 mark)" in said and "too thin" in said and "small" in said
    files = list(panel._pictures.glob("*-marked.png"))
    assert len(files) == 1 and files[0].name in said
    assert window.viewport.marks.marks[0].sent and not window.viewport.marks.on  # still there to compare with
    assert panel.marks_box.isHidden()
    panel.box.setPlainText("again")
    panel.send()
    wait_until_done(qapp, panel)
    assert "You: again\n" in panel.log.toPlainText()


def test_marks_can_be_left_out_and_are_kept_when_the_request_fails(panel, qapp):
    circle_small(panel.window)
    panel.marks_box.setChecked(False)
    panel.box.setPlainText("words only")
    panel.send()
    wait_until_done(qapp, panel)
    assert "with 1 mark" not in panel.log.toPlainText() and len(panel._layer.unsent()) == 1
    panel.marks_box.setChecked(True)
    panel.box.setPlainText("crash")
    panel.send()
    wait_until_done(qapp, panel)
    assert "with 1 mark" in panel.log.toPlainText() and len(panel._layer.unsent()) == 1


def test_the_person_is_told_once_that_a_photo_will_be_sent(panel, qapp, monkeypatch):
    asked, answers = [], [QMessageBox.No, QMessageBox.Yes]
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: (asked.append(a[2]), answers.pop(0))[1])
    monkeypatch.setattr(panel._layer, "photo_shown", lambda: True)
    circle_small(panel.window)
    assert not panel._layer.bar.photo_note.isHidden()
    panel.send()
    assert "photo" in asked[0] and not panel.running and len(panel._layer.unsent()) == 1
    for _ in range(2):
        if panel._layer.unsent() == []:
            circle_small(panel.window)
        panel.send()
        wait_until_done(qapp, panel)
    assert len(asked) == 2


def ask(qapp, function):
    """Run something that talks to the window from another thread, while the window handles events."""
    result = []
    thread = threading.Thread(target=lambda: result.append(function()))
    thread.start()
    deadline = time.time() + 60
    while thread.is_alive() and time.time() < deadline:
        qapp.processEvents()
        time.sleep(0.005)
    return result[0]


def test_an_outside_assistant_can_read_the_marks_from_the_command_line(window, qapp, tmp_path, capsys):
    window.assistant_action.setChecked(True)
    command = ["--session", "window", "marks", str(tmp_path / "pics")]
    assert ask(qapp, lambda: session_cli.main(command)) == 0
    assert "Nothing is drawn" in capsys.readouterr().out
    circle_small(window, "too thin")
    assert ask(qapp, lambda: session_cli.main(command)) == 0
    report = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    view = report["views"][0]
    assert view["marks"][0]["note"] == "too thin" and Image.open(view["marked"]).size == tuple(view["size"])
    again = tmp_path / "again.png"
    command = ["--session", "window", "render", str(again), "--camera", json.dumps(view["camera"])]
    assert ask(qapp, lambda: session_cli.main(command)) == 0 and again.exists()


def test_without_a_window_there_are_no_marks(tmp_path):
    reply = session.handle(session.HeadlessHost(Project.new()), {"op": "marks", "folder": str(tmp_path)})
    assert not reply["ok"] and "window" in reply["error"]


def test_a_chat_app_gets_the_marks_as_words_and_pictures(window, qapp):
    pytest.importorskip("mcp")
    from meshmaster import mcp_server
    from tests.test_mcp_server import call, text_of

    window.assistant_action.setChecked(True)
    target = mcp_server.Target()
    assert "Nothing is drawn" in text_of(ask(qapp, lambda: call(target, "look_at_marks")))
    circle_small(window, "too thin")
    result = ask(qapp, lambda: call(target, "look_at_marks"))
    assert not result.is_error and "too thin" in text_of(result) and ".png" not in text_of(result)
    assert len([part for part in result.content if part.type == "image"]) == 2


def test_through_the_api_the_pictures_go_with_the_request_and_can_be_looked_at_again(window, tmp_path):
    from types import SimpleNamespace as Reply

    circle_small(window, "too thin")
    report = window.viewport.marks.report(tmp_path, window.project)
    sent = []
    replies = [Reply(content=[Reply(type="tool_use", id="t", name="marks", input={})], stop_reason="tool_use"),
               Reply(content=[Reply(type="text", text="Done.")], stop_reason="end_turn")]

    def create(**given):
        sent.append(list(given["messages"]))
        reply = replies.pop(0)
        reply.usage = Reply(input_tokens=1, output_tokens=1)
        return reply

    host = window.assistant.host
    agent = agent_api.ApiAgent(Reply(messages=Reply(create=create)), "haiku",
                               lambda op, **f: session.handle(host, {"op": op, **f}), tmp_path)
    agent.ask(marks.explain(report, files=False), lambda event: None, pictures=marks.picture_files(report))
    assert [part["type"] for part in sent[0][0]["content"]] == ["image", "image", "text"]
    looked = sent[1][-1]["content"][0]
    assert not looked.get("is_error") and [p["type"] for p in looked["content"]] == ["image", "image", "text"]
