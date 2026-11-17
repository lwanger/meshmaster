"""Snapping: hold Ctrl while dragging a handle to move, turn or scale in steps.
Seen through the test_gizmo FakeView, which looks straight down: (x, y, z) shows at (100 + 10x, 100 - 10y)."""
import numpy as np
import pytest

from meshmaster import settings
from meshmaster.gizmo import Gizmo
from meshmaster.project import Project
from meshmaster.status import UNIT_SHORT
from tests.test_gizmo import FakeView


@pytest.fixture
def setup():
    settings.update(snap_move=1.0, snap_degrees=15.0, snap_scale=0.1)
    project = Project.new()
    box = project.add_shape("box")  # 1 x 1 x 1, from z = 0 to 1, middle at (0, 0, 0.5)
    project.select([box])
    return project, box, Gizmo(project, FakeView())


def screen(point):
    return FakeView().to_display(np.asarray(point, dtype=float))


def grab(gizmo, name):
    handle = next(h for h in gizmo.handles() if h.name == name)
    point = screen(handle.polyline[-1] if len(handle.polyline) > 1 else handle.polyline[0])
    assert gizmo.begin(*point)
    return point


def test_the_snap_steps_are_settings_with_sensible_defaults():
    defaults = settings.Settings()
    assert (defaults.snap_move, defaults.snap_degrees, defaults.snap_scale) == (1.0, 15.0, 0.1)


def test_ctrl_snaps_a_move_along_an_axis_to_whole_steps(setup):
    _, _, gizmo = setup
    x, y = grab(gizmo, "X")
    gizmo.move(x + 23.7, y, snap=True)  # 2.37 along X
    assert np.allclose(gizmo.matrix[:3, 3], [2, 0, 0])
    gizmo.move(x + 23.7, y)  # without Ctrl it follows the pointer
    assert np.allclose(gizmo.matrix[:3, 3], [2.37, 0, 0])


def test_ctrl_snaps_each_part_of_a_free_move(setup):
    _, _, gizmo = setup
    x, y = grab(gizmo, "free")
    gizmo.move(x + 16, y - 24, snap=True)  # 1.6 along X, 2.4 along Y
    assert np.allclose(gizmo.matrix[:3, 3], [2, 2, 0])


def test_ctrl_snaps_a_turn_to_the_angle_step(setup):
    _, _, gizmo = setup
    gizmo.set_mode("rotate")
    gizmo.tap("z")
    ring = next(h for h in gizmo.handles() if h.name == "Z").polyline
    gizmo.begin(*screen(ring[0]))
    gizmo.move(*screen(ring[5]), snap=True)  # 5 of 48 steps round: 37.5 degrees
    assert gizmo.readout()[0] == "30.0° about Z"


def test_ctrl_snaps_a_scale_factor(setup):
    project, _, gizmo = setup
    gizmo.set_mode("scale")
    x, y = grab(gizmo, "X")
    gizmo.move(x + 1.85, y, snap=True)  # out by 0.185: factor 1.37
    unit = UNIT_SHORT[project.unit]
    assert gizmo.readout()[0] == f"X 1.40 {unit} (×1.40)"


def test_a_cancelled_drag_changes_nothing(setup):
    project, box, gizmo = setup
    before = box.mesh.vertices.copy()
    x, y = grab(gizmo, "X")
    gizmo.move(x + 30, y)
    gizmo.cancel()
    assert not gizmo.dragging
    assert np.allclose(box.mesh.vertices, before)
    project.undo()  # the only step to undo is adding the box
    assert project.models == []


# ---- in the window

@pytest.fixture
def shown(make_window):
    from PySide6.QtWidgets import QApplication

    settings.update(snap_move=1.0)
    project = Project.new()
    box = project.add_shape("box")
    project.select([box])
    window = make_window(project)
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()
    window.choose_tool("move")
    window.refresh()
    return window, project, box


def press_on_x_tip(window):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    viewport = window.viewport
    tip = next(h for h in window.gizmo.handles() if h.name == "X").polyline[-1]
    x, y = (round(v) for v in viewport.to_display(tip))
    QTest.mousePress(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(x, y))
    QTest.mouseMove(viewport, QPoint(x + 15, y))
    return x, y


def test_escape_cancels_a_drag_and_keeps_the_tool(shown):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    window, project, box = shown
    viewport = window.viewport
    before = box.mesh.vertices.copy()
    x, y = press_on_x_tip(window)
    QTest.keyClick(viewport, Qt.Key_Escape)
    assert not window.gizmo.dragging
    assert window.active_tool() == "move"  # Esc in a drag cancels the drag, not the tool
    QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(x + 15, y))
    assert np.allclose(box.mesh.vertices, before)


def test_numbers_typed_during_a_drag_are_not_taken_by_it(shown):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    window, project, box = shown
    viewport = window.viewport
    x, y = press_on_x_tip(window)
    QTest.keyClicks(viewport, "5")
    assert not hasattr(window.gizmo, "type_text")
    QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(x + 15, y))
    assert box.mesh.vertices[:, 0].min() != pytest.approx(-0.5 + 5)


def test_preferences_edit_the_snap_steps(qapp):
    from meshmaster.preferences_dialog import PreferencesDialog

    dialog = PreferencesDialog()
    dialog.snap_move_spin.setValue(0.5)
    dialog.snap_degrees_spin.setValue(5)
    dialog.snap_scale_spin.setValue(0.25)
    dialog.save()
    current = settings.get()
    assert (current.snap_move, current.snap_degrees, current.snap_scale) == (0.5, 5.0, 0.25)


def drawn_handles_bounds(viewport):
    """The space the handles are drawn in, as the view has them now."""
    corners = []
    for actor in viewport.drawn_handle_actors():
        bounds = actor.GetBounds()
        corners += [bounds[0::2], bounds[1::2]]
    corners = np.array(corners)
    return corners.min(axis=0), corners.max(axis=0)


def test_after_escape_the_handles_are_drawn_back_where_they_started(shown):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    window, _, _ = shown
    viewport = window.viewport
    start = drawn_handles_bounds(viewport)
    x, y = press_on_x_tip(window)
    QTest.mouseMove(viewport, QPoint(x + 80, y))
    assert not np.allclose(drawn_handles_bounds(viewport)[0], start[0])  # they follow the drag
    QTest.keyClick(viewport, Qt.Key_Escape)
    assert np.allclose(drawn_handles_bounds(viewport)[0], start[0])
    assert np.allclose(drawn_handles_bounds(viewport)[1], start[1])
