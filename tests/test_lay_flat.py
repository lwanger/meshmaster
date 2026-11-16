import numpy as np
import pytest

from meshmaster.measure import face_item
from meshmaster.project import Project


def normal_of(model, index):
    v = model.mesh.vertices[model.mesh.triangles[index]]
    n = np.cross(v[1] - v[0], v[2] - v[0])
    return n / np.linalg.norm(n)


def pick_face_toward(project, model, direction):
    direction = np.asarray(direction, dtype=float)
    for i in range(len(model.mesh.triangles)):
        if np.dot(normal_of(model, i), direction) > 0.999:
            project.select_face(model, i)
            return project.face_selection[0]
    raise AssertionError("no face that way")


def face_vertices(model, face):
    indices = np.unique(model.mesh.triangles[list(face.triangles)])
    return model.mesh.vertices[indices]


def face_normal(model, face):
    return face_item(model, face.triangles).normal


def test_a_box_laid_on_its_side_face_ends_on_z_zero_with_the_box_above():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    project.select([box])
    project.translate(x=3, y=3, z=3)
    face = pick_face_toward(project, box, [1, 0, 0])
    project.lay_flat()
    v = box.mesh.vertices
    assert np.allclose(face_vertices(box, face)[:, 2], 0)
    assert np.isclose(v[:, 2].min(), 0)
    assert np.isclose(v[:, 2].max(), 2)  # the x side was 2 thick, so the box is 2 tall now
    assert np.allclose(sorted(v.max(axis=0) - v.min(axis=0)), [2, 4, 6])


def test_the_face_ends_up_facing_down():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    face = pick_face_toward(project, box, [0, 1, 0])
    project.lay_flat()
    assert np.allclose(face_normal(box, face), [0, 0, -1])


def test_a_face_already_facing_down_is_only_moved():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    project.select([box])
    project.translate(x=1, y=1, z=5)
    original = box.mesh.vertices.copy()
    pick_face_toward(project, box, [0, 0, -1])
    project.lay_flat()
    assert np.allclose(box.mesh.vertices[:, :2], original[:, :2])
    assert np.allclose(box.mesh.vertices[:, 2], original[:, 2] - original[:, 2].min())


def test_a_face_facing_straight_up_is_turned_over():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    face = pick_face_toward(project, box, [0, 0, 1])
    project.lay_flat()
    v = box.mesh.vertices
    assert np.allclose(face_vertices(box, face)[:, 2], 0)
    assert np.isclose(v[:, 2].max(), 6)
    assert np.allclose(v.max(axis=0) - v.min(axis=0), [2, 4, 6])


def test_a_tilted_box_lies_flat_on_a_tilted_plane():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    project.select([box])
    project.rotate("x", 25)
    project.rotate("y", 40)
    normal = np.array([1.0, 2.0, 2.0]) / 3.0
    plane = project.add_plane_at([4, 5, 6], normal)
    project.select_face(box, 0)
    face = project.face_selection[0]
    project.plane_selection = [plane]
    project.lay_flat()
    on = face_vertices(box, face)
    assert np.allclose((on - plane.origin) @ plane.normal, 0, atol=1e-9)
    distances = (box.mesh.vertices - plane.origin) @ plane.normal
    assert distances.min() > -1e-9
    assert distances.max() > 1.0  # the rest of the box is on the side the normal points to
    assert np.allclose(face_normal(box, face), -normal)


def test_the_model_keeps_its_shape():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    project.select([box])
    project.rotate("z", 33)
    before = box.mesh.vertices.copy()
    project.select_face(box, 0)
    project.lay_flat()
    after = box.mesh.vertices
    assert np.allclose(np.linalg.norm(before[1:] - before[0], axis=1),
                       np.linalg.norm(after[1:] - after[0], axis=1))


def test_a_grouped_model_takes_its_group_along():
    project = Project.new()
    a = project.add_shape("box", size=(2, 4, 6))
    b = project.add_shape("box", size=(2, 4, 6))
    project.select([b])
    project.translate(x=10)
    project.group([a, b])
    gap = np.linalg.norm(b.mesh.vertices.mean(axis=0) - a.mesh.vertices.mean(axis=0))
    pick_face_toward(project, a, [1, 0, 0])
    project.lay_flat()
    assert np.isclose(a.mesh.vertices[:, 2].min(), 0)
    assert np.isclose(np.linalg.norm(b.mesh.vertices.mean(axis=0) - a.mesh.vertices.mean(axis=0)), gap)
    assert project.selection == [a]


def test_with_groups_off_only_the_one_model_moves():
    project = Project.new()
    a = project.add_shape("box", size=(2, 4, 6))
    b = project.add_shape("box", size=(2, 4, 6))
    project.group([a, b])
    project.transform_groups = False
    b_before = b.mesh.vertices.copy()
    pick_face_toward(project, a, [1, 0, 0])
    project.lay_flat()
    assert np.array_equal(b.mesh.vertices, b_before)


def test_one_undo_step_restores_exactly_and_the_model_is_selected_after():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    original = box.mesh.vertices.copy()
    pick_face_toward(project, box, [1, 0, 0])
    depth = len(project._undo)
    project.lay_flat()
    assert len(project._undo) == depth + 1
    assert project.selection == [box]
    project.undo()
    assert np.array_equal(box.mesh.vertices, original)


def test_it_needs_exactly_one_face():
    project = Project.new()
    box = project.add_shape("box")
    with pytest.raises(ValueError, match="Select one face to lay flat."):
        project.lay_flat()
    project.select_face(box, 0)
    top = [i for i in range(12) if normal_of(box, i)[2] > 0.9][0]
    project.select_face(box, top, add=True)
    assert len(project.face_selection) == 2
    with pytest.raises(ValueError, match="Select one face to lay flat."):
        project.lay_flat()


def test_a_plane_argument_wins_over_z_zero():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    plane = project.add_plane("y", 10)  # normal +Y
    face = pick_face_toward(project, box, [1, 0, 0])
    project.lay_flat(plane=plane)
    assert np.allclose(face_vertices(box, face)[:, 1], 10)
    assert box.mesh.vertices[:, 1].min() >= 10 - 1e-9


# ---- the window

def window_with_box(make_window):
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    return make_window(project), project, box


def test_lay_flat_is_disabled_until_exactly_one_face_is_selected(make_window):
    window, project, box = window_with_box(make_window)
    assert not window.lay_flat_action.isEnabled()
    pick_face_toward(project, box, [1, 0, 0])
    window.refresh()
    assert window.lay_flat_action.isEnabled()
    project.select_face(box, [i for i in range(12) if normal_of(box, i)[2] > 0.9][0], add=True)
    window.refresh()
    assert not window.lay_flat_action.isEnabled()


def test_the_action_lays_the_face_flat_and_selects_the_model(make_window):
    window, project, box = window_with_box(make_window)
    face = pick_face_toward(project, box, [1, 0, 0])
    window.refresh()
    window.lay_flat_action.trigger()
    assert np.allclose(face_vertices(box, face)[:, 2], 0)
    assert project.selection == [box]
    assert not window.lay_flat_action.isEnabled()  # the face is no longer selected


def test_the_toolbar_has_the_action_and_the_project_list_menu_item_follows_it(make_window):
    window, project, box = window_with_box(make_window)
    assert window.lay_flat_action in window.toolbar_actions
    items = {a.data(): a for a in window.model_list.context_menu(0).actions()}
    assert not items["Lay flat"].isEnabled()
    face = pick_face_toward(project, box, [1, 0, 0])
    window.refresh()
    items = {a.data(): a for a in window.model_list.context_menu(0).actions()}
    assert items["Lay flat"].isEnabled()
    items["Lay flat"].trigger()
    assert np.allclose(face_vertices(box, face)[:, 2], 0)
