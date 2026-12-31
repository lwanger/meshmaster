"""One tool at a time: the rail beside the view, and the right panel showing only the active tool."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from meshmaster.project import Project
from meshmaster.tools import TOOLS

NAMES = [tool.name for tool in TOOLS]


@pytest.fixture
def window(make_window):
    project = Project.new()
    project.add_shape("box")
    project.add_shape("sphere")
    project.select([])
    return make_window(project)


def test_the_rail_offers_every_tool_in_order():
    assert NAMES == ["select", "move", "rotate", "scale", "add_shape", "add_plane", "add_text", "boolean", "mirror",
                     "array", "split_face", "push_pull", "reshape", "chamfer", "split", "reduce", "decrease", "measure",
                     "script"]


def test_the_rail_is_in_groups_with_the_assistant_after_add_text(window):
    from meshmaster.tools import RAIL_GROUPS
    assert RAIL_GROUPS == (("select", "move", "rotate", "scale"),
                           ("add_shape", "add_plane", "add_text", "assistant"),
                           ("boolean", "mirror", "array"),
                           ("split_face", "push_pull", "chamfer", "reshape"),
                           ("split", "reduce", "decrease", "measure", "script"))
    layout = window.tool_rail.layout()
    kinds = []
    for i in range(layout.count()):
        widget = layout.itemAt(i).widget()
        if widget is not None:
            kinds.append("line" if widget.height() == 1 and not widget.accessibleName() else widget.accessibleName())
    assert kinds.count("line") == 4
    assert kinds.index("Add text") + 1 == kinds.index("Ask an assistant: type what you want changed")


def test_the_assistant_button_opens_the_panel_and_is_not_a_tool(window):
    assert window.agent_dock.isHidden()
    window.tool_rail.assistant_button.click()
    assert not window.agent_dock.isHidden()
    assert window.active_tool() == "select"  # the tool stays as it was
    assert not window.tool_rail.assistant_button.isCheckable()


def test_the_window_starts_with_the_select_tool(window):
    assert window.active_tool() == "select"
    assert window.tool_rail.checked() == "select"


def test_choosing_a_tool_shows_its_panel_and_no_other(window):
    for name in NAMES:
        window.choose_tool(name)
        assert window.active_tool() == name
        assert window.tool_rail.checked() == name
        assert window.tool_stack.currentWidget() is window.tool_page(name)
        assert window.tool_title() == next(t.label for t in TOOLS if t.name == name)


def test_clicking_a_rail_button_chooses_its_tool(window):
    window.tool_rail.button("array").click()
    assert window.active_tool() == "array"


def test_letters_choose_tools_and_escape_goes_back_to_select(window):
    expected = {"G": "move", "R": "rotate", "S": "scale", "M": "measure", "V": "select", "Esc": "select"}
    for key, name in expected.items():
        window.choose_tool("array")
        action = window.tool_key_actions[key]
        assert action.shortcut().toString() == key
        action.trigger()
        assert window.active_tool() == name, key


def test_the_handles_belong_to_the_move_rotate_and_scale_tools(window):
    window.project.select([window.project.models[0]])
    window.choose_tool("select")
    assert window.gizmo.handles() == []
    for name in ("move", "rotate", "scale"):
        window.choose_tool(name)
        assert window.gizmo.mode == name
        assert window.gizmo.handles()
    window.choose_tool("boolean")
    assert window.gizmo.handles() == []


def test_each_transform_tool_shows_only_its_own_fields(window):
    panel = window.transform_panel
    window.choose_tool("move")
    window.show()
    assert all(edit.isVisible() for edit in panel.move_fields)
    assert not panel.rotate_degrees.isVisible() and not panel.scale_factor.isVisible()
    window.choose_tool("rotate")
    assert panel.rotate_degrees.isVisible() and not panel.move_fields[0].isVisible()
    window.choose_tool("scale")
    assert panel.scale_factor.isVisible() and not panel.rotate_degrees.isVisible()


def test_every_tool_page_has_cancel_and_one_button_named_for_its_job(window):
    window.show()
    for name in NAMES:
        window.choose_tool(name)
        primary = window.tool_primary(name)
        if name in ("select", "measure", "script"):
            assert primary is None
        else:
            assert primary.isVisible() and primary.text()
        assert window.tool_cancel_button().isVisible() == (name != "select")


def test_cancel_goes_back_to_the_select_tool(window):
    window.choose_tool("mirror")
    window.tool_cancel_button().click()
    assert window.active_tool() == "select"


def test_enter_runs_the_active_tool(window):
    box = window.project.models[0]
    window.project.select([box])
    window.choose_tool("move")
    window.transform_panel.move_fields[0].setText("3")
    before = box.mesh.vertices[:, 0].min()
    window.apply_tool()
    assert box.mesh.vertices[:, 0].min() == pytest.approx(before + 3)


def test_enter_does_nothing_when_the_tool_cannot_run(window):
    window.project.select([])
    window.choose_tool("boolean")
    window.apply_tool()  # needs two models: nothing happens, nothing breaks
    assert len(window.project.models) == 2


def test_add_shape_and_add_plane_are_separate_tools(window):
    assert "Plane" not in [window.shape_panel.kind.itemText(i) for i in range(window.shape_panel.kind.count())]
    window.choose_tool("add_plane")
    window.plane_panel.fields["offset"].setText("2")
    window.apply_tool()
    assert len(window.project.planes) == 1


def test_the_measure_tool_shows_the_readings(window):
    window.choose_tool("measure")
    assert "Click two faces or planes" in window.measure_panel.text()


def test_the_standard_views_are_on_the_number_keys(window):
    keys = {name: action.shortcut().toString() for name, action in window.view_actions.items()}
    assert keys == {"front": "1", "right": "2", "top": "3", "back": "Ctrl+1", "left": "Ctrl+2",
                    "bottom": "Ctrl+3"}


def test_typing_a_letter_in_a_number_field_does_not_switch_tools(window):
    window.show()
    window.activateWindow()
    window.choose_tool("move")
    field = window.transform_panel.move_fields[0]
    field.setFocus()
    QTest.keyClick(field, Qt.Key_S)
    assert window.active_tool() == "move"


def test_a_short_window_with_the_assistant_open_scrolls_the_rail(window, qapp):
    window.show()
    window.show_assistant()
    window.resize(1280, 550)
    qapp.processEvents()
    assert window.height() == 550  # the rail's full height does not hold the window open
    rail = window.tool_rail_scroll
    assert rail.verticalScrollBar().maximum() > 0
    assert rail.viewport().width() >= window.tool_rail.minimumSizeHint().width()  # the bar covers no button


def test_choosing_a_tool_scrolls_its_button_into_view(window, qapp):
    window.show()
    window.show_assistant()
    window.resize(1280, 550)
    qapp.processEvents()
    for name in ("script", "select"):
        window.choose_tool(name)
        button = window.tool_rail.button(name)
        assert not button.visibleRegion().isEmpty()
        assert button.visibleRegion().boundingRect() == button.rect()


def test_a_tall_window_shows_the_whole_rail_without_a_scroll_bar(window, qapp):
    window.show()
    window.resize(1280, 900)
    qapp.processEvents()
    assert window.tool_rail_scroll.verticalScrollBar().maximum() == 0
    assert window.tool_rail_scroll.width() == window.tool_rail.minimumSizeHint().width()
