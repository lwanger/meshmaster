"""Ticket 45: the Reduce tool on the rail, its right panel, and its preview."""
import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project
from meshmaster.tools import TOOLS


@pytest.fixture
def reduce_window(qapp):
    project = Project.new()
    ball = project.add_shape("sphere", diameter=20, name="Ball")
    project.select(ball)
    window = MainWindow(project)
    window.show()
    window.choose_tool("reduce")
    QApplication.processEvents()
    yield window, project, ball
    window.close()


def test_reduce_is_a_tool_on_the_rail_after_array(qapp):
    names = [t.name for t in TOOLS]
    assert "reduce" in names and names.index("reduce") == names.index("array") + 1


def test_the_panel_shows_the_triangles_now_and_after(reduce_window):
    window, project, ball = reduce_window
    assert window.reduce_panel.info.text() == "Now 960 triangles, after 480."


def test_switching_to_a_count_updates_the_preview_and_the_count(reduce_window):
    window, project, ball = reduce_window
    panel = window.reduce_panel
    panel.mode.setCurrentIndex(1)
    panel.count_edit.setText("200")
    QApplication.processEvents()
    assert panel.info.text() == "Now 960 triangles, after 200."
    assert window.viewport.array_preview_count() == 2  # the see-through shape and its edges


def test_a_count_that_would_not_reduce_shows_why_and_no_preview(reduce_window):
    window, project, ball = reduce_window
    panel = window.reduce_panel
    panel.mode.setCurrentIndex(1)
    panel.count_edit.setText("5000")
    QApplication.processEvents()
    assert "not more than" in panel.info.text()
    assert window.viewport.array_preview_count() == 0


def test_apply_reduces_the_models_and_clears_the_preview(reduce_window):
    window, project, ball = reduce_window
    panel = window.reduce_panel
    panel.apply()
    QApplication.processEvents()
    assert project.polygon_count(ball) == 480
    assert window.viewport.array_preview_count() == 0
    assert panel.info.text().startswith("Now 480 triangles")


def test_the_reduce_page_puts_its_button_under_the_title(reduce_window):
    window, project, ball = reduce_window
    page = window.tool_page("reduce")
    assert page.cancel_button.geometry().top() < page.body.geometry().top()  # the buttons sit above the settings
