import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project
from meshmaster.viewport import DEFAULT_COLOR, SELECTED_COLOR


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp):
    project = Project.new()
    project.add_shape("box")
    project.add_shape("sphere")
    project.add_shape("teapot")
    win = MainWindow(project)
    yield win
    win.close()


def test_the_viewport_draws_every_visible_model(window):
    assert window.viewport.drawn_model_count() == 3

    window.project.hide(window.project.models[1])
    window.refresh()

    assert window.viewport.drawn_model_count() == 2


def test_selected_models_are_drawn_in_the_selection_colour(window):
    window.project.select([window.project.models[0]])
    window.refresh()

    assert window.viewport.colour_of(window.project.models[0]) == SELECTED_COLOR
    assert window.viewport.colour_of(window.project.models[1]) == DEFAULT_COLOR


def test_the_top_view_looks_down_the_z_axis(window):
    window.view_top_action.trigger()

    assert np.allclose(window.viewport.view_direction(), [0, 0, 1], atol=1e-6)


def test_the_front_view_looks_along_the_y_axis(window):
    window.view_front_action.trigger()

    assert np.allclose(window.viewport.view_direction(), [0, -1, 0], atol=1e-6)


def test_the_view_actions_have_letter_shortcuts(window):
    shortcuts = dict(window.keyboard_shortcuts())

    assert shortcuts["Top view"] == "T"
    assert shortcuts["Front view"] == "F"
    assert shortcuts["Right view"] == "R"


def test_the_viewport_has_lights_so_shapes_are_shaded(window):
    assert window.viewport.light_count() >= 2


def test_each_drawn_model_has_normals_for_shading(window):
    for model in window.project.models:
        assert window.viewport.is_shaded(model)


def test_right_drag_pans_and_left_drag_rotates(window):
    style = window.viewport.interaction_style()
    rest = style.GetState()

    style.OnRightButtonDown()
    pan = style.GetState()
    assert pan != rest
    style.OnRightButtonUp()
    assert style.GetState() == rest

    style.OnLeftButtonDown()
    rotate = style.GetState()
    assert rotate not in (rest, pan)
    style.OnLeftButtonUp()
    assert style.GetState() == rest


def test_the_wheel_zooms(window):
    import vtk

    style = window.viewport.interaction_style()
    before = window.viewport.camera.GetDistance()

    style.OnMouseWheelForward()

    assert window.viewport.camera.GetDistance() < before


def test_refreshing_the_window_keeps_the_mouse_style(window):
    window.refresh()

    assert window.viewport.iren.interactor.GetInteractorStyle() is window.viewport.interaction_style()
