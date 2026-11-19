"""The pivot for Rotate and Scale: the middle of the selection, the origin, or a point picked in the view.
Picking ignores the pick filter: a corner near the pointer, else the middle of the face under it; a plane gives
its origin; Ctrl-click a model for its middle. A new selection puts the pivot back to the middle."""
import numpy as np
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from meshmaster.gizmo import Gizmo
from meshmaster.pivot import Pivot
from meshmaster.project import Project
from tests.test_gizmo import FakeView


# ---- the project turns and scales about any point

def box_at(project, x):
    box = project.add_shape("box")  # 1 x 1 x 1, z from 0 to 1
    project.select([box])
    project.translate(x=x)
    return box


def test_rotate_about_a_point():
    project = Project.new()
    box = box_at(project, 3)  # middle at (3, 0, 0.5)
    project.rotate("z", 90, about=(0, 0, 0))
    middle = (box.mesh.vertices.min(axis=0) + box.mesh.vertices.max(axis=0)) / 2
    assert np.allclose(middle, [0, 3, 0.5])


def test_scale_about_a_point():
    project = Project.new()
    box = box_at(project, 3)
    project.scale(factor=2, about=(0, 0, 0))
    assert np.allclose(box.mesh.vertices.min(axis=0), [5, -1, 0])
    assert np.allclose(box.mesh.vertices.max(axis=0), [7, 1, 2])


def test_without_a_point_they_turn_and_scale_about_the_middle_as_before():
    project = Project.new()
    box = box_at(project, 3)
    project.rotate("z", 90)
    middle = (box.mesh.vertices.min(axis=0) + box.mesh.vertices.max(axis=0)) / 2
    assert np.allclose(middle, [3, 0, 0.5])


# ---- the pivot itself

def test_the_pivot_starts_at_the_middle_and_gives_its_point():
    project = Project.new()
    box_at(project, 3)
    pivot = Pivot()
    assert pivot.kind == "middle" and pivot.text() == "Middle of the selection"
    assert np.allclose(pivot.point(project), [3, 0, 0.5])
    pivot.set_origin()
    assert np.allclose(pivot.point(project), [0, 0, 0]) and pivot.text() == "The origin (0, 0, 0)"
    pivot.set_picked((1, 2, 3), "Corner of Box 1")
    assert np.allclose(pivot.point(project), [1, 2, 3])
    assert pivot.text() == "Corner of Box 1 (1.00, 2.00, 3.00)"
    pivot.reset()
    assert pivot.kind == "middle"


def test_choosing_picked_before_picking_waits_for_a_click():
    pivot = Pivot()
    pivot.wait_for_pick()
    assert pivot.kind == "picked" and pivot.waiting
    assert pivot.text().startswith("Click in the view")
    pivot.set_picked((0, 0, 0), "Origin of Plane 1")
    assert not pivot.waiting


# ---- the handles turn about the pivot

def test_the_handles_sit_on_the_pivot_and_a_turn_goes_about_it():
    project = Project.new()
    box_at(project, 3)
    pivot = Pivot()
    pivot.set_origin()
    gizmo = Gizmo(project, FakeView(), pivot=pivot)
    gizmo.set_mode("rotate")
    gizmo.tap("z")
    z_ring = next(h for h in gizmo.handles() if h.name == "Z").polyline
    assert np.allclose(((z_ring.min(axis=0) + z_ring.max(axis=0)) / 2)[:2], [0, 0], atol=1e-6)
    assert any(h.kind == "pivot" for h in gizmo.handles())  # a small ring marks it
    view = FakeView()
    gizmo.begin(*view.to_display(z_ring[0]))
    gizmo.move(*view.to_display(z_ring[12]))  # a quarter turn
    assert np.allclose(gizmo.matrix @ [3, 0, 0.5, 1], [0, 3, 0.5, 1], atol=1e-6)


def test_moving_ignores_the_pivot():
    project = Project.new()
    box_at(project, 3)
    pivot = Pivot()
    pivot.set_origin()
    gizmo = Gizmo(project, FakeView(), pivot=pivot)
    center = next(h for h in gizmo.handles() if h.name == "free").polyline[0]
    assert np.allclose(center, [3, 0, 0.5])
    assert not any(h.kind == "pivot" for h in gizmo.handles())


# ---- in the window

@pytest.fixture
def shown(make_window):
    project = Project.new()
    box = project.add_shape("box")
    plane = project.add_plane("z", 2.0)
    project.select([box])
    window = make_window(project)
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()
    window.viewport.standard_view("top")
    window.choose_tool("rotate")
    window.refresh()
    return window, project, box, plane


def click(viewport, point, modifiers=Qt.NoModifier, nudge=(0, 0)):
    x, y = viewport.to_display(np.asarray(point, dtype=float))
    QTest.mouseClick(viewport, Qt.LeftButton, modifiers, QPoint(round(x + nudge[0]), round(y + nudge[1])))


def test_the_rotate_and_scale_pages_offer_the_three_choices(shown):
    window, *_ = shown
    panel = window.transform_panel
    assert [b.text() for b in panel.pivot_buttons.values()] == ["Middle", "Origin", "Picked point"]
    assert panel.pivot_buttons["middle"].isVisible()
    window.choose_tool("scale")
    assert panel.pivot_buttons["middle"].isVisible()
    window.choose_tool("move")
    assert not panel.pivot_buttons["middle"].isVisible()


def test_a_typed_turn_goes_about_the_origin_when_chosen(shown):
    window, project, box, plane = shown
    project.select([box])
    project.translate(x=3)
    window.refresh()
    panel = window.transform_panel
    panel.pivot_buttons["origin"].click()
    panel.rotate_axis.setCurrentText("Z")
    panel.rotate_degrees.setText("90")
    window.apply_tool()
    middle = (box.mesh.vertices.min(axis=0) + box.mesh.vertices.max(axis=0)) / 2
    assert np.allclose(middle, [0, 3, 0.5])


def test_picking_a_corner_ignores_the_pick_filter_and_does_not_change_the_selection(shown):
    window, project, box, plane = shown
    project.set_appearance(plane, visible=False)
    window.refresh()
    window.viewport.set_pick_filter("planes")  # would pick nothing on the box
    window.transform_panel.pivot_buttons["picked"].click()
    assert "Click in the view" in window.transform_panel.pivot_label.text()
    click(window.viewport, (0.5, 0.5, 1), nudge=(-5, 5))
    assert window.transform_panel.pivot_label.text() == f"Corner of {box.name} (0.50, 0.50, 1.00)"
    assert np.allclose(window.pivot.point(project), [0.5, 0.5, 1])
    assert project.selection == [box]


def test_picking_a_face_gives_its_middle_and_a_plane_its_origin(shown):
    window, project, box, plane = shown
    window.transform_panel.pivot_buttons["picked"].click()
    click(window.viewport, (0.1, 0.1, 2))  # the plane is in front of the box
    assert window.transform_panel.pivot_label.text().startswith(f"Origin of {plane.base}")
    project.set_appearance(plane, visible=False)
    window.refresh()
    window.transform_panel.pivot_buttons["picked"].click()
    click(window.viewport, (0.1, 0.1, 1))
    assert window.transform_panel.pivot_label.text() == f"Middle of a face of {box.name} (0.00, 0.00, 1.00)"


def test_ctrl_click_on_a_model_gives_its_middle(shown):
    window, project, box, plane = shown
    project.set_appearance(plane, visible=False)
    window.refresh()
    window.transform_panel.pivot_buttons["picked"].click()
    click(window.viewport, (0.1, 0.1, 1), Qt.ControlModifier)
    assert window.transform_panel.pivot_label.text() == f"Middle of {box.name} (0.00, 0.00, 0.50)"


def test_a_new_selection_puts_the_pivot_back_to_the_middle(shown):
    window, project, box, plane = shown
    window.transform_panel.pivot_buttons["origin"].click()
    assert window.pivot.kind == "origin"
    project.select([])
    project.select([box])
    QApplication.processEvents()
    assert window.pivot.kind == "middle"
    assert window.transform_panel.pivot_buttons["middle"].isChecked()
