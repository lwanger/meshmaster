"""Split a face: two points on a face's outline (a corner or a place along an edge) divide the face along
the line between them, so each side can then be pushed or pulled on its own. The shape does not change."""
import numpy as np
import pytest

from meshmaster import solids
from meshmaster.project import Project


def box_project():
    project = Project.new()
    box = project.add_shape("box")  # 1 x 1 x 1, z from 0 to 1
    project.select([])
    return project, box


def top_faces(model):
    solid = solids.solid_of(model.mesh)
    return [f for f in solid.faces() if f.is_planar and abs(tuple(f.normal_at())[2] - 1) < 1e-9]


def test_two_points_on_opposite_edges_divide_the_top_in_two():
    project, box = box_project()
    project.split_face(box, (0, -0.5, 1), (0, 0.5, 1))
    assert len(top_faces(box)) == 2
    assert box.mesh.volume == pytest.approx(1.0)  # nothing added or taken away


def test_a_corner_to_corner_split_gives_two_triangles():
    project, box = box_project()
    project.split_face(box, (-0.5, -0.5, 1), (0.5, 0.5, 1))
    areas = sorted(f.area for f in top_faces(box))
    assert areas == pytest.approx([0.5, 0.5])


def test_each_side_can_then_be_pulled_on_its_own():
    project, box = box_project()
    project.split_face(box, (0, -0.5, 1), (0, 0.5, 1))
    solid = solids.solid_of(box.mesh)
    right = next(i for i, f in enumerate(solid.faces()) if f.distance_to((0.25, 0, 1)) < 1e-9)
    project.select_face(box, solid.triangles_of(right)[0])
    project.push_pull(project.face_selection[0], 0.5)
    assert box.mesh.volume == pytest.approx(1.25)


def test_it_is_one_undo_step():
    project, box = box_project()
    before = box.mesh
    project.split_face(box, (0, -0.5, 1), (0, 0.5, 1))
    project.undo()
    assert box.mesh is before


def test_points_not_on_one_face_are_refused():
    project, box = box_project()
    with pytest.raises(ValueError, match="same face"):
        project.split_face(box, (0, -0.5, 1), (0.5, 0, 0))  # top edge to a side's bottom edge
    with pytest.raises(ValueError):
        project.split_face(box, (0, 0, 1), (0, 0.5, 1))  # from the middle: it would not divide the face
    assert len(top_faces(box)) == 1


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
    window.choose_tool("split_face")
    window.refresh()
    return window


def click(viewport, point, nudge=(0, 0)):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    x, y = viewport.to_display(np.asarray(point, dtype=float))
    QTest.mouseClick(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(round(x + nudge[0]), round(y + nudge[1])))


def test_the_tool_is_on_the_rail_with_the_key_k(window):
    assert window.tool_key_actions["K"].shortcut().toString() == "K"
    assert window.tool_title() == "Split a face"


def test_clicks_snap_to_a_corner_or_an_edge_and_two_make_a_split(window):
    box = window.project.models[0]
    panel = window.split_face_panel
    click(window.viewport, (-0.5, -0.5, 1), nudge=(4, -4))  # near a corner
    assert len(panel.points()) == 1
    assert np.allclose(panel.points()[0][1], (-0.5, -0.5, 1))
    assert window.viewport.split_marker_count() == 1
    assert not panel.button.isEnabled()
    click(window.viewport, (0.5, 0.1, 1), nudge=(-3, 0))  # near the right edge, not a corner
    assert np.allclose(panel.points()[1][1], (0.5, 0.1, 1), atol=0.02)
    assert panel.button.isEnabled()
    window.apply_tool()
    assert len(top_faces(box)) == 2
    assert panel.points() == [] and window.viewport.split_marker_count() == 0


def test_a_click_in_the_middle_of_a_face_is_not_a_point(window):
    click(window.viewport, (0, 0, 1))
    assert window.split_face_panel.points() == []
    assert "corner or an edge" in window.split_face_panel.hint.text()


def test_start_again_forgets_the_points(window):
    click(window.viewport, (-0.5, -0.5, 1), nudge=(4, -4))
    window.split_face_panel.start_again.click()
    assert window.split_face_panel.points() == []
    assert window.viewport.split_marker_count() == 0
