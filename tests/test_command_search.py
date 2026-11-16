from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent

from meshmaster.command_search import CommandSearch
from meshmaster.project import Project


def make(make_window):
    project = Project.new()
    project.add_shape("box")
    project.select([])
    return make_window(project)


def names(popup):
    return [name for name, _ in popup.rows()]


def test_the_popup_lists_enabled_actions_with_text_once_each_with_shortcuts(make_window):
    window = make(make_window)
    popup = CommandSearch(window)
    listed = names(popup)
    assert len(listed) == len(set(listed))
    assert "Undo" in listed and "Group" in listed and "Plane..." in listed and "Move" in listed
    assert "Center on the origin" not in listed  # disabled
    assert "" not in listed
    assert dict(popup.rows())["Fit everything"] == "Home"


def test_typing_filters_in_any_word_order_ignoring_case(make_window):
    window = make(make_window)
    popup = CommandSearch(window)
    popup.edit.setText("SELECTION hide")
    assert names(popup) == ["Hide selection"]
    popup.edit.setText("zzzz")
    assert names(popup) == []


def test_enter_runs_the_first_match_and_closes(make_window):
    window = make(make_window)
    popup = window.open_command_search()
    popup.edit.setText("measure")
    popup.edit.returnPressed.emit()
    assert window.active_tool() == "measure"
    assert not popup.isVisible()


def test_a_click_runs_the_chosen_command(make_window):
    window = make(make_window)
    popup = CommandSearch(window)
    popup.edit.setText("rotate")
    popup.list.itemClicked.emit(popup.list.item(0))
    assert window.active_tool() == "rotate"


def test_escape_closes_the_popup_and_ctrl_k_opens_it(make_window):
    window = make(make_window)
    assert window.command_search_action.shortcut().toString() == "Ctrl+K"
    window.command_search_action.trigger()
    popup = window._command_search
    assert popup.isVisible()
    popup.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
    assert not popup.isVisible()


def test_find_a_command_is_in_the_help_menu(make_window):
    window = make(make_window)
    help_menu = next(a for a in window.menuBar().actions() if a.text() == "Help").menu()
    assert window.command_search_action in help_menu.actions()
