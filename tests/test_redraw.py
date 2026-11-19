"""The view redraws only what changed, and a handle drag changes no geometry until it is released."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

import meshmaster.viewport as viewport_module
from meshmaster.app import MainWindow
from meshmaster.project import Project
from meshmaster.viewport import SELECTED_COLOR


@pytest.fixture
def scene():
    QApplication.instance() or QApplication([])
    project = Project.new()
    sphere = project.add_shape("sphere")
    box = project.add_shape("box")
    project.select([box])
    project.translate(x=3)
    project.select([])
    window = MainWindow(project)
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()
    window.refresh()
    yield window, project, sphere, box
    project.dirty = False
    window.close()


@pytest.fixture
def builds(monkeypatch):
    made = []
    real = viewport_module.build_display
    monkeypatch.setattr(viewport_module, "build_display", lambda mesh: (made.append(1), real(mesh))[1])
    return made


def test_a_refresh_draws_the_view_once(scene):
    window, project, sphere, box = scene
    before = window.viewport.render_count
    project.select([box])
    window.refresh()
    assert window.viewport.render_count - before == 1


def test_a_selection_change_recolors_the_drawn_model_without_making_it_again(scene, builds):
    window, project, sphere, box = scene
    viewport = window.viewport
    drawn = {id(m): viewport._actors[id(m)] for m in (sphere, box)}

    project.select([box])
    window.refresh()

    assert builds == []
    assert viewport._actors[id(box)] is drawn[id(box)] and viewport._actors[id(sphere)] is drawn[id(sphere)]
    assert viewport.color_of(box) == SELECTED_COLOR
    assert np.allclose(drawn[id(box)].GetProperty().GetColor(), viewport_module._hex_to_rgb(SELECTED_COLOR), atol=0.01)


def test_hiding_removes_a_drawn_model_and_showing_it_again_reuses_its_drawing(scene, builds):
    window, project, sphere, box = scene
    project.set_appearance(sphere, visible=False)
    window.refresh()
    assert window.viewport.drawn_model_count() == 1

    project.set_appearance(sphere, visible=True)
    window.refresh()
    assert window.viewport.drawn_model_count() == 2
    assert builds == []


def test_a_deleted_model_is_no_longer_drawn_or_remembered(scene):
    window, project, sphere, box = scene
    project.delete([sphere])
    window.refresh()
    assert window.viewport.drawn_model_count() == 1
    assert id(sphere) not in window.viewport._display_cache


def test_a_typed_rotation_moves_the_drawn_model_in_place(scene, builds):
    window, project, sphere, box = scene
    viewport = window.viewport
    actor = viewport._actors[id(box)]
    project.select([box])
    window.refresh()

    project.rotate("z", 20)
    window.refresh()

    assert builds == []  # the drawn normals turned with it; nothing was worked out again
    assert viewport._actors[id(box)] is actor
    drawn_points = np.asarray(viewport._display_cache[id(box)][1].points)
    assert np.allclose(drawn_points.min(axis=0), box.mesh.vertices.min(axis=0))
    assert np.allclose(drawn_points.max(axis=0), box.mesh.vertices.max(axis=0))

    project.undo()
    window.refresh()
    assert builds == []  # undo moves it back the same way
    assert np.allclose(np.asarray(viewport._display_cache[id(box)][1].points).max(axis=0), box.mesh.vertices.max(axis=0))

    project.scale(x=2)  # not the same in every direction: the shading must be worked out again
    window.refresh()
    assert builds == [1]


def test_dragging_a_handle_changes_only_the_drawn_models_matrix_until_release(scene, builds):
    window, project, sphere, box = scene
    viewport = window.viewport
    project.select([box])
    window.choose_tool("move")
    window.refresh()
    actor = viewport._actors[id(box)]
    before = box.mesh
    steps = len(project._undo)
    tip = window.gizmo.handles()[0].polyline[-1]
    x, y = viewport.to_display(tip)
    along = np.subtract(viewport.to_display(tip + np.array([0.2, 0, 0])), (x, y))
    along = along / np.linalg.norm(along)

    QTest.mousePress(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(round(x), round(y)))
    refreshes = []
    viewport.gizmo_changed.connect(lambda: refreshes.append(1))
    for distance in (20, 40, 60):
        QTest.mouseMove(viewport, QPoint(round(x + distance * along[0]), round(y + distance * along[1])))

    assert box.mesh is before  # no geometry was made during the drag
    assert len(project._undo) == steps
    assert refreshes == []  # and the window was not refreshed
    assert actor.GetUserMatrix().GetElement(0, 3) > 0  # the drawn box moved along X by its matrix alone

    end = QPoint(round(x + 60 * along[0]), round(y + 60 * along[1]))
    QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, end)

    moved = box.mesh.vertices - before.vertices
    assert moved[0, 0] > 0 and np.allclose(moved, moved[0])
    assert len(project._undo) == steps + 1
    assert refreshes == [1]
    assert viewport._actors[id(box)] is actor and builds == []  # the same drawn box, moved in place
    assert actor.GetUserMatrix() is None or actor.GetUserMatrix().GetElement(0, 3) == 0
    drawn_points = np.asarray(viewport._display_cache[id(box)][1].points)
    assert np.allclose(drawn_points.max(axis=0), box.mesh.vertices.max(axis=0))


def test_a_mesh_replaced_by_something_other_than_a_move_is_drawn_again(scene, builds):
    window, project, sphere, box = scene
    box.mesh = type(box.mesh)(box.mesh.vertices * [2.0, 1.0, 1.0], box.mesh.triangles)  # not through a transform
    window.refresh()
    assert builds == [1]
