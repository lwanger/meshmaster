"""The Script tool: write, run, save and debug a script on the right of the window, with help for the calls."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QInputDialog, QMessageBox

from meshmaster.project import Project

ADD_BOX = "box = project.add_shape('box')\nproject.select([box])\nproject.translate(x=3.0)\n"


@pytest.fixture
def window(make_window):
    window = make_window(Project.new())
    window.resize(1200, 800)
    window.show()
    window.choose_tool("script")
    return window


@pytest.fixture
def panel(window):
    return window.script_panel


def type_script(panel, text):
    panel.editor.setPlainText(text)


@pytest.fixture
def names_asked(monkeypatch):
    """Answer the 'name of the script' box; `answers` is what the person types, in order."""
    answers = []
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: (answers.pop(0), True) if answers else ("", False))
    return answers


@pytest.fixture
def choose(monkeypatch):
    """Answer 'save, discard or cancel': set `choice["button"]` to the one pressed."""
    choice = {"button": QMessageBox.Discard, "asked": 0}

    def question(*args, **kwargs):
        choice["asked"] += 1
        return choice["button"]

    monkeypatch.setattr(QMessageBox, "question", question)
    return choice


def test_the_tool_is_on_the_rail_and_its_page_has_run_as_the_main_button(window, panel):
    assert window.tool_title() == "Script"
    assert window.tool_primary("script") is None  # the Run button is beside Save, not also at the foot
    assert window.tool_cancel_button().text() == "Close"
    assert {b.text() for b in (panel.save_button, panel.save_as_button, panel.undo_button)} == {"Save", "Save as...", "Undo"}


def test_run_runs_what_is_in_the_editor_as_one_undo_step_without_saving_it(window, panel):
    type_script(panel, ADD_BOX + "project.rotate('z', 45)\n")
    panel.run_button.click()
    assert len(window.project.models) == 1 and window.project.scripts == {}
    window.project.undo()
    assert window.project.models == []


def test_run_can_be_done_again_after_undo_and_a_change(window, panel):
    type_script(panel, ADD_BOX)
    panel.run_button.click()
    panel.undo_button.click()
    assert window.project.models == []
    type_script(panel, "project.add_shape('sphere')\n")
    panel.run_button.click()
    assert [m.name for m in window.project.models] == ["Sphere 1"] or len(window.project.models) == 1


def test_undo_is_off_until_there_is_something_to_undo(window, panel):
    assert not panel.undo_button.isEnabled()
    type_script(panel, ADD_BOX)
    panel.run_button.click()
    assert panel.undo_button.isEnabled()
    panel.undo_button.click()
    assert not panel.undo_button.isEnabled()


def test_an_error_says_what_and_which_line_and_puts_the_cursor_there(window, panel):
    type_script(panel, "a = 1\nb = 2\nproject.nothing_like_this()\n")
    panel.run_button.click()
    assert "AttributeError" in panel.status.text() and "line 3" in panel.status.text()
    assert panel.editor.textCursor().blockNumber() == 2
    assert window.project.models == []


def test_a_refusal_from_the_modeler_is_shown_in_words(window, panel):
    type_script(panel, "box = project.add_shape('box')\nproject.select([box])\nproject.fillet(5)\n")
    panel.run_button.click()
    assert panel.status.text() and "line 3" in panel.status.text()
    assert len(window.project.models) == 0  # the whole run was taken back


def test_a_good_run_clears_the_old_error(window, panel):
    type_script(panel, "boom()\n")
    panel.run_button.click()
    assert panel.status.text()
    type_script(panel, ADD_BOX)
    panel.run_button.click()
    assert "line" not in panel.status.text() and "Error" not in panel.status.text()


# ---- saving

def test_save_on_a_new_script_asks_for_a_name_and_keeps_it(window, panel, names_asked):
    type_script(panel, ADD_BOX)
    names_asked.append("add a box")
    panel.save_button.click()
    assert window.project.scripts == {"add a box": ADD_BOX}
    assert panel.current == "add a box" and not panel.is_changed()
    assert panel.chooser.currentText() == "add a box"


def test_save_without_a_name_given_keeps_nothing(window, panel, names_asked):
    type_script(panel, ADD_BOX)
    names_asked.append("   ")
    panel.save_button.click()
    assert window.project.scripts == {}
    assert panel.status.text() and "name" in panel.status.text()


def test_save_on_a_stored_script_replaces_it(window, panel):
    window.project.add_script("one", "pass\n")
    window.edit_script("one")
    type_script(panel, "project.add_shape('cone')\n")
    assert panel.is_changed()
    panel.save_button.click()
    assert window.project.scripts == {"one": "project.add_shape('cone')\n"} and not panel.is_changed()


def test_save_as_keeps_the_old_one_and_continues_with_the_new_name(window, panel, names_asked):
    window.project.add_script("one", "pass\n")
    window.edit_script("one")
    type_script(panel, ADD_BOX)
    names_asked.append("two")
    panel.save_as_button.click()
    assert window.project.scripts == {"one": "pass\n", "two": ADD_BOX}
    assert panel.current == "two"


def test_save_as_over_another_script_asks_first(window, panel, names_asked, choose):
    window.project.add_script("one", "pass\n")
    window.project.add_script("two", "pass\n")
    window.edit_script("one")
    type_script(panel, ADD_BOX)
    names_asked.append("two")
    choose["button"] = QMessageBox.No
    panel.save_as_button.click()
    assert window.project.scripts["two"] == "pass\n" and choose["asked"] == 1


def test_saving_makes_the_project_unsaved(window, panel, names_asked):
    window.project.dirty = False
    type_script(panel, ADD_BOX)
    names_asked.append("x")
    panel.save_button.click()
    assert window.project.dirty


# ---- choosing, and not losing work

def test_the_chooser_lists_new_and_each_stored_script_and_opens_the_one_chosen(window, panel):
    window.project.add_script("one", "# one\n")
    window.project.add_script("two", "# two\n")
    panel.refresh_chooser()
    assert [panel.chooser.itemText(i) for i in range(panel.chooser.count())] == ["(new script)", "one", "two"]
    panel.chooser.setCurrentText("two")
    assert panel.current == "two" and panel.editor.toPlainText() == "# two\n"
    panel.chooser.setCurrentIndex(0)
    assert panel.current is None


def test_changing_script_with_unsaved_changes_asks_and_can_stay(window, panel, choose):
    window.project.add_script("one", "# one\n")
    window.project.add_script("two", "# two\n")
    panel.refresh_chooser()
    panel.chooser.setCurrentText("one")
    type_script(panel, "changed\n")
    choose["button"] = QMessageBox.Cancel
    panel.chooser.setCurrentText("two")
    assert choose["asked"] == 1 and panel.current == "one" and panel.editor.toPlainText() == "changed\n"
    assert panel.chooser.currentText() == "one"
    choose["button"] = QMessageBox.Discard
    panel.chooser.setCurrentText("two")
    assert panel.current == "two" and panel.editor.toPlainText() == "# two\n"


def test_leaving_the_tool_with_unsaved_changes_asks_and_saving_keeps_them(window, panel, choose):
    window.project.add_script("one", "# one\n")
    window.edit_script("one")
    type_script(panel, "changed\n")
    choose["button"] = QMessageBox.Save
    window.tool_cancel_button().click()
    assert window.active_tool() == "select" and window.project.scripts["one"] == "changed\n"


def test_cancelling_the_question_keeps_the_tool_and_the_text(window, panel, choose):
    type_script(panel, "keep me\n")
    choose["button"] = QMessageBox.Cancel
    window.choose_tool("move")
    assert window.active_tool() == "script" and window.tool_rail.checked() == "script"
    assert panel.editor.toPlainText() == "keep me\n"


def test_discarding_leaves_without_saving(window, panel, choose):
    type_script(panel, "gone\n")
    choose["button"] = QMessageBox.Discard
    window.choose_tool("move")
    assert window.active_tool() == "move" and window.project.scripts == {}


def test_nothing_is_asked_when_nothing_changed(window, panel, choose):
    window.choose_tool("move")
    assert choose["asked"] == 0 and window.active_tool() == "move"


def test_the_tool_stays_up_while_the_project_changes_around_it(window, panel):
    type_script(panel, ADD_BOX)
    panel.run_button.click()
    window.project.select([])
    window.refresh()
    assert window.active_tool() == "script" and panel.editor.toPlainText() == ADD_BOX


# ---- the editor does not steal keys

def test_typing_letters_and_enter_in_the_editor_does_not_switch_tools_or_apply(window, panel):
    panel.editor.clear()
    panel.editor.setFocus()
    for key in (Qt.Key_G, Qt.Key_R, Qt.Key_Return, Qt.Key_S):
        QTest.keyClick(panel.editor, key)
    assert window.active_tool() == "script"
    assert panel.editor.toPlainText() == "gr\ns" and len(window.project.models) == 0


def test_escape_in_the_editor_does_not_leave_the_tool(window, panel):
    panel.editor.setFocus()
    QTest.keyClick(panel.editor, Qt.Key_Escape)
    assert window.active_tool() == "script"


def test_ctrl_z_in_the_editor_undoes_typing_not_the_project(window, panel):
    type_script(panel, ADD_BOX)
    panel.run_button.click()
    panel.editor.setFocus()
    panel.editor.clear()
    panel.editor.insertPlainText("abc")
    panel.editor.document().clearUndoRedoStacks()
    panel.editor.insertPlainText("def")
    QTest.keyClick(panel.editor, Qt.Key_Z, Qt.ControlModifier)
    assert panel.editor.toPlainText() == "abc" and len(window.project.models) == 1


# ---- the help tree

def top_labels(panel):
    tree = panel.help_tree
    return [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())]


def leaf(panel, label):
    """The tree item for a call or member, found by its text, expanding what is above it."""
    from PySide6.QtWidgets import QTreeWidgetItemIterator

    it = QTreeWidgetItemIterator(panel.help_tree)
    while it.value():
        item = it.value()
        if item.childCount() == 0 and item.text(0) in (label, label + "()"):
            return item
        it += 1
    raise AssertionError(f"no {label} in the help tree")


def test_the_help_tree_has_project_model_plane_and_group_closed_at_first(window, panel):
    assert top_labels(panel) == ["project", "model", "plane", "group"]
    assert not panel.help_tree.topLevelItem(0).isExpanded()


def test_filtering_reads_the_whole_help_text_and_opens_the_branches(window, panel):
    panel.help_filter.setText("hide")
    item = leaf(panel, "set_appearance")
    assert item.parent().parent().isExpanded() and item.parent().isExpanded()
    panel.help_filter.setText("wireframe")
    assert {"project", "model"} <= set(top_labels(panel)) and "plane" not in top_labels(panel)
    panel.help_filter.setText("zzzzqq")
    assert top_labels(panel) == [] and "No help matches" in panel.help_detail.text()
    panel.help_filter.setText("")
    assert top_labels(panel) == ["project", "model", "plane", "group"]


def test_choosing_a_call_shows_its_parameters_and_what_it_does(window, panel):
    panel.help_filter.setText("array_around")
    panel.help_tree.setCurrentItem(leaf(panel, "array_around"))
    text = panel.help_detail.text()
    assert "project.array_around(" in text and "axis" in text and "rise" in text and "Args:" in text


def test_choosing_a_member_of_a_model_shows_what_it_is(window, panel):
    panel.help_tree.setCurrentItem(leaf(panel, "triangle_count"))
    assert "model.triangle_count" in panel.help_detail.text() and "triangles" in panel.help_detail.text()


def test_double_clicking_a_call_puts_it_in_the_editor_where_the_cursor_is(window, panel):
    type_script(panel, "x = 1\n")
    cursor = panel.editor.textCursor()
    cursor.movePosition(cursor.MoveOperation.End)
    panel.editor.setTextCursor(cursor)
    panel.help_filter.setText("fillet")
    panel.help_tree.setCurrentItem(leaf(panel, "fillet"))
    panel.insert_selected_call()
    assert panel.editor.toPlainText() == "x = 1\nproject.fillet("
    panel.help_filter.setText("triangle_count")
    panel.help_tree.setCurrentItem(leaf(panel, "triangle_count"))
    panel.insert_selected_call()
    assert panel.editor.toPlainText().endswith("model.triangle_count")


def test_choosing_a_branch_inserts_nothing(window, panel):
    panel.help_tree.setCurrentItem(panel.help_tree.topLevelItem(0))
    before = panel.editor.toPlainText()
    panel.insert_selected_call()
    assert panel.editor.toPlainText() == before


def test_the_list_is_short_and_the_description_has_the_room(window, panel):
    assert panel.help_tree.maximumHeight() <= 150
    assert panel.help_scroll.minimumHeight() >= 140


def test_what_a_script_prints_is_in_a_box_that_scrolls(window, panel):
    type_script(panel, "for i in range(200):\n    print('line', i)\n")
    panel.run_button.click()
    assert panel.note.maximumHeight() <= 120 and panel.note.isReadOnly()
    assert panel.note.verticalScrollBar().maximum() > 0
    assert "line 199" in panel.note.text()


def test_the_help_filter_does_not_switch_tools_when_typing(window, panel):
    panel.help_filter.setFocus()
    QTest.keyClicks(panel.help_filter, "gsrk")
    assert window.active_tool() == "script"


def test_a_new_project_resets_the_tool(window, panel):
    window.project.add_script("one", "# one\n")
    window.edit_script("one")
    window.new_project()
    assert panel.current is None


def test_the_run_button_is_in_the_row_of_buttons_where_it_is_seen_without_scrolling(window, panel):
    window.resize(1200, 700)
    window.show()
    assert panel.run_button.isVisible()
    assert panel.run_button.parent() is panel and panel.run_button.text() == "Run"
    assert panel.run_button.geometry().bottom() < panel.editor.geometry().bottom() + 120  # beside Save, not at the foot
    type_script(panel, ADD_BOX)
    panel.run_button.click()
    assert len(window.project.models) == 1


# ---- the editor helps with indenting

def press(panel, *keys):
    panel.editor.setFocus()
    for key in keys:
        QTest.keyClick(panel.editor, key)


def test_enter_keeps_the_indent_of_the_line(window, panel):
    type_script(panel, "if x:\n    a = 1")
    panel.editor.moveCursor(panel.editor.textCursor().MoveOperation.End)
    press(panel, Qt.Key_Return)
    assert panel.editor.toPlainText() == "if x:\n    a = 1\n    "


def test_enter_after_a_colon_indents_one_more_level(window, panel):
    type_script(panel, "for i in range(3):")
    panel.editor.moveCursor(panel.editor.textCursor().MoveOperation.End)
    press(panel, Qt.Key_Return)
    assert panel.editor.toPlainText() == "for i in range(3):\n    "
    press(panel, Qt.Key_X, Qt.Key_Return)
    assert panel.editor.toPlainText() == "for i in range(3):\n    x\n    "


def test_a_colon_followed_by_a_comment_still_indents_but_a_comment_with_a_colon_does_not(window, panel):
    type_script(panel, "if x:  # then")
    panel.editor.moveCursor(panel.editor.textCursor().MoveOperation.End)
    press(panel, Qt.Key_Return)
    assert panel.editor.toPlainText().endswith("\n    ")
    type_script(panel, "# note:")
    panel.editor.moveCursor(panel.editor.textCursor().MoveOperation.End)
    press(panel, Qt.Key_Return)
    assert panel.editor.toPlainText() == "# note:\n"


def test_backspace_on_an_indent_removes_one_level_and_tab_adds_one(window, panel):
    type_script(panel, "if x:\n    ")
    panel.editor.moveCursor(panel.editor.textCursor().MoveOperation.End)
    press(panel, Qt.Key_Backspace)
    assert panel.editor.toPlainText() == "if x:\n"
    press(panel, Qt.Key_Tab)
    assert panel.editor.toPlainText() == "if x:\n    "
    press(panel, Qt.Key_A, Qt.Key_Tab)
    assert panel.editor.toPlainText() == "if x:\n    a   "  # to the next multiple of four, never a tab character


def test_a_script_made_with_the_auto_indent_runs(window, panel):
    type_script(panel, "for i in range(3):")
    panel.editor.moveCursor(panel.editor.textCursor().MoveOperation.End)
    press(panel, Qt.Key_Return)
    for ch in "project.add_shape('box')":
        QTest.keyClick(panel.editor, ch)
    panel.run_button.click()
    assert len(window.project.models) == 3


# ---- line numbers beside the code, so "line 3" in an error can be found

def test_line_numbers_are_shown_beside_the_code_and_widen_with_more_lines(window, panel):
    type_script(panel, "a = 1\nb = 2\n")
    narrow = panel.editor.line_number_width()
    assert narrow > 0 and panel.editor.line_number_area.isVisible()
    assert panel.editor.viewportMargins().left() == narrow
    type_script(panel, "x\n" * 1200)
    assert panel.editor.line_number_width() > narrow
    assert panel.editor.viewportMargins().left() == panel.editor.line_number_width()


def test_the_gutter_paints_the_numbers_of_the_visible_lines(window, panel):
    from PySide6.QtGui import QImage

    type_script(panel, "\n".join(f"line {i}" for i in range(1, 40)))
    window.resize(1200, 800)
    image = panel.editor.line_number_area.grab().toImage()
    assert isinstance(image, QImage) and not image.isNull()
    dark = sum(1 for x in range(0, image.width(), 2) for y in range(0, image.height(), 2)
               if image.pixelColor(x, y) != image.pixelColor(0, 0))
    assert dark > 20  # something is drawn: the digits


def test_the_line_an_error_names_is_the_line_shown_with_that_number(window, panel):
    type_script(panel, "a = 1\nb = 2\nproject.nothing_like_this()\n")
    panel.run_button.click()
    assert "line 3" in panel.status.text()
    assert panel.editor.textCursor().blockNumber() + 1 == 3  # number 3 in the gutter


# ---- the one-line box

def test_a_line_typed_in_the_box_runs_on_enter_and_shows_what_it_gave(window, panel):
    panel.line_input.setText("project.add_shape('box', name='a')")
    QTest.keyClick(panel.line_input, Qt.Key_Return)
    assert [m.name for m in window.project.models] == ["a"]
    assert "<Model 'a'>" in panel.note.text()
    assert panel.line_input.text() == ""


def test_a_bad_line_says_why_and_stays_in_the_box_to_fix(window, panel):
    panel.line_input.setText("project.find(kind='x')")
    QTest.keyClick(panel.line_input, Qt.Key_Return)
    assert "kind" in panel.status.text()
    assert panel.line_input.text() == "project.find(kind='x')"


def test_up_and_down_walk_back_through_the_lines_run(window, panel):
    for text in ("1 + 1", "2 + 2"):
        panel.line_input.setText(text)
        QTest.keyClick(panel.line_input, Qt.Key_Return)
    QTest.keyClick(panel.line_input, Qt.Key_Up)
    assert panel.line_input.text() == "2 + 2"
    QTest.keyClick(panel.line_input, Qt.Key_Up)
    assert panel.line_input.text() == "1 + 1"
    QTest.keyClick(panel.line_input, Qt.Key_Down)
    assert panel.line_input.text() == "2 + 2"
    QTest.keyClick(panel.line_input, Qt.Key_Down)
    assert panel.line_input.text() == ""


def test_a_line_run_does_not_touch_the_editor_or_leave_the_tool(window, panel):
    panel.editor.setPlainText("# mine")
    panel.line_input.setText("project.add_shape('box')")
    QTest.keyClick(panel.line_input, Qt.Key_Return)
    assert panel.editor.toPlainText() == "# mine" and window.tool_title() == "Script"


def test_enter_in_the_line_box_does_not_also_run_the_editor(window, panel):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication

    event = QKeyEvent(QEvent.ShortcutOverride, Qt.Key_Return, Qt.NoModifier)
    QApplication.sendEvent(panel.line_input, event)
    assert event.isAccepted()


def test_the_help_text_scrolls_so_the_close_button_stays_in_view(window, panel):
    from PySide6.QtWidgets import QScrollArea

    area = panel.help_detail.parent()
    while area is not None and not isinstance(area, QScrollArea):
        area = area.parent()
    assert area is panel.help_scroll
    panel.help_tree.setCurrentItem(panel.help_tree.topLevelItem(0))
    assert "project" in panel.help_detail.text()


def test_enter_in_the_filter_stays_in_the_filter(window, panel):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication

    event = QKeyEvent(QEvent.ShortcutOverride, Qt.Key_Return, Qt.NoModifier)
    QApplication.sendEvent(panel.help_filter, event)
    assert event.isAccepted()
    panel.help_filter.setText("project")
    QTest.keyClick(panel.help_filter, Qt.Key_Return)
    assert window.project.models == [] and window.project.can_undo() is False


def test_what_a_line_prints_is_shown_and_variables_live_on_between_lines(window, panel):
    panel.line_input.setText("foo = project.add_shape('box', name='a')")
    QTest.keyClick(panel.line_input, Qt.Key_Return)
    panel.line_input.setText("print(foo.name)")
    QTest.keyClick(panel.line_input, Qt.Key_Return)
    assert "a" in panel.note.text() and "Error" not in panel.status.text() and panel.status.text() == ""


def test_variables_from_the_editor_run_can_be_asked_about_afterwards(window, panel):
    type_script(panel, "middle = project.add_plane('x', 0, name='cut')")
    panel.run_button.click()
    panel.line_input.setText("print(middle.name)")
    QTest.keyClick(panel.line_input, Qt.Key_Return)
    assert "cut" in panel.note.text()


def test_calls_end_in_brackets_and_data_does_not(window, panel):
    assert leaf(panel, "fillet").text(0) == "fillet()"
    assert leaf(panel, "triangle_count").text(0) == "triangle_count"
    assert leaf(panel, "selection").text(0) == "selection"  # project.selection is data
    assert leaf(panel, "triangle_count").font(0).italic() and not leaf(panel, "fillet").font(0).italic()
    assert "function" in leaf(panel, "fillet").toolTip(0) and "data" in leaf(panel, "size").toolTip(0)


def test_the_output_box_is_a_framed_panel_with_a_scroll_bar_you_can_see(window, panel):
    from PySide6.QtCore import Qt as _Qt

    window.show()
    assert panel.note.frameShape() != panel.note.Shape.NoFrame
    assert panel.note.verticalScrollBarPolicy() == _Qt.ScrollBarAlwaysOn
    assert panel.note.isVisible() and panel.note.height() >= 60
    assert panel.output_label.text() == "Output"


def test_the_scripting_guide_is_in_the_help_menu_and_opens_a_formatted_page(window):
    menus = {a.text(): a for a in window.menuBar().actions()}
    help_actions = [a.text() for a in menus["Help"].menu().actions()]
    assert "Scripting" in help_actions
    dialog = window.show_scripting_help()
    assert dialog.isVisible() and window.show_scripting_help() is dialog
    text = dialog.browser.toPlainText()
    assert "project" in text and "on=" in text and "Names" in text
    assert dialog.browser.document().toMarkdown().count("#") >= 3  # headings, so it is formatted
    for topic in ("Saving, importing and exporting scripts", "inside the project file", "The objects a script works with",
                  "project.face_selection", "Finding out what a call does", "anywhere in a call's help"):
        assert topic in text, topic


def test_stop_ends_a_script_from_the_editor_and_says_so(window, panel):
    from PySide6.QtCore import QTimer

    from meshmaster import background
    window.project.add_shape("box", name="kept")
    type_script(panel, "project.add_shape('sphere')\nwhile True:\n    pass\n")
    QTimer.singleShot(300, background.stop)
    panel.run()
    assert "stopped" in panel.status.text()
    assert [m.name for m in window.project.models] == ["kept"]
    assert panel.run_button.isEnabled()
