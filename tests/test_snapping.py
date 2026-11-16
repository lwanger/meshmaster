"""Snapping (hold Ctrl while dragging a handle) and typed drags (start a drag, then type the number).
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


def test_typing_during_a_drag_sets_the_distance_exactly(setup):
    project, box, gizmo = setup
    unit = UNIT_SHORT[project.unit]
    x, y = grab(gizmo, "X")
    gizmo.move(x + 7, y)
    for character in "2.5":
        gizmo.type_text(character)
    assert np.allclose(gizmo.matrix[:3, 3], [2.5, 0, 0])
    gizmo.move(x + 40, y)  # the pointer no longer decides
    assert np.allclose(gizmo.matrix[:3, 3], [2.5, 0, 0])
    assert gizmo.readout()[0] == f"ΔX 2.50 {unit}, typed"
    before = box.mesh.vertices[:, 0].min()
    gizmo.end()
    assert box.mesh.vertices[:, 0].min() == pytest.approx(before + 2.5)


def test_backspace_takes_back_a_typed_character_and_an_empty_number_follows_the_pointer_again(setup):
    _, _, gizmo = setup
    x, y = grab(gizmo, "X")
    gizmo.move(x + 10, y)
    gizmo.type_text("-")
    gizmo.type_text("3")
    assert np.allclose(gizmo.matrix[:3, 3], [-3, 0, 0])
    gizmo.erase()
    gizmo.erase()
    assert gizmo.typed() == ""
    assert np.allclose(gizmo.matrix[:3, 3], [1, 0, 0])


def test_typing_a_turn_and_a_stretch(setup):
    project, _, gizmo = setup
    unit = UNIT_SHORT[project.unit]
    gizmo.set_mode("rotate")
    gizmo.tap("z")
    ring = next(h for h in gizmo.handles() if h.name == "Z").polyline
    gizmo.begin(*screen(ring[0]))
    gizmo.move(*screen(ring[2]))
    for character in "90":
        gizmo.type_text(character)
    assert gizmo.readout()[0] == "90.0° about Z, typed"
    gizmo.end()
    gizmo.set_mode("scale")
    x, y = grab(gizmo, "X")
    gizmo.move(x + 1, y)
    gizmo.type_text("2")
    assert gizmo.readout()[0] == f"X 2.00 {unit} (×2.00), typed"


def test_a_free_move_cannot_be_typed_and_says_how(setup):
    _, _, gizmo = setup
    x, y = grab(gizmo, "free")
    gizmo.move(x + 10, y)
    gizmo.type_text("5")
    assert np.allclose(gizmo.matrix[:3, 3], [1, 0, 0])
    assert "Tap X, Y or Z" in gizmo.readout()[0]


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


def test_digits_typed_in_a_drag_go_to_the_drag_not_the_view_keys(shown):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    window, _, box = shown
    viewport = window.viewport
    camera = viewport.renderer.GetActiveCamera().GetPosition()
    before = box.mesh.vertices[:, 0].min()
    x, y = press_on_x_tip(window)
    QTest.keyClicks(viewport, "1.5")
    assert viewport.renderer.GetActiveCamera().GetPosition() == camera  # 1 did not turn to the front view
    QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(x + 15, y))
    assert box.mesh.vertices[:, 0].min() == pytest.approx(before + 1.5)


def test_enter_finishes_a_typed_drag_and_escape_cancels_one(shown):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    window, project, box = shown
    viewport = window.viewport
    before = box.mesh.vertices[:, 0].min()
    x, y = press_on_x_tip(window)
    QTest.keyClicks(viewport, "2")
    QTest.keyClick(viewport, Qt.Key_Return)
    assert not window.gizmo.dragging
    assert box.mesh.vertices[:, 0].min() == pytest.approx(before + 2)
    QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(x + 15, y))
    assert box.mesh.vertices[:, 0].min() == pytest.approx(before + 2)  # the release adds nothing

    x, y = press_on_x_tip(window)
    QTest.keyClick(viewport, Qt.Key_Escape)
    assert not window.gizmo.dragging
    assert window.active_tool() == "move"  # Esc in a drag cancels the drag, not the tool
    QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(x + 15, y))
    assert box.mesh.vertices[:, 0].min() == pytest.approx(before + 2)


def test_preferences_edit_the_snap_steps(qapp):
    from meshmaster.preferences_dialog import PreferencesDialog

    dialog = PreferencesDialog()
    dialog.snap_move_spin.setValue(0.5)
    dialog.snap_degrees_spin.setValue(5)
    dialog.snap_scale_spin.setValue(0.25)
    dialog.save()
    current = settings.get()
    assert (current.snap_move, current.snap_degrees, current.snap_scale) == (0.5, 5.0, 0.25)
