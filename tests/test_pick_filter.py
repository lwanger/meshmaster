"""The pick filter over the 3D view: what a click picks. Any is today's behavior; the others narrow it."""
import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from meshmaster.project import Project


@pytest.fixture
def scene(make_window):
    """A 1 x 1 x 1 box standing on z = 0, a plane above it at z = 2, seen from the top."""
    project = Project.new()
    box = project.add_shape("box")
    plane = project.add_plane("z", 2.0)
    project.select([])
    window = make_window(project)
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()
    window.viewport.standard_view("top")
    window.refresh()
    return window, project, box, plane


def click(viewport, point, modifiers=Qt.NoModifier, nudge=(0, 0)):
    """Click on a point in the scene, optionally a few pixels away from where it shows."""
    x, y = viewport.to_display(np.asarray(point, dtype=float))
    QTest.mouseClick(viewport, Qt.LeftButton, modifiers, QPoint(round(x + nudge[0]), round(y + nudge[1])))


def test_the_filter_offers_five_choices_and_starts_at_any(scene):
    window, *_ = scene
    viewport = window.viewport
    assert viewport.pick_filter_names() == ["any", "models", "faces", "vertices", "planes"]
    assert viewport.pick_filter == "any"
    viewport.filter_button("vertices").click()
    assert viewport.pick_filter == "vertices"
    assert viewport.filter_button("vertices").isChecked()


def test_tab_in_the_view_steps_through_the_filters(scene):
    window, *_ = scene
    viewport = window.viewport
    viewport.setFocus()
    QTest.keyClick(viewport, Qt.Key_Tab)
    assert viewport.pick_filter == "models"
    QTest.keyClick(viewport, Qt.Key_Backtab, Qt.ShiftModifier)
    QTest.keyClick(viewport, Qt.Key_Backtab, Qt.ShiftModifier)
    assert viewport.pick_filter == "planes"  # steps round


def test_any_picks_what_is_in_front_and_models_looks_past_planes(scene):
    window, project, box, plane = scene
    click(window.viewport, (0, 0, 1))
    assert project.plane_selection == [plane] and project.selection == []
    window.viewport.set_pick_filter("models")
    click(window.viewport, (0, 0, 1))
    assert project.selection == [box] and project.plane_selection == []


def test_planes_picks_only_planes(scene):
    window, project, box, plane = scene
    window.viewport.set_pick_filter("planes")
    click(window.viewport, (0, 0, 2))
    assert project.plane_selection == [plane]
    project.set_appearance(plane, visible=False)
    window.refresh()
    click(window.viewport, (0, 0, 1))  # only the box is there: nothing is picked, and the click clears
    assert project.plane_selection == [] and project.selection == []


def test_faces_picks_a_flat_face_with_a_plain_click(scene):
    window, project, box, plane = scene
    project.set_appearance(plane, visible=False)
    window.refresh()
    window.viewport.set_pick_filter("faces")
    click(window.viewport, (0, 0, 1))
    assert len(project.face_selection) == 1
    model, triangles = project.face_selection[0]
    assert model is box and len(triangles) == 2  # the whole top of the box
    assert project.selection == []


def test_vertices_picks_the_nearest_corner_and_ctrl_adds(scene):
    window, project, box, plane = scene
    project.set_appearance(plane, visible=False)
    window.refresh()
    window.viewport.set_pick_filter("vertices")
    click(window.viewport, (0.5, 0.5, 1), nudge=(-5, 5))  # just inside the corner
    corners = box.mesh.vertices
    [vertex] = project.vertex_selection
    assert vertex.model is box
    assert np.allclose(corners[vertex.index], (0.5, 0.5, 1))
    click(window.viewport, (-0.5, 0.5, 1), Qt.ControlModifier, nudge=(5, 5))
    assert len(project.vertex_selection) == 2
    assert window.viewport.vertex_marker_count() == 2


def test_a_click_far_from_any_corner_picks_no_vertex(scene):
    window, project, box, plane = scene
    project.set_appearance(plane, visible=False)
    window.refresh()
    window.viewport.set_pick_filter("vertices")
    click(window.viewport, (0, 0, 1))  # the middle of the top face: every corner is far away
    assert project.vertex_selection == []


def test_a_dot_shows_on_the_corner_under_the_pointer_before_the_click(scene):
    window, project, box, plane = scene
    project.set_appearance(plane, visible=False)
    window.refresh()
    viewport = window.viewport
    viewport.set_pick_filter("vertices")
    x, y = viewport.to_display(np.array([0.5, -0.5, 1.0]))
    # A move event sent straight to the view: QTest.mouseMove sends none if the pointer is already there.
    here = QPointF(x - 5, y - 5)
    QApplication.sendEvent(viewport, QMouseEvent(QEvent.MouseMove, here, here, Qt.NoButton, Qt.NoButton,
                                                 Qt.NoModifier))
    for _ in range(100):  # the dot comes once the pointer pauses
        if viewport.hover_vertex()[0] is not None:
            break
        QTest.qWait(20)
    model, index = viewport.hover_vertex()
    assert model is box and np.allclose(box.mesh.vertices[index], (0.5, -0.5, 1))
    viewport.set_pick_filter("any")
    assert viewport.hover_vertex() == (None, None)


def test_shift_click_still_picks_a_face_in_any(scene):
    window, project, box, plane = scene
    project.set_appearance(plane, visible=False)
    window.refresh()
    click(window.viewport, (0, 0, 1), Qt.ShiftModifier)
    assert len(project.face_selection) == 1
