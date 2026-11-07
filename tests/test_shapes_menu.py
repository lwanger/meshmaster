import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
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


def menu_texts(window, title):
    for action in window.menuBar().actions():
        if action.text() == title:
            return [a.text() for a in action.menu().actions() if a.text()]
    raise AssertionError(f"no {title} menu")


def test_the_add_plane_action_is_in_the_shapes_menu_not_the_edit_menu(window):
    assert "Plane..." in menu_texts(window, "Shapes")
    assert not any("plane" in text.lower() for text in menu_texts(window, "Edit"))


@pytest.mark.parametrize("kind, label", [("box", "Box"), ("sphere", "Sphere"), ("cylinder", "Cylinder"),
                                         ("cone", "Cone"), ("pyramid", "Pyramid"), ("teapot", "Teapot")])
def test_each_shape_in_the_shapes_menu_adds_that_shape(window, kind, label):
    assert label in menu_texts(window, "Shapes")
    before = len(window.project.models)

    window.shape_actions[kind].trigger()

    assert len(window.project.models) == before + 1
    assert window.project.models[-1].name.startswith(label)


def test_a_plane_added_outside_the_view_brings_the_view_to_it(window, monkeypatch):
    far = 50.0
    assert not window.viewport.point_in_view(np.array([far, 0.5, 0.5]))
    monkeypatch.setattr(window, "_ask_plane", lambda: ("YZ", far))

    window.add_plane_action.trigger()

    plane = window.project.planes[-1]
    assert window.viewport.point_in_view(window.viewport.plane_anchor(plane, window.project.models))
