"""Selecting a whole loop of edges from one of them: the rim of a hole, the edge around its floor."""
import numpy as np
import pytest

from meshmaster import solids
from meshmaster.project import Project

RADIUS = 9.525


def block_with_blind_hole():
    """A 40 x 30 x 30 block with a 96-sided hole drilled 20 deep into its left face (x = -20 to 0)."""
    project = Project.new()
    project.set_unit("millimeter")
    block = project.add_shape("box", size=(40, 30, 30), name="block")
    drill = project.add_shape("cylinder", diameter=2 * RADIUS, height=21, segments=96)
    project.rotate("y", 90)
    project.move_to(x=-20 + 9.5, y=0, z=15, on=drill)
    project.select([block, drill])
    part = project.boolean("difference")
    project.rename(part, "block")
    return project, part


def xs_of(project):
    """The x of both ends of every selected edge."""
    out = set()
    for edge in project.edge_selection:
        points = solids.solid_of(edge.model.mesh).edge_points(edge.index)
        out.update(round(float(p[0]), 6) for p in points)
    return out


def test_a_point_on_the_floor_of_a_hole_selects_the_edge_all_the_way_around_it():
    project, block = block_with_blind_hole()

    project.select_edge_loop(block, near=(0, RADIUS, 15))

    assert len(project.edge_selection) == 96
    assert xs_of(project) == {0.0}  # the floor only: nothing up the wall, nothing on the rim


def test_the_rim_is_a_different_loop_from_the_floor():
    project, block = block_with_blind_hole()

    project.select_edge_loop(block, near=(-20, 0, 15 + RADIUS))

    assert len(project.edge_selection) == 96
    assert xs_of(project) == {-20.0}


def test_the_floor_loop_can_be_chamfered_and_the_block_stays_closed():
    project, block = block_with_blind_hole()
    before = abs(project.models[0].mesh.volume)
    project.select_edge_loop(block, near=(0, RADIUS, 15))

    project.chamfer(0.5)

    info = project.describe()["models"][0]
    assert info["closed"]
    assert abs(project.models[0].mesh.volume) > before  # the chamfer fills the corner at the bottom of the hole
    project.undo()
    assert abs(project.models[0].mesh.volume) == pytest.approx(before)


def test_a_loop_can_be_started_from_an_edge_number_and_added_to_the_selection():
    project, block = block_with_blind_hole()
    project.select_edge_loop(block, near=(0, RADIUS, 15))
    one = project.edge_selection[0].index

    project.select_edge_loop(block, near=(-20, 0, 15 + RADIUS))
    project.select_edge_loop(block, edge=one, add=True)

    assert len(project.edge_selection) == 192
    assert xs_of(project) == {0.0, -20.0}
    project.select_edge_loop(block, edge=one, add=True)  # adding a loop again leaves it selected, once
    assert len(project.edge_selection) == 192


def test_on_a_box_a_loop_is_one_edge_unless_it_is_taken_around_a_face():
    project = Project.new()
    box = project.add_shape("box", size=(4, 3, 2))

    project.select_edge_loop(box, near=(2, 0, 2))
    assert len(project.edge_selection) == 1

    project.select_edge_loop(box, near=(2, 0, 2), around="top")
    assert len(project.edge_selection) == 4
    zs = {round(float(p[2]), 6) for e in project.edge_selection
          for p in solids.solid_of(box.mesh).edge_points(e.index)}
    assert zs == {2.0}

    project.select_edge_loop(box, near=(2, 0, 2), around="right")
    xs = xs_of(project)
    assert len(project.edge_selection) == 4 and xs == {2.0}


def test_edge_loops_lists_the_round_loops_with_where_they_are_and_how_big():
    project, block = block_with_blind_hole()

    loops = project.edge_loops(block)

    assert len(loops) == 2
    by_x = {loop["center"][0]: loop for loop in loops}
    assert set(by_x) == {0.0, -20.0}
    floor = by_x[0.0]
    assert floor["edges"] == 96
    assert floor["diameter"] == pytest.approx(2 * RADIUS, rel=1e-3)
    assert floor["center"] == pytest.approx([0, 0, 15], abs=1e-3)
    assert np.abs(floor["axis"]) == pytest.approx([1, 0, 0], abs=1e-6)
    assert floor["size"] == pytest.approx([0, 2 * RADIUS, 2 * RADIUS], abs=0.05)
    assert floor["length"] == pytest.approx(2 * np.pi * RADIUS, rel=1e-2)

    project.select_edge_loop(block, edge=floor["edge"])
    assert xs_of(project) == {0.0} and len(project.edge_selection) == 96


def test_a_box_has_no_loops_to_list():
    project = Project.new()
    box = project.add_shape("box", size=(4, 3, 2))

    assert project.edge_loops(box) == []


def test_a_loop_needs_a_point_or_an_edge_but_not_both():
    project = Project.new()
    box = project.add_shape("box", size=(4, 3, 2))

    with pytest.raises(ValueError, match="one of them"):
        project.select_edge_loop(box)
    with pytest.raises(ValueError, match="one of them"):
        project.select_edge_loop(box, near=(2, 0, 2), edge=0)
    with pytest.raises(ValueError, match="no edge 99"):
        project.select_edge_loop(box, edge=99)
    with pytest.raises(ValueError, match="three numbers"):
        project.select_edge_loop(box, near=(2, 0))


def test_a_script_can_find_a_loop_and_chamfer_it():
    project, block = block_with_blind_hole()

    project.run_source(
        'floor = [l for l in project.edge_loops("block") if l["diameter"] and l["center"][0] > -1][0]\n'
        'project.select_edge_loop("block", edge=floor["edge"])\n'
        'project.chamfer(0.5)\n'
        'print(len(project.edge_selection), project.describe()["models"][0]["closed"])\n')

    assert project.last_output.split()[1] == "True"


# ---- in the window: a double-click in the Chamfer or fillet tool

@pytest.fixture
def window(make_window):
    from PySide6.QtWidgets import QApplication

    project = Project.new()
    project.add_shape("cylinder", diameter=2, height=1, segments=48)
    window = make_window(project)
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()
    window.viewport.standard_view("top")
    window.choose_tool("chamfer")
    window.refresh()
    return window


def double_click(viewport, point, modifiers=None, nudge=(0, 0)):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    x, y = viewport.to_display(np.asarray(point, dtype=float))
    at = QPoint(round(x + nudge[0]), round(y + nudge[1]))
    QTest.mouseClick(viewport, Qt.LeftButton, modifiers or Qt.NoModifier, at)
    QTest.mouseDClick(viewport, Qt.LeftButton, modifiers or Qt.NoModifier, at)


def test_a_double_click_on_an_edge_takes_the_whole_rim(window):
    double_click(window.viewport, (1, 0, 1), nudge=(-4, 0))  # just inside the rim of the top, seen from above

    edges = window.project.edge_selection
    assert len(edges) == 48
    assert window.viewport.edge_marker_count() == 48
    solid = solids.solid_of(window.project.models[0].mesh)
    assert {round(float(p[2]), 6) for e in edges for p in solid.edge_points(e.index)} == {1.0}


def test_the_tool_says_a_double_click_takes_a_loop(window):
    assert "Double-click" in window.chamfer_panel.hint.text()
