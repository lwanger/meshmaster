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


def test_planes_are_named_in_the_order_they_are_added():
    project = Project.new()
    first = project.add_plane("x", 0.0)
    second = project.add_plane("y", 2.5)

    assert [first.name, second.name] == ["Plane 1 (YZ at x = 0.00)", "Plane 2 (XZ at y = 2.50)"]


def test_a_plane_describes_its_axis_and_offset():
    project = Project.new()

    assert project.add_plane("z", -1.25).describe() == "XY at z = -1.25"
    assert project.add_plane("y", 2.0).describe() == "XZ at y = 2.00"
    assert project.add_plane("x", 0.0).describe() == "YZ at x = 0.00"


def test_the_viewport_draws_one_square_for_each_plane(window):
    window.project.add_plane("x", 0.0)
    window.project.add_plane("z", 1.0)
    window.refresh()

    assert window.viewport.drawn_plane_count() == 2


def test_the_model_list_shows_each_plane_after_the_models(window):
    window.project.add_plane("y", 1.5)
    window.refresh()

    assert window.plane_list_texts() == ["Plane 1 (XZ at y = 1.50)"]


def test_the_plane_action_adds_a_plane_from_one_dialog_with_its_label_and_offset(window, monkeypatch):
    monkeypatch.setattr(window, "_ask_plane", lambda: ("XZ", 1.5))

    window.add_plane_action.trigger()

    assert [(p.axis, p.offset) for p in window.project.planes] == [("y", 1.5)]
    assert window.plane_list_texts() == ["Plane 1 (XZ at y = 1.50)"]


def test_cancelling_the_add_plane_dialog_adds_nothing(window, monkeypatch):
    monkeypatch.setattr(window, "_ask_plane", lambda: None)

    window.add_plane_action.trigger()

    assert window.project.planes == []


def test_planes_are_saved_with_their_names(tmp_path):
    project = Project.new()
    project.add_plane("x", 0.5)
    project.add_plane("x", 2.0)
    path = tmp_path / "named.meshmaster"
    project.save(path)

    reopened = Project.open(path)

    assert [p.name for p in reopened.planes] == ["Plane 1 (YZ at x = 0.50)", "Plane 2 (YZ at x = 2.00)"]
