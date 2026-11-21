"""Ticket 39: the Text tool on the rail, its right panel, its preview, and Add > Text."""
import pytest
from PySide6.QtWidgets import QApplication

from meshmaster import fonts
from meshmaster.app import MainWindow
from meshmaster.project import Project
from meshmaster.tools import TOOLS


@pytest.fixture
def text_window(qapp):
    project = Project.new()
    window = MainWindow(project)
    window.show()
    window.choose_tool("add_text")
    QApplication.processEvents()
    yield window, project
    window.close()


def test_text_is_a_tool_on_the_rail_after_add_shape(qapp):
    names = [t.name for t in TOOLS]
    assert names.index("add_text") == names.index("add_shape") + 1


def test_the_add_menu_has_text_and_opens_the_tool(text_window):
    window, project = text_window
    window.choose_tool("select")
    window.add_text_action.trigger()
    assert window.tool_title() == "Add text"


def test_the_font_list_has_the_bundled_fonts_and_lato_first(text_window):
    window, _ = text_window
    panel = window.text_panel
    items = [panel.font.itemText(i) for i in range(panel.font.count())]
    assert items[:len(fonts.names())] == fonts.names()
    assert panel.font.currentText() == "Lato"


def test_add_makes_the_text_with_the_values_typed(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.text.setText("Hi")
    panel.size.setText("12")
    panel.thickness.setText("3")
    panel.font.setCurrentText("Lora Bold")
    panel.add()
    model = project.models[0]
    assert model.name == "Text 1"
    assert model.size[1] == pytest.approx(12, abs=1)
    assert model.size[2] == pytest.approx(3)


def test_the_button_is_disabled_without_text(text_window):
    window, _ = text_window
    panel = window.text_panel
    panel.text.setText("")
    panel.settle()
    assert not panel.add_button.isEnabled()
    panel.text.setText("A")
    panel.settle()
    assert panel.add_button.isEnabled()


def test_the_preview_shows_the_letters_and_goes_when_added(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.text.setText("Hello")
    panel.settle()
    QApplication.processEvents()
    assert window.viewport.array_preview_count() == 2
    panel.add()
    QApplication.processEvents()
    assert window.viewport.array_preview_count() == 0


def test_bad_values_show_a_message_and_no_preview(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.size.setText("0")
    panel.settle()
    QApplication.processEvents()
    assert "size" in panel.info.text().lower()
    assert window.viewport.array_preview_count() == 0
    panel.add()
    assert project.models == []
    assert "size" in panel.status.text().lower()


def test_a_font_file_can_be_used(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.set_font_file(str(fonts.path_of("Lora Bold")))
    assert panel.font.currentText().startswith("Lora-Bold")
    panel.add()
    assert project.models and project.models[0].volume > 0


def test_a_bad_character_shows_the_reason(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.font.setCurrentText("Nothing You Could Do")
    panel.text.setText("50%")
    panel.settle()
    assert "could not be made" in panel.info.text()
