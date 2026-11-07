import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


@pytest.fixture
def window():
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box")
    win = MainWindow(project)
    yield win
    win.close()


def test_adding_a_plane_outside_the_view_frames_the_shapes_and_the_planes(window, monkeypatch):
    monkeypatch.setattr(window, "_ask_plane", lambda: ("XZ", 10.0))

    window.add_plane_action.trigger()

    assert window.viewport.scene_in_view(window.project.models, window.project.planes)


def test_the_left_panel_is_wide_enough_for_plane_rows(window):
    side = window.splitter.widget(0)

    assert side.minimumWidth() >= 280


def test_adding_a_plane_frames_the_scene_in_a_tall_narrow_window(monkeypatch):
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box")
    win = MainWindow(project)
    win.resize(1280, 1000)
    win.show()
    for _ in range(5):
        QApplication.processEvents()
    monkeypatch.setattr(win, "_ask_plane", lambda: ("XZ", 10.0))
    try:
        win.add_plane_action.trigger()

        assert win.viewport.width() < win.viewport.height()
        assert win.viewport.scene_in_view(win.project.models, win.project.planes)
    finally:
        win.close()
