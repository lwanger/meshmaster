import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.gizmo import Gizmo, move_vector, rotate_angle, scale_factors
from meshmaster.project import Project

VIEW = np.array([0.0, 0.0, -1.0])  # looking straight down
CENTER = np.zeros(3)


def ray(x, y, z=10.0):
    """A ray from above, straight down, through the point (x, y)."""
    return (np.array([x, y, z], dtype=float), np.array([0.0, 0.0, -1.0]))


def sideways(y, z, x=-4.0):
    """A ray along +x through the point (y, z) on the x = -4 side."""
    return (np.array([x, y, z], dtype=float), np.array([1.0, 0.0, 0.0]))


class FakeView:
    """Looks straight down: a point (x, y, z) shows at screen (100 + 10x, 100 - 10y)."""

    def to_display(self, point):
        return (100 + 10 * point[0], 100 - 10 * point[1])

    def ray(self, x, y):
        return ray((x - 100) / 10, (100 - y) / 10)

    def view_direction(self):
        return VIEW


# The drag maths. Each case has an answer worked out by hand.

def test_moving_along_an_axis_follows_the_mouse_along_that_axis():
    v = move_vector(("axis", 0), CENTER, VIEW, ray(0, 0), ray(2, 5))
    assert np.allclose(v, [2, 0, 0])


def test_a_free_move_slides_in_the_plane_facing_the_view():
    v = move_vector(("free",), CENTER, VIEW, ray(0, 0), ray(2, 1))
    assert np.allclose(v, [2, 1, 0])


def test_shift_with_an_axis_moves_in_the_plane_perpendicular_to_it():
    v = move_vector(("plane", 0), CENTER, VIEW, sideways(1, 0), sideways(2, 3))
    assert np.allclose(v, [0, 1, 3])  # the plane x = 0 is hit at (0, 1, 0), then at (0, 2, 3)


def test_rotating_about_z_by_a_quarter_turn_is_ninety_degrees_counterclockwise():
    axis, degrees = rotate_angle(("axis", 2), CENTER, VIEW, ray(1, 0), ray(0, 1))
    assert np.allclose(axis, [0, 0, 1])
    assert degrees == pytest.approx(90.0)


HALF = np.array([1.0, 1.0, 1.0])  # the selection reaches 1 unit each way from its middle


def test_scaling_along_an_axis_grows_that_side_by_the_distance_dragged():
    factors = scale_factors(("axis", 0), CENTER, VIEW, ray(2, 0), ray(4, 0), HALF)
    assert np.allclose(factors, [3, 1, 1])  # dragged out by 2: the half size goes from 1 to 3


def test_a_free_scale_is_uniform():
    factors = scale_factors(("free",), CENTER, VIEW, ray(1, 0), ray(2, 0), HALF)
    expected = (np.sqrt(3) + 1) / np.sqrt(3)  # the corner is sqrt(3) away; dragged out by 1
    assert np.allclose(factors, [expected] * 3)


def test_shift_with_an_axis_scales_in_the_plane_perpendicular_to_it():
    factors = scale_factors(("plane", 0), CENTER, VIEW, sideways(1, 0), sideways(2, 0), HALF)
    expected = (np.sqrt(2) + 1) / np.sqrt(2)  # the corner in the YZ plane is sqrt(2) away; dragged out by 1
    assert np.allclose(factors, [1, expected, expected])


def test_a_scale_that_would_flip_the_shape_is_held_at_a_small_positive_factor():
    factors = scale_factors(("axis", 0), CENTER, VIEW, ray(2, 0), ray(-1, 0), HALF)
    assert np.all(factors > 0)


def test_a_flattened_shape_scales_back_out_with_an_ordinary_drag():
    thin = np.array([1.0, 1.0, 0.005])
    side = (np.array([-4.0, 0.0, 0.2]), np.array([1.0, 0.0, 0.0]))  # passes the Z axis at height 0.2
    higher = (np.array([-4.0, 0.0, 0.7]), np.array([1.0, 0.0, 0.0]))
    factors = scale_factors(("axis", 2), CENTER, VIEW, side, higher, thin)
    assert factors[2] == pytest.approx(101.0)  # half size 0.005 grows by 0.5 to 0.505


# A drag changes nothing until it is released; then it is one undo step.

def grabbed_x_arrow():
    project = Project.new()
    box = project.add_shape("box")
    project.select_items([box])
    view = FakeView()
    gizmo = Gizmo(project, view)
    x, y = view.to_display(gizmo.handles()[0].polyline[-1])
    assert gizmo.begin(x, y)
    return project, box, gizmo, x, y


def test_a_drag_changes_no_geometry_until_release_and_is_then_one_undo_step():
    project, box, gizmo, x, y = grabbed_x_arrow()
    mesh, steps = box.mesh, len(project._undo)

    for pixels in (10, 20, 30):
        gizmo.move(x + pixels, y)

    assert box.mesh is mesh and len(project._undo) == steps
    assert np.allclose(gizmo.matrix[:3, 3], [3, 0, 0])  # 30 pixels is 3 units: the drag so far, as a matrix
    gizmo.end()
    assert box.mesh.vertices[:, 0].min() == pytest.approx(2.5)
    assert len(project._undo) == steps + 1
    project.undo()
    assert box.mesh.vertices[:, 0].min() == pytest.approx(-0.5)


def test_each_step_of_a_drag_starts_from_where_the_drag_began():
    project, box, gizmo, x, y = grabbed_x_arrow()
    gizmo.move(x + 30, y)
    gizmo.move(x + 10, y)
    gizmo.end()
    assert box.mesh.vertices[:, 0].min() == pytest.approx(0.5)  # 1 from the start, not 4


def test_a_drag_that_did_not_move_leaves_no_undo_step():
    project, box, gizmo, x, y = grabbed_x_arrow()
    mesh, steps = box.mesh, len(project._undo)
    gizmo.end()
    assert box.mesh is mesh and len(project._undo) == steps


def test_the_handles_follow_a_move_while_it_is_dragged():
    project, box, gizmo, x, y = grabbed_x_arrow()
    before = gizmo.handles()[3].polyline[0]  # the center handle
    gizmo.move(x + 30, y)
    assert np.allclose(gizmo.handles()[3].polyline[0] - before, [3, 0, 0])


# The controls on screen.

def test_the_move_handles_are_the_three_axes_and_a_center():
    project = Project.new()
    box = project.add_shape("box")
    project.select_items([box])
    gizmo = Gizmo(project, FakeView())
    names = [h.name for h in gizmo.handles()]
    assert names == ["X", "Y", "Z", "free"]


def test_grabbing_an_arrow_tip_moves_the_selection_along_that_axis_and_undoes_in_one_step():
    project = Project.new()
    box = project.add_shape("box")
    project.select_items([box])
    view = FakeView()
    gizmo = Gizmo(project, view)
    tip = gizmo.handles()[0].polyline[-1]
    x, y = view.to_display(tip)

    assert gizmo.begin(x, y)
    gizmo.move(x + 30, y)  # 30 pixels is 3 units at this scale
    gizmo.end()

    assert box.mesh.vertices[:, 0].min() == pytest.approx(2.5)
    assert box.mesh.vertices[:, 1].min() == pytest.approx(-0.5)
    project.undo()
    assert box.mesh.vertices[:, 0].min() == pytest.approx(-0.5)


def test_holding_x_while_dragging_the_center_constrains_the_move_to_x():
    project = Project.new()
    box = project.add_shape("box")
    project.select_items([box])
    view = FakeView()
    gizmo = Gizmo(project, view)
    x, y = view.to_display(gizmo.handles()[3].polyline[0])

    assert gizmo.begin(x, y)
    gizmo.move(x + 20, y + 20, letter="x")  # a free drag would be (2, 2, 0); X keeps (2, 0, 0)
    gizmo.end()

    assert box.mesh.vertices[:, 0].min() == pytest.approx(1.5)
    assert box.mesh.vertices[:, 1].min() == pytest.approx(-0.5)


def test_scale_is_not_offered_when_planes_are_selected():
    project = Project.new()
    box = project.add_shape("box")
    plane = project.add_plane_at([0, 0, 0], [0, 0, 1])
    project.select_items([box], [plane])
    gizmo = Gizmo(project, FakeView())
    gizmo.set_mode("scale")
    assert not gizmo.available()
    gizmo.set_mode("move")
    assert gizmo.available()


def test_the_transform_tools_switch_the_gizmo_mode(monkeypatch):
    QApplication.instance() or QApplication([])
    project = Project.new()
    box = project.add_shape("box")
    project.select_items([box])
    window = MainWindow(project)
    try:
        window.choose_tool("scale")
        assert window.viewport.gizmo.mode == "scale"
        window.choose_tool("rotate")
        assert window.viewport.gizmo.mode == "rotate"
        window.choose_tool("select")
        assert window.viewport.gizmo.mode is None
    finally:
        window.close()


# The view's own screen maths, and a real drag through the window.

@pytest.fixture
def shown_window():
    QApplication.instance() or QApplication([])
    project = Project.new()
    box = project.add_shape("box")
    project.select_items([box])
    window = MainWindow(project)
    window.choose_tool("move")
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()
    window.refresh()
    yield window, project, box
    window.close()


def test_the_view_maps_its_focus_to_the_middle_and_rays_back_to_their_pixel(shown_window):
    window, project, box = shown_window
    viewport = window.viewport
    focus = np.array(viewport.renderer.GetActiveCamera().GetFocalPoint())
    x, y = viewport.to_display(focus)
    assert x == pytest.approx(viewport.width() / 2, abs=0.5)
    assert y == pytest.approx(viewport.height() / 2, abs=0.5)

    origin, direction = viewport.ray(120, 300)
    back = viewport.to_display(origin + 2.0 * direction)
    assert back[0] == pytest.approx(120, abs=0.5)
    assert back[1] == pytest.approx(300, abs=0.5)


def test_dragging_the_x_arrow_with_the_mouse_moves_the_box_along_x_and_the_arrow_follows(shown_window):
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    window, project, box = shown_window
    viewport = window.viewport
    before = box.mesh.vertices.copy()
    tip = window.gizmo.handles()[0].polyline[-1]
    x, y = viewport.to_display(tip)
    # Drag along the arrow's own direction on screen, so the pointer stays on the axis.
    along = np.subtract(viewport.to_display(tip + np.array([0.2, 0, 0])), (x, y))
    along = along / np.linalg.norm(along)
    end = (x + 60 * along[0], y + 60 * along[1])

    QTest.mousePress(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(round(x), round(y)))
    QTest.mouseMove(viewport, QPoint(round(end[0]), round(end[1])))
    QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(round(end[0]), round(end[1])))

    moved = box.mesh.vertices - before
    assert np.allclose(moved[:, 1:], 0, atol=1e-9)  # only along X
    assert moved[0, 0] > 0 and np.allclose(moved[:, 0], moved[0, 0])
    new_tip = window.gizmo.handles()[0].polyline[-1]
    assert np.allclose(viewport.to_display(new_tip), end, atol=2.0)  # the tip is under the pointer
    project.undo()
    assert np.allclose(box.mesh.vertices, before)


def test_a_shift_click_on_a_handle_still_picks_the_face_under_it(shown_window):
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest

    window, project, box = shown_window
    viewport = window.viewport
    x, y = viewport.to_display(window.gizmo.handles()[3].polyline[0])  # the center handle

    QTest.mouseClick(viewport, Qt.LeftButton, Qt.ShiftModifier, QPoint(round(x), round(y)))

    assert not viewport._gizmo_drag
    assert len(project.face_selection) == 1


def test_a_lone_plane_gets_handles_sized_from_the_scene_not_dots():
    project = Project.new()
    project.add_shape("box", size=(4, 4, 4))
    plane = project.add_plane_at([0, 0, 1], [0, 0, 1])
    project.select_items([], [plane])
    gizmo = Gizmo(project, FakeView())
    arrow = gizmo.handles()[0].polyline
    assert np.linalg.norm(arrow[-1] - arrow[0]) > 0.5


def test_a_lone_plane_in_an_empty_scene_still_gets_usable_handles():
    project = Project.new()
    plane = project.add_plane_at([0, 0, 1], [0, 0, 1])
    project.select_items([], [plane])
    arrow = Gizmo(project, FakeView()).handles()[0].polyline
    assert np.linalg.norm(arrow[-1] - arrow[0]) == pytest.approx(1.0)


def test_the_gizmo_says_what_a_held_key_does():
    project = Project.new()
    box = project.add_shape("box")
    project.select_items([box])
    gizmo = Gizmo(project, FakeView())
    assert gizmo.constraint_text("x", False) == "Along X"
    assert gizmo.constraint_text("x", True) == "In the YZ plane"
    gizmo.set_mode("rotate")
    assert gizmo.constraint_text("z", False) == "About Z"
    assert gizmo.constraint_text("z", True) == "About Z"
    gizmo.set_mode("scale")
    assert gizmo.constraint_text("y", False) == "Along Y"
    assert gizmo.constraint_text("y", True) == "In the XZ plane"


def test_the_view_shows_a_key_hint_and_the_active_constraint_while_dragging(shown_window):
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtCore import QEvent
    from PySide6.QtTest import QTest

    window, project, box = shown_window
    viewport = window.viewport
    assert "Hold X, Y or Z" in viewport.mode_hint.text()

    x, y = viewport.to_display(window.gizmo.handles()[3].polyline[0])
    QTest.mousePress(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(round(x), round(y)))
    QTest.keyPress(viewport, Qt.Key_X)
    QTest.mouseMove(viewport, QPoint(round(x) + 20, round(y) + 5))
    assert viewport.mode_hint.text() == "Along X"
    QTest.keyRelease(viewport, Qt.Key_X)
    QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(round(x) + 20, round(y) + 5))
    assert "Hold X, Y or Z" in viewport.mode_hint.text()
