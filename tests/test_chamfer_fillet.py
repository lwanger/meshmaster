"""Chamfers and fillets: pick edges of a model's solid, then cut them flat or round them. One undo step."""
import numpy as np
import pytest

from meshmaster import faces, solids
from meshmaster.project import Project
from meshmaster.selection import Edge


def box_project():
    project = Project.new()
    box = project.add_shape("box")  # 1 x 1 x 1, z from 0 to 1
    project.select([])
    return project, box


def edge_near(model, point):
    solid = solids.solid_of(model.mesh)
    return min(range(len(solid.edges())), key=lambda i: solid.edges()[i].distance_to(tuple(point)))


def test_an_edge_is_picked_on_its_own_and_ctrl_adds_another():
    project, box = box_project()
    project.select_edge(box, edge_near(box, (0.5, 0, 1)))
    assert len(project.edge_selection) == 1 and project.selection == []
    project.select_edge(box, edge_near(box, (-0.5, 0, 1)), add=True)
    assert len(project.edge_selection) == 2
    project.select_edge(box, edge_near(box, (0, 0.5, 1)))  # a plain pick replaces the edges
    assert len(project.edge_selection) == 1


def test_an_edge_picked_before_the_model_changed_another_way_drops_out():
    project, box = box_project()
    project.select_edge(box, edge_near(box, (0.5, 0, 1)))
    project.select([box])
    project.translate(x=1)
    assert project.edge_selection == []


def test_a_chamfer_cuts_the_edge_flat():
    project, box = box_project()
    project.select_edge(box, edge_near(box, (0.5, 0, 1)))
    project.chamfer(0.1)
    assert box.mesh.volume == pytest.approx(1 - 0.1 * 0.1 / 2)
    assert faces.is_closed(box.mesh)
    assert project.edge_selection == [] and project.selection == [box]


def test_a_fillet_rounds_the_edge():
    project, box = box_project()
    project.select_edge(box, edge_near(box, (0.5, 0, 1)))
    project.fillet(0.2)
    assert box.mesh.volume == pytest.approx(1 - (0.04 - np.pi * 0.04 / 4), rel=1e-3)
    # the round stays exact: one curved face, not many flat ones
    assert len(solids.solid_of(box.mesh).faces()) == 7


def test_undo_gives_back_the_picked_edges_so_another_size_can_be_tried():
    project, box = box_project()
    project.select_edge(box, edge_near(box, (0.5, 0, 1)))
    project.select_edge(box, edge_near(box, (-0.5, 0, 1)), add=True)
    picked = project.edge_selection
    project.fillet(0.2)
    project.undo()
    assert project.edge_selection == picked
    project.fillet(0.1)  # straight away, with nothing picked again
    assert box.mesh.volume == pytest.approx(1 - 2 * (0.01 - np.pi * 0.01 / 4), rel=1e-3)
    project.undo()
    project.redo()
    assert project.edge_selection == [] and project.selection == [box]


def test_undo_gives_back_a_picked_face_too():
    project, box = box_project()
    solid = solids.solid_of(box.mesh)
    top = next(i for i, f in enumerate(solid.faces()) if f.distance_to((0, 0, 1)) < 1e-9)
    project.select_face(box, solid.triangles_of(top)[0])
    picked = project.face_selection
    project.push_pull(picked[0], 0.5)
    project.undo()
    assert project.face_selection == picked


def test_several_edges_at_once_and_one_undo_step():
    project, box = box_project()
    before = box.mesh
    for point in ((0.5, 0, 1), (-0.5, 0, 1), (0, 0.5, 1), (0, -0.5, 1)):
        project.select_edge(box, edge_near(box, point), add=True)
    project.fillet(0.2)
    assert box.mesh.volume < 1 - 0.03
    project.undo()
    assert box.mesh is before


def test_edges_of_two_models_are_done_together():
    project, box = box_project()
    other = project.add_shape("box")
    project.select([other])
    project.translate(x=3)
    project.select([])
    project.select_edge(box, edge_near(box, (0.5, 0, 1)))
    project.select_edge(other, edge_near(other, (3.5, 0, 1)), add=True)
    project.chamfer(0.1)
    assert box.mesh.volume == pytest.approx(0.995) and other.mesh.volume == pytest.approx(0.995)


def test_too_big_a_size_is_refused_and_nothing_changes():
    project, box = box_project()
    project.select_edge(box, edge_near(box, (0.5, 0, 1)))
    with pytest.raises(ValueError):
        project.fillet(1.5)  # wider than the faces beside the edge
    assert box.mesh.volume == pytest.approx(1.0)


def test_nothing_happens_without_edges_or_with_a_size_of_zero():
    project, box = box_project()
    with pytest.raises(ValueError, match="edges"):
        project.chamfer(0.1)
    project.select_edge(box, edge_near(box, (0.5, 0, 1)))
    with pytest.raises(ValueError, match="greater than zero"):
        project.fillet(0)


def test_an_edge_compares_by_model_and_index():
    project, box = box_project()
    assert Edge(box, 3, box.mesh) == Edge(box, 3, box.mesh)
    assert Edge(box, 3, box.mesh) != Edge(box, 4, box.mesh)


# ---- the tool in the window

@pytest.fixture
def window(make_window):
    from PySide6.QtWidgets import QApplication

    project, box = box_project()
    window = make_window(project)
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()
    window.viewport.standard_view("top")
    window.choose_tool("chamfer")
    window.refresh()
    return window


def click(viewport, point, modifiers=None, nudge=(0, 0)):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    x, y = viewport.to_display(np.asarray(point, dtype=float))
    QTest.mouseClick(viewport, Qt.LeftButton, modifiers or Qt.NoModifier,
                     QPoint(round(x + nudge[0]), round(y + nudge[1])))


def test_the_tool_is_on_the_rail_with_the_key_e(window):
    assert window.tool_key_actions["E"].shortcut().toString() == "E"
    assert window.tool_title() == "Chamfer or fillet"
    assert window.viewport.click_picks_edges


def test_a_click_near_an_edge_picks_it_and_ctrl_adds(window):
    from PySide6.QtCore import Qt

    box = window.project.models[0]
    click(window.viewport, (0.5, 0, 1), nudge=(-4, 0))  # just inside the right edge of the top, seen from above
    [edge] = window.project.edge_selection
    assert edge.index == edge_near(box, (0.5, 0, 1))
    click(window.viewport, (-0.5, 0, 1), Qt.ControlModifier, nudge=(4, 0))
    assert len(window.project.edge_selection) == 2
    assert window.viewport.edge_marker_count() == 2


def test_a_click_in_the_middle_of_a_face_picks_no_edge_and_clears(window):
    box = window.project.models[0]
    window.project.select_edge(box, edge_near(box, (0.5, 0, 1)))
    window.refresh()
    click(window.viewport, (0, 0, 1))
    assert window.project.edge_selection == []


def test_the_edge_under_the_pointer_lights_up(window):
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    viewport = window.viewport
    box = window.project.models[0]
    x, y = viewport.to_display(np.array([0.5, 0.2, 1.0]))
    here = QPointF(x - 4, y)
    QApplication.sendEvent(viewport, QMouseEvent(QEvent.MouseMove, here, here, Qt.NoButton, Qt.NoButton,
                                                 Qt.NoModifier))
    for _ in range(100):
        if viewport.hover_edge()[0] is not None:
            break
        QTest.qWait(20)
    model, index = viewport.hover_edge()
    assert model is box and index == edge_near(box, (0.5, 0, 1))


def test_the_page_chamfers_or_rounds_the_picked_edges(window):
    project = window.project
    box = project.models[0]
    project.select_edge(box, edge_near(box, (0.5, 0, 1)))
    window.refresh()
    panel = window.chamfer_panel
    panel.kind_buttons["chamfer"].click()
    panel.size.setText("0.1")
    assert panel.button.text() == "Chamfer" and panel.button.isEnabled()
    assert "1 edge" in panel.hint.text()
    window.apply_tool()
    assert box.mesh.volume == pytest.approx(0.995)


def test_without_edges_the_button_waits(window):
    assert not window.chamfer_panel.button.isEnabled()
    assert "Click an edge" in window.chamfer_panel.hint.text()


def test_a_size_too_big_says_why_on_the_page(window):
    project = window.project
    box = project.models[0]
    project.select_edge(box, edge_near(box, (0.5, 0, 1)))
    window.refresh()
    window.chamfer_panel.kind_buttons["fillet"].click()
    window.chamfer_panel.size.setText("1.5")
    window.apply_tool()
    assert window.chamfer_panel.status.text()
    assert box.mesh.volume == pytest.approx(1.0)


def test_edges_can_be_picked_on_the_side_a_section_shows(window):
    project = window.project
    box = project.models[0]
    plane = project.add_plane("x", 0.0)
    project.select([])
    project.toggle_section(plane)  # x > 0 shown
    window.choose_tool("chamfer")
    window.refresh()
    click(window.viewport, (0.5, 0, 1), nudge=(-4, 0))
    [edge] = project.edge_selection
    assert edge.index == edge_near(box, (0.5, 0, 1))
    click(window.viewport, (0.2, 0.5, 1), nudge=(0, 4))  # the back edge of the top, on the shown side
    [edge] = project.edge_selection
    assert edge.index == edge_near(box, (0.2, 0.5, 1))


def test_an_edge_hidden_by_the_section_is_not_picked(window):
    project = window.project
    plane = project.add_plane("x", 0.0)
    project.select([])
    project.toggle_section(plane)
    window.refresh()
    click(window.viewport, (-0.5, 0, 1), nudge=(4, 0))
    assert project.edge_selection == []


def test_a_missed_click_with_the_section_on_says_so(window):
    project = window.project
    plane = project.add_plane("x", 0.0)
    project.select([])
    project.toggle_section(plane)
    window.refresh()
    click(window.viewport, (-0.5, 0, 1), nudge=(4, 0))
    assert "section" in window.chamfer_panel.hint.text().lower()
    project.toggle_section(plane)
    window.refresh()
    click(window.viewport, (0, 0, 1))
    assert "section" not in window.chamfer_panel.hint.text().lower()


def test_picked_edges_are_let_go_when_another_tool_is_chosen(window):
    click(window.viewport, (0.5, 0, 1), nudge=(-4, 0))
    assert len(window.project.edge_selection) == 1
    window.choose_tool("push_pull")
    assert window.project.edge_selection == [] and window.viewport.edge_marker_count() == 0
