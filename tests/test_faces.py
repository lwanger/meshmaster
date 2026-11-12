import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


def triangle_normal(model, index):
    v = model.mesh.vertices[model.mesh.triangles[index]]
    n = np.cross(v[1] - v[0], v[2] - v[0])
    return n / np.linalg.norm(n)


def top_face(model):
    """A triangle on the top of the model, facing +z."""
    tops = [i for i in range(len(model.mesh.triangles)) if triangle_normal(model, i)[2] > 0.99]
    return tops[0]


def test_shift_click_style_selection_toggles_a_face():
    project = Project.new()
    box = project.add_shape("box")

    project.select_face(box, 0)
    assert project.face_selection == [(box, 0)]
    project.select_face(box, 0)
    assert project.face_selection == []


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
    project.select_face(box, 0)
    project.select_face(box, 1)

    with pytest.raises(ValueError, match="one face"):
        project.add_plane_on_face()


def test_the_face_plane_panel_is_enabled_only_with_one_face():
    QApplication.instance() or QApplication([])
    project = Project.new()
    box = project.add_shape("box")
    window = MainWindow(project)
    try:
        window.refresh()
        assert not window.face_plane_panel.button.isEnabled()

        project.select_face(box, 0)
        window.refresh()
        assert window.face_plane_panel.button.isEnabled()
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


def test_the_face_plane_panel_adds_a_plane_at_the_typed_offset():
    QApplication.instance() or QApplication([])
    project = Project.new()
    box = project.add_shape("box")
    index = top_face(box)
    top_z = box.mesh.vertices[:, 2].max()
    project.select_face(box, index)
    window = MainWindow(project)
    try:
        window.refresh()
        window.face_plane_panel.offset.setText("0.5")
        window.face_plane_panel.apply()

        assert project.planes[-1].offset == pytest.approx(top_z + 0.5)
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
        assert window.face_plane_panel.button.isEnabled()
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
