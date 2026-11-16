"""The handles: arrows with heads, squares for the planes, locks by tapping X, Y or Z, and a readout during a
drag. Seen through the test_gizmo FakeView, which looks straight down: (x, y, z) shows at (100 + 10x, 100 - 10y)."""
import numpy as np
import pytest

from meshmaster.gizmo import Gizmo
from meshmaster.project import Project
from meshmaster.status import UNIT_SHORT
from tests.test_gizmo import FakeView


@pytest.fixture
def setup():
    project = Project.new()
    box = project.add_shape("box")  # 1 x 1 x 1, from z = 0 to 1, middle at (0, 0, 0.5)
    project.select([box])
    gizmo = Gizmo(project, FakeView())
    return project, box, gizmo


def screen(point):
    return FakeView().to_display(np.asarray(point, dtype=float))


def drag(gizmo, start, end):
    gizmo.begin(*start)
    gizmo.move(*end)


def test_move_has_three_arrows_a_center_and_a_square_for_each_plane(setup):
    _, _, gizmo = setup
    handles = gizmo.handles()
    assert [h.name for h in handles] == ["X", "Y", "Z", "free", "YZ", "XZ", "XY"]
    assert [h.kind for h in handles] == ["arrow"] * 3 + ["center"] + ["square"] * 3
    assert [h.constraint for h in handles[4:]] == [("plane", 0), ("plane", 1), ("plane", 2)]
    square = handles[6].polyline
    assert np.allclose(square[:, 2], 0.5)  # the XY square lies in the plane through the middle
    assert np.allclose(square[0], square[-1])  # closed


def test_rotate_has_rings_and_no_squares(setup):
    _, _, gizmo = setup
    gizmo.set_mode("rotate")
    assert [h.kind for h in gizmo.handles()] == ["ring"] * 4


def test_scale_has_arms_a_center_and_squares(setup):
    _, _, gizmo = setup
    gizmo.set_mode("scale")
    assert [h.kind for h in gizmo.handles()] == ["arm"] * 3 + ["center"] + ["square"] * 3


def test_a_press_inside_a_square_grabs_it_and_slides_in_that_plane(setup):
    project, box, gizmo = setup
    square = gizmo.handles()[6]
    inside = screen(square.polyline[:4].mean(axis=0))
    assert gizmo.hit(*inside).name == "XY"
    drag(gizmo, inside, (inside[0] + 20, inside[1] - 10))  # 2 along x, 1 along y
    assert np.allclose(gizmo.matrix[:3, 3], [2, 1, 0])


def test_tapping_a_letter_locks_the_axis_then_its_plane_then_releases(setup):
    _, _, gizmo = setup
    assert gizmo.lock is None and gizmo.lock_text() == ""
    gizmo.tap("x")
    assert gizmo.lock == ("axis", 0) and gizmo.lock_text() == "Locked to X"
    gizmo.tap("x")
    assert gizmo.lock == ("plane", 0) and gizmo.lock_text() == "Locked to the YZ plane"
    gizmo.tap("x")
    assert gizmo.lock is None
    gizmo.tap("x")
    gizmo.tap("y")  # another letter locks to that axis straight away
    assert gizmo.lock == ("axis", 1)


def test_in_rotate_a_tap_locks_the_turn_and_a_second_releases_it(setup):
    _, _, gizmo = setup
    gizmo.set_mode("rotate")
    gizmo.tap("z")
    assert gizmo.lock == ("axis", 2) and gizmo.lock_text() == "Turning about Z"
    gizmo.tap("z")
    assert gizmo.lock is None


def test_a_lock_overrides_the_handle_that_was_grabbed(setup):
    _, _, gizmo = setup
    gizmo.tap("x")
    center = screen(gizmo.handles()[3].polyline[0])
    drag(gizmo, center, (center[0] + 20, center[1] - 50))
    assert np.allclose(gizmo.matrix[:3, 3], [2, 0, 0])


def test_changing_mode_releases_the_lock(setup):
    _, _, gizmo = setup
    gizmo.tap("x")
    gizmo.set_mode("scale")
    assert gizmo.lock is None


def test_the_readout_gives_the_distance_along_the_axis_in_its_color(setup):
    project, _, gizmo = setup
    unit = UNIT_SHORT[project.unit]
    tip = screen(gizmo.handles()[0].polyline[-1])
    assert gizmo.readout() is None
    drag(gizmo, tip, (tip[0] + 25, tip[1]))
    text, color = gizmo.readout()
    assert text == f"ΔX 2.50 {unit}"
    assert color == gizmo.handles()[0].color


def test_a_free_move_reads_all_three_distances(setup):
    project, _, gizmo = setup
    unit = UNIT_SHORT[project.unit]
    center = screen(gizmo.handles()[3].polyline[0])
    drag(gizmo, center, (center[0] + 20, center[1] - 10))
    assert gizmo.readout()[0] == f"Δ 2.00, 1.00, 0.00 {unit}"


def test_a_turn_reads_its_angle_and_axis(setup):
    _, _, gizmo = setup
    gizmo.set_mode("rotate")
    z_ring = gizmo.handles()[2].polyline
    start = screen(z_ring[0])
    # A quarter turn counterclockwise, seen from above.
    end = screen(np.array([0.0, 0.0, 0.5]) + np.cross([0, 0, 1], z_ring[0] - [0, 0, 0.5]))
    drag(gizmo, start, end)
    assert gizmo.readout()[0] == "90.0° about Z"


def test_a_turn_draws_the_swept_slice(setup):
    _, _, gizmo = setup
    gizmo.set_mode("rotate")
    assert gizmo.sweep() is None
    z_ring = gizmo.handles()[2].polyline
    drag(gizmo, screen(z_ring[0]), screen(z_ring[12]))  # a quarter of the way round the ring
    fan = gizmo.sweep()
    assert np.allclose(fan[0], [0, 0, 0.5])  # it starts at the middle
    assert len(fan) > 3


def test_a_stretch_reads_the_new_size_and_the_factor(setup):
    project, _, gizmo = setup
    unit = UNIT_SHORT[project.unit]
    gizmo.set_mode("scale")
    tip = screen(gizmo.handles()[0].polyline[-1])
    drag(gizmo, tip, (tip[0] + 2.5, tip[1]))  # out by 0.25: the half-width 0.5 becomes 0.75
    assert gizmo.readout()[0] == f"X 1.50 {unit} (×1.50)"


def test_a_uniform_scale_reads_the_factor_and_the_new_size(setup):
    project, _, gizmo = setup
    unit = UNIT_SHORT[project.unit]
    gizmo.set_mode("scale")
    center = screen(gizmo.handles()[3].polyline[0])
    corner = np.linalg.norm([0.5, 0.5, 0.5])  # a free scale moves the corner by the distance dragged
    drag(gizmo, center, (center[0] + 10 * corner, center[1]))
    assert gizmo.readout()[0] == f"×2.00 (2.00 × 2.00 × 2.00 {unit})"


def test_the_handle_under_the_pointer_lights_up(setup):
    _, _, gizmo = setup
    tip = screen(gizmo.handles()[1].polyline[-1])
    assert gizmo.hover(*tip) is True  # something changed, so the view redraws
    assert [h.name for h in gizmo.handles() if h.hot] == ["Y"]
    assert gizmo.hover(*tip) is False  # nothing changed
    gizmo.hover(0, 0)
    assert not any(h.hot for h in gizmo.handles())


# ---- in the window

@pytest.fixture
def shown(make_window):
    from PySide6.QtWidgets import QApplication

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


def test_tapping_x_in_the_view_shows_the_lock_in_the_corner(shown):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    window, _, _ = shown
    viewport = window.viewport
    QTest.keyClick(viewport, Qt.Key_X)
    assert viewport.lock_label.text() == "Locked to X" and not viewport.lock_label.isHidden()
    QTest.keyClick(viewport, Qt.Key_X)
    assert viewport.lock_label.text() == "Locked to the YZ plane"
    QTest.keyClick(viewport, Qt.Key_X)
    assert viewport.lock_label.isHidden()


def test_choosing_another_tool_releases_the_lock(shown):
    window, _, _ = shown
    window.gizmo.tap("x")
    window.choose_tool("rotate")
    assert window.gizmo.lock is None
    assert window.viewport.lock_label.isHidden()


def test_a_drag_shows_its_readout_by_the_pointer_until_release(shown):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    window, project, _ = shown
    viewport = window.viewport
    tip = window.gizmo.handles()[0].polyline[-1]
    x, y = (round(v) for v in viewport.to_display(tip))
    QTest.mousePress(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(x, y))
    QTest.mouseMove(viewport, QPoint(x + 30, y))
    assert not viewport.readout_label.isHidden()
    assert viewport.readout_label.text().startswith("ΔX ")
    QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(x + 30, y))
    assert viewport.readout_label.isHidden()


def test_each_measurement_line_is_labeled_with_its_length(make_window):
    project = Project.new()
    a = project.add_shape("box")
    b = project.add_shape("box")
    project.select([b])
    project.translate(x=3)
    project.select([])
    project.select_face(a, 0)
    project.select_face(b, 0, add=True)
    window = make_window(project)
    measurement = project.measurement()
    unit = UNIT_SHORT[project.unit]
    assert window.viewport.measure_label_texts() == [f"{d.value:.2f} {unit}" for d in measurement.distances]


def test_the_whole_arrow_head_can_be_grabbed(setup):
    """The head is drawn on the end of the line that grabbing measures, so a press anywhere on it holds."""
    from meshmaster.viewport import _handle_shapes

    _, _, gizmo = setup
    for handle in gizmo.handles()[:3]:
        base, tip = handle.polyline[0], handle.polyline[-1]
        _line, (head, _filled) = _handle_shapes(handle)
        along = (np.asarray(head.points) - base) @ (tip - base) / np.dot(tip - base, tip - base)
        assert along.min() > 0.7 and along.max() <= 1.0 + 1e-6, handle.name  # VTK keeps float32 points
        if handle.name == "Z":
            continue  # this view looks straight down Z: that arrow points at the camera
        middle_of_head = base + (along.min() + along.max()) / 2 * (tip - base)
        assert gizmo.hit(*screen(middle_of_head)).name == handle.name


def test_each_arrow_head_can_be_grabbed_in_the_window(shown):
    window, _, _ = shown
    window.reset_view_action.trigger()  # fit everything, as after opening
    viewport = window.viewport
    for handle in window.gizmo.handles()[:3]:
        base, tip = handle.polyline[0], handle.polyline[-1]
        on_head = base + 0.91 * (tip - base)
        assert window.gizmo.hit(*viewport.to_display(on_head)).name == handle.name
