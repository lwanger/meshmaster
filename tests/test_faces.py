import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project, flat_face


def triangle_normal(model, index):
    v = model.mesh.vertices[model.mesh.triangles[index]]
    n = np.cross(v[1] - v[0], v[2] - v[0])
    return n / np.linalg.norm(n)


def triangle_facing(model, direction):
    """Any triangle whose normal points along direction (a unit vector)."""
    for i in range(len(model.mesh.triangles)):
        if np.dot(triangle_normal(model, i), direction) > 0.99:
            return i
    raise AssertionError("no triangle faces that way")


def top_face(model):
    """A triangle on the top of the model, facing +z."""
    tops = [i for i in range(len(model.mesh.triangles)) if triangle_normal(model, i)[2] > 0.99]
    return tops[0]


def test_a_flat_face_is_all_the_connected_triangles_facing_the_same_way():
    project = Project.new()
    box = project.add_shape("box")
    project.select_face(box, top_face(box))

    (model, region), = project.face_selection
    assert len(region) == 2  # a box's top is two triangles
    assert all(np.allclose(triangle_normal(box, i), [0, 0, 1]) for i in region)


def test_a_plain_shift_click_replaces_the_selection_with_the_new_face():
    project = Project.new()
    box = project.add_shape("box")
    project.select_face(box, top_face(box))
    project.select_face(box, triangle_facing(box, [1, 0, 0]))

    (model, region), = project.face_selection
    assert all(np.allclose(triangle_normal(box, i), [1, 0, 0]) for i in region)


def test_a_plain_shift_click_on_the_only_selected_face_deselects_it():
    project = Project.new()
    box = project.add_shape("box")
    project.select_face(box, top_face(box))
    project.select_face(box, top_face(box))

    assert project.face_selection == []


def test_ctrl_shift_adds_faces_and_clicking_another_triangle_of_a_selected_face_removes_that_face():
    project = Project.new()
    box = project.add_shape("box")
    first = top_face(box)
    project.select_face(box, first)
    project.select_face(box, triangle_facing(box, [1, 0, 0]), add=True)
    assert len(project.face_selection) == 2

    other_triangle_of_top = [i for i in range(len(box.mesh.triangles))
                             if i != first and np.allclose(triangle_normal(box, i), [0, 0, 1])][0]
    project.select_face(box, other_triangle_of_top, add=True)  # the same face again: it is removed

    assert len(project.face_selection) == 1
    assert all(np.allclose(triangle_normal(box, i), [1, 0, 0]) for i in project.face_selection[0][1])


def test_ctrl_shift_on_a_selected_face_removes_it():
    project = Project.new()
    box = project.add_shape("box")
    project.select_face(box, top_face(box))
    project.select_face(box, triangle_facing(box, [1, 0, 0]), add=True)

    project.select_face(box, top_face(box), add=True)

    assert len(project.face_selection) == 1


def test_a_plane_on_a_flat_face_sits_on_that_face():
    project = Project.new()
    box = project.add_shape("box")
    index = top_face(box)
    top_z = box.mesh.vertices[:, 2].max()
    project.select_face(box, index)

    plane = project.add_plane_on_face()

    assert plane.axis == "z"
    assert plane.offset == pytest.approx(top_z)
    assert plane.name == f"Plane 1 (XY at z = {top_z:.2f})"


def test_a_plane_on_a_tilted_face_takes_the_face_normal():
    project = Project.new()
    box = project.add_shape("box")
    project.select([box])
    project.rotate("x", 30.0)
    index = 0
    project.select_face(box, index)
    expected = triangle_normal(box, index)

    plane = project.add_plane_on_face()

    assert np.allclose(plane.normal, expected, atol=1e-9)
    assert plane.name.endswith("(transformed)")


def test_a_plane_on_a_face_needs_exactly_one_face():
    project = Project.new()
    box = project.add_shape("box")
    project.select_face(box, top_face(box))
    project.select_face(box, triangle_facing(box, [1, 0, 0]), add=True)

    with pytest.raises(ValueError, match="one face"):
        project.add_plane_on_face()


def test_the_plane_kind_is_refused_with_two_selected_faces():
    QApplication.instance() or QApplication([])
    project = Project.new()
    box = project.add_shape("box")
    window = MainWindow(project)
    try:
        window.shape_panel.kind.setCurrentText("Plane")
        project.select_face(box, top_face(box))
        project.select_face(box, triangle_facing(box, [1, 0, 0]), add=True)
        window.refresh()
        assert not window.shape_panel.button.isEnabled()

        project.select_face(box, 0)
        window.refresh()
        assert window.shape_panel.button.isEnabled()
    finally:
        window.close()


def test_the_offset_moves_the_plane_along_the_face_normal():
    project = Project.new()
    box = project.add_shape("box")
    index = top_face(box)
    top_z = box.mesh.vertices[:, 2].max()
    project.select_face(box, index)

    plane = project.add_plane_on_face(offset=0.5)

    assert plane.offset == pytest.approx(top_z + 0.5)


def test_the_plane_kind_adds_a_parallel_plane_at_the_typed_offset_on_a_selected_face():
    QApplication.instance() or QApplication([])
    project = Project.new()
    box = project.add_shape("box")
    index = top_face(box)
    top_z = box.mesh.vertices[:, 2].max()
    project.select_face(box, index)
    window = MainWindow(project)
    try:
        window.shape_panel.kind.setCurrentText("Plane")
        window.shape_panel.fields["offset"].setText("0.5")
        window.shape_panel.add()

        assert project.planes[-1].offset == pytest.approx(top_z + 0.5)
    finally:
        window.close()


def test_the_plane_kind_with_nothing_selected_adds_an_axis_plane_at_the_offset():
    QApplication.instance() or QApplication([])
    project = Project.new()
    window = MainWindow(project)
    try:
        window.shape_panel.kind.setCurrentText("Plane")
        window.shape_panel.plane_kind.setCurrentText("XZ")
        window.shape_panel.fields["offset"].setText("2")
        window.shape_panel.add()

        assert project.planes[-1].axis == "y"
        assert project.planes[-1].offset == pytest.approx(2.0)
    finally:
        window.close()


def test_the_plane_kind_with_a_selected_plane_adds_one_parallel_to_it():
    QApplication.instance() or QApplication([])
    project = Project.new()
    base = project.add_plane_at([0, 0, 1], [0, 0, 1])
    project.select_items([], [base])
    window = MainWindow(project)
    try:
        window.shape_panel.kind.setCurrentText("Plane")
        window.shape_panel.fields["offset"].setText("0.5")
        window.shape_panel.add()

        new = project.planes[-1]
        assert np.allclose(new.normal, [0, 0, 1])
        assert np.allclose(new.origin, [0, 0, 1.5])
    finally:
        window.close()


def test_a_shift_click_on_a_plane_keeps_the_selected_face(monkeypatch):
    from PySide6.QtCore import Qt, QPointF
    from PySide6.QtTest import QTest

    QApplication.instance() or QApplication([])
    project = Project.new()
    box = project.add_shape("box")
    plane = project.add_plane_at([0, 0, 5], [0, 0, 1])
    project.select_face(box, top_face(box))
    window = MainWindow(project)
    window.show()
    try:
        viewport = window.viewport
        monkeypatch.setattr(viewport, "pick_at", lambda x, y: ("plane", plane))
        monkeypatch.setattr(viewport, "pick_face_at", lambda x, y: (None, -1))
        centre = QPointF(viewport.width() / 2, viewport.height() / 2).toPoint()
        QTest.mouseClick(viewport, Qt.LeftButton, Qt.ShiftModifier, centre)

        assert len(project.face_selection) == 1
        assert [p is plane for p in project.plane_selection] == [True]
    finally:
        window.close()


def test_a_shift_press_with_shift_released_before_the_button_still_picks_the_face():
    from PySide6.QtCore import Qt, QPointF
    from PySide6.QtTest import QTest
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box")
    window = MainWindow(project)
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()
    try:
        window.refresh()
        viewport = window.viewport
        centre = QPointF(viewport.width() / 2, viewport.height() / 2).toPoint()
        QTest.mousePress(viewport, Qt.LeftButton, Qt.ShiftModifier, centre)
        QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, centre)
        QApplication.processEvents()

        assert len(project.face_selection) == 1
    finally:
        window.close()


def test_shift_click_on_a_model_picks_the_face_under_the_cursor():
    from PySide6.QtCore import Qt, QPointF
    from PySide6.QtTest import QTest
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box")
    window = MainWindow(project)
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()
    try:
        window.refresh()
        viewport = window.viewport
        centre = QPointF(viewport.width() / 2, viewport.height() / 2).toPoint()
        QTest.mouseClick(viewport, Qt.LeftButton, Qt.ShiftModifier, centre)
        QApplication.processEvents()

        assert len(project.face_selection) == 1
        assert viewport._face_actor is not None
        window.shape_panel.kind.setCurrentText("Plane")
        assert window.shape_panel.button.isEnabled()  # one face: the Plane kind is ready
    finally:
        window.close()


def test_shift_clicking_the_same_face_again_deselects_it():
    from PySide6.QtCore import Qt, QPointF
    from PySide6.QtTest import QTest
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box")
    window = MainWindow(project)
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()
    try:
        window.refresh()
        viewport = window.viewport
        centre = QPointF(viewport.width() / 2, viewport.height() / 2).toPoint()
        QTest.mouseClick(viewport, Qt.LeftButton, Qt.ShiftModifier, centre)
        QApplication.processEvents()
        assert len(project.face_selection) == 1

        QTest.mouseClick(viewport, Qt.LeftButton, Qt.ShiftModifier, centre)
        QApplication.processEvents()

        assert project.face_selection == []
    finally:
        window.close()


def test_the_highlight_survives_a_redraw():
    from PySide6.QtCore import Qt, QPointF
    from PySide6.QtTest import QTest
    QApplication.instance() or QApplication([])
    project = Project.new()
    box = project.add_shape("box")
    window = MainWindow(project)
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()
    try:
        window.refresh()
        project.select_face(box, top_face(box))
        window.refresh()

        assert window.viewport._face_actor is not None
        assert window.viewport.renderer.HasViewProp(window.viewport._face_actor)
    finally:
        window.close()


def test_a_plane_parallel_to_a_selected_plane_is_offset_along_its_normal():
    project = Project.new()
    plane = project.add_plane("z", 1.0)
    project.select_planes([plane])

    new = project.add_plane_parallel(offset=0.5)

    assert new.axis == "z"
    assert new.offset == pytest.approx(1.5)
    assert plane.offset == pytest.approx(1.0)


def test_a_parallel_plane_needs_exactly_one_selected_plane():
    project = Project.new()
    with pytest.raises(ValueError, match="one plane"):
        project.add_plane_parallel()


def test_the_face_stays_selected_after_a_plane_is_added_on_it():
    project = Project.new()
    box = project.add_shape("box")
    project.select_face(box, top_face(box))

    project.add_plane_on_face(offset=0.5)

    assert len(project.face_selection) == 1


# Speed: the neighbour table is built once per mesh, and big meshes or an option pick single triangles.

def test_the_neighbour_table_is_built_once_per_mesh(monkeypatch):
    import meshmaster.faces as faces

    project = Project.new()
    box = project.add_shape("box")
    builds = []
    real = faces._build_tables
    monkeypatch.setattr(faces, "_build_tables", lambda mesh: (builds.append(1), real(mesh))[1])

    first = flat_face(box.mesh, top_face(box))
    second = flat_face(box.mesh, triangle_facing(box, [1, 0, 0]))
    assert len(first) == 2 and len(second) == 2
    assert builds == [1]

    project.select([box])
    project.translate(x=1)  # a new mesh, so a new table
    flat_face(box.mesh, top_face(box))
    assert builds == [1, 1]


def test_picking_single_triangles_is_an_option():
    project = Project.new()
    box = project.add_shape("box")
    project.pick_single_triangles = True
    project.select_face(box, top_face(box))
    assert project.face_selection[0][1] == (top_face(box),)


def test_a_mesh_over_the_triangle_limit_picks_single_triangles(monkeypatch):
    import meshmaster.faces as faces

    monkeypatch.setattr(faces, "SINGLE_TRIANGLE_ABOVE", 10)  # the box has 12 triangles
    project = Project.new()
    box = project.add_shape("box")
    project.select_face(box, top_face(box))
    assert len(project.face_selection[0][1]) == 1


def test_two_single_triangles_can_be_measured():
    project = Project.new()
    box = project.add_shape("box")  # 1 x 1 x 1, sitting on z = 0
    project.pick_single_triangles = True
    project.select_face(box, top_face(box))
    project.select_face(box, triangle_facing(box, [0, 0, -1]), add=True)

    measurement = project.measurement()
    assert measurement.parallel
    assert measurement.distances[0].value >= 1.0  # the triangles' middles are at least the box's height apart


def test_the_tools_menu_switches_single_triangle_picking():
    QApplication.instance() or QApplication([])
    project = Project.new()
    box = project.add_shape("box")
    window = MainWindow(project)
    try:
        window.single_triangle_action.trigger()
        window._on_viewport_face_pick(box, top_face(box), False)
        assert len(project.face_selection[0][1]) == 1
        window.single_triangle_action.trigger()
        window._on_viewport_face_pick(box, triangle_facing(box, [1, 0, 0]), False)
        assert len(project.face_selection[0][1]) == 2
    finally:
        window.close()


def test_the_closed_surface_check_is_kept_per_mesh(monkeypatch):
    import meshmaster.faces as faces

    project = Project.new()
    box = project.add_shape("box")
    counts = []
    real = faces._edge_counts
    monkeypatch.setattr(faces, "_edge_counts", lambda mesh: (counts.append(1), real(mesh))[1])

    assert project.is_watertight(box) and project.is_watertight(box)
    assert counts == [1]

    open_box = type(box)(type(box.mesh)(box.mesh.vertices, box.mesh.triangles[1:]), name="open")
    assert not project.is_watertight(open_box)
