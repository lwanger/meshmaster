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


def mouse(window, kind, button, x, y):
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication

    pos = QPointF(x, y)
    if kind == "press":
        event = QMouseEvent(QEvent.MouseButtonPress, pos, pos, button, button, Qt.NoModifier)
    elif kind == "move":
        event = QMouseEvent(QEvent.MouseMove, pos, pos, Qt.NoButton, button, Qt.NoModifier)
    else:
        event = QMouseEvent(QEvent.MouseButtonRelease, pos, pos, button, Qt.NoButton, Qt.NoModifier)
    QApplication.sendEvent(window.viewport, event)


def test_right_drag_pans_the_view_without_turning_it(window):
    from PySide6.QtCore import Qt

    window.viewport.standard_view("front")
    before = window.viewport.camera_position
    direction_before = window.viewport.view_direction()

    mouse(window, "press", Qt.RightButton, 400, 300)
    mouse(window, "move", Qt.RightButton, 460, 330)
    mouse(window, "move", Qt.RightButton, 520, 360)
    mouse(window, "release", Qt.RightButton, 520, 360)

    after = window.viewport.camera_position
    assert not np.allclose(before[1], after[1])
    assert np.allclose(window.viewport.view_direction(), direction_before, atol=1e-6)


def test_the_wheel_zooms_in_when_scrolled_forward(window):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication

    window.viewport.standard_view("front")
    before = np.linalg.norm(np.subtract(*(np.array(v) for v in window.viewport.camera_position[:2])))

    QApplication.sendEvent(window.viewport, QWheelEvent(
        QPointF(400, 300), QPointF(400, 300), QPoint(0, 0), QPoint(0, 120),
        Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))

    pos, focus, _ = window.viewport.camera_position
    after = np.linalg.norm(np.array(pos) - np.array(focus))
    assert after < before


def test_left_drag_still_uses_the_standard_rotate_style(window):
    import vtk

    style = window.viewport.iren.interactor.GetInteractorStyle()

    assert isinstance(style, vtk.vtkInteractorStyleTrackballCamera)


def test_refreshing_the_window_keeps_the_mouse_style(window):
    window.refresh()

    assert window.viewport.iren.interactor.GetInteractorStyle() is not None


def test_hiding_and_showing_models_does_not_move_the_camera(qapp):
    from meshmaster.__main__ import demo_project

    window = MainWindow(demo_project())
    window.resize(1280, 800)
    window.show()
    QApplication.processEvents()
    before = window.viewport.camera_position

    window.project.hide(window.project.models[0])
    window.refresh()
    hidden = window.viewport.camera_position
    assert np.allclose(before[0], hidden[0])
    assert np.allclose(before[1], hidden[1])

    window.project.show(window.project.models[0])
    window.refresh()
    shown = window.viewport.camera_position
    assert np.allclose(before[0], shown[0])
    assert np.allclose(before[1], shown[1])
    window.close()


def test_the_camera_is_fitted_once_on_first_load_only(window):
    window.resize(1280, 800)
    window.show()
    QApplication.processEvents()
    window.viewport.standard_view("front")
    before = window.viewport.camera_position

    window.project.add_shape("cone")
    window.refresh()

    assert np.allclose(before[0], window.viewport.camera_position[0])


def test_a_model_with_no_triangles_is_skipped_without_error(window):
    import numpy as np
    from meshmaster.project import Model
    from smlibpy import Mesh

    empty = Model(Mesh(np.zeros((0, 3)), np.zeros((0, 3), dtype=int)), name="Empty")
    window.project.models.append(empty)
    window.refresh()

    assert window.viewport.drawn_model_count() == 3


def test_the_viewport_shows_labelled_x_y_z_axes(window):
    assert window.viewport.axis_labels() == ("X", "Y", "Z")
    assert window.viewport.axis_marker_enabled()


def test_the_axes_stay_after_the_scene_is_redrawn(window):
    window.refresh()

    assert window.viewport.axis_marker_enabled()


def test_hiding_every_model_then_showing_one_does_not_move_the_camera(qapp):
    from meshmaster.__main__ import demo_project

    window = MainWindow(demo_project())
    window.resize(1280, 800)
    window.show()
    QApplication.processEvents()
    before = window.viewport.camera_position

    for model in list(window.project.models):
        window.project.hide(model)
    window.refresh()
    window.project.show(window.project.models[0])
    window.refresh()

    after = window.viewport.camera_position
    assert np.allclose(before[0], after[0])
    assert np.allclose(before[1], after[1])
    window.close()


def test_selecting_and_deselecting_models_does_not_move_the_camera(qapp):
    from meshmaster.__main__ import demo_project

    window = MainWindow(demo_project())
    window.resize(1280, 800)
    window.show()
    QApplication.processEvents()
    before = window.viewport.camera_position

    window.project.select([window.project.models[0]])
    window.refresh()
    window.project.select([])
    window.refresh()

    after = window.viewport.camera_position
    assert np.allclose(before[0], after[0])
    assert np.allclose(before[1], after[1])
    window.close()


def test_a_view_key_turns_the_camera_but_keeps_the_pan_and_zoom(window):
    window.viewport.standard_view("front")
    window.viewport.pan_by(80, 40)
    window.viewport.zoom_by(0.5)
    _, focus_before, _ = window.viewport.camera_position
    distance_before = np.linalg.norm(np.subtract(*(np.array(v) for v in window.viewport.camera_position[:2])))

    window.view_top_action.trigger()

    _, focus_after, _ = window.viewport.camera_position
    distance_after = np.linalg.norm(np.subtract(*(np.array(v) for v in window.viewport.camera_position[:2])))
    assert np.allclose(focus_before, focus_after)
    assert np.isclose(distance_before, distance_after)
    assert np.allclose(window.viewport.view_direction(), [0, 0, 1], atol=1e-6)


def test_reset_view_returns_to_the_first_fitted_view(window):
    home = window.viewport.camera_position

    window.viewport.pan_by(120, -60)
    window.viewport.zoom_by(0.3)
    window.view_top_action.trigger()
    window.reset_view_action.trigger()

    after = window.viewport.camera_position
    assert np.allclose(home[0], after[0])
    assert np.allclose(home[1], after[1])
    assert np.allclose(home[2], after[2])


def test_reset_view_has_the_home_key(window):
    assert dict(window.keyboard_shortcuts())["Reset view"] == "Home"
