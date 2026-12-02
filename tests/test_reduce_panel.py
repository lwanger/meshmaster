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


def test_reduce_is_a_tool_on_the_rail_after_split(qapp):
    names = [t.name for t in TOOLS]
    assert "reduce" in names and names.index("reduce") == names.index("split") + 1


def test_the_panel_shows_the_triangles_now_and_after(reduce_window):
    window, project, ball = reduce_window
    assert window.reduce_panel.info.text().startswith("Now 960 triangles, after 480. Surface moves up to")


def test_switching_to_a_count_updates_the_preview_and_the_count(reduce_window):
    window, project, ball = reduce_window
    panel = window.reduce_panel
    panel.mode.setCurrentIndex(1)
    panel.count_edit.setText("200")
    panel.settle()
    QApplication.processEvents()
    assert panel.info.text().startswith("Now 960 triangles, after 200. Surface moves up to")
    assert window.viewport.array_preview_count() == 2  # the see-through shape and its edges


def test_a_count_that_would_not_reduce_shows_why_and_no_preview(reduce_window):
    window, project, ball = reduce_window
    panel = window.reduce_panel
    panel.mode.setCurrentIndex(1)
    panel.count_edit.setText("5000")
    panel.settle()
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


def test_the_info_line_says_how_far_the_surface_moves_and_how_the_volume_changes(reduce_window):
    window, project, ball = reduce_window
    text = window.reduce_panel.info.text()
    assert "Surface moves up to" in text and "Volume" in text


def test_the_limit_field_is_off_until_its_box_is_checked(reduce_window):
    window, project, ball = reduce_window
    panel = window.reduce_panel
    assert not panel.max_move.isEnabled()
    panel.limit.setChecked(True)
    assert panel.max_move.isEnabled() and panel.max_move.text() != ""


def test_a_limit_the_reduction_passes_hides_nothing_and_applies(reduce_window):
    window, project, ball = reduce_window
    panel = window.reduce_panel
    panel.limit.setChecked(True)
    panel.max_move.setText("5")
    panel.settle()
    QApplication.processEvents()
    assert window.viewport.array_preview_count() == 2
    panel.apply()
    assert project.polygon_count(ball) == 480


def test_typing_waits_for_a_pause_before_working_out_the_reduction(reduce_window, monkeypatch):
    window, project, ball = reduce_window
    panel = window.reduce_panel
    calls = []
    monkeypatch.setattr(panel, "reduced_meshes", lambda: calls.append(1) or [])
    panel.mode.setCurrentIndex(1)
    calls.clear()
    for text in ("2", "20", "200"):
        panel.count_edit.setText(text)
    assert calls == []  # nothing worked out while keys were still coming
    assert "stop typing" in panel.info.text()
    panel.settle()
    assert calls  # worked out once the user settled


def test_enter_or_tab_settles_at_once(reduce_window):
    window, project, ball = reduce_window
    panel = window.reduce_panel
    panel.mode.setCurrentIndex(1)
    panel.count_edit.setText("200")
    panel.count_edit.editingFinished.emit()
    assert panel.info.text().startswith("Now 960 triangles, after 200.")


def test_a_pause_in_typing_settles_by_itself(reduce_window):
    from PySide6.QtTest import QTest
    window, project, ball = reduce_window
    panel = window.reduce_panel
    panel._pause.setInterval(20)
    panel.mode.setCurrentIndex(1)
    panel.count_edit.setText("200")
    QTest.qWait(150)
    assert panel.info.text().startswith("Now 960 triangles, after 200.")


def test_pressing_reduce_while_the_pause_is_pending_uses_the_typed_value(reduce_window):
    window, project, ball = reduce_window
    panel = window.reduce_panel
    panel.mode.setCurrentIndex(1)
    panel.count_edit.setText("200")
    panel.apply()
    assert project.polygon_count(ball) == 200
    assert not panel._pause.isActive()
