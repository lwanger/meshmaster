import numpy as np

from meshmaster.project import Project


def middle(model):
    v = model.mesh.vertices
    return (v.min(axis=0) + v.max(axis=0)) / 2


def off_center_box(project):
    box = project.add_shape("box", size=(2, 4, 6))
    project.move_to(x=5, y=-7, z=9)
    return box


def test_center_on_the_origin_puts_the_middle_at_zero_on_every_axis():
    project = Project.new()
    box = off_center_box(project)
    project.center_on_origin()
    assert np.allclose(middle(box), [0, 0, 0])


def test_center_on_one_axis_leaves_the_others():
    project = Project.new()
    box = off_center_box(project)
    project.center_on_origin(x=False, y=True, z=False)
    assert np.allclose(middle(box), [5, 0, 9])


def test_a_group_is_centered_as_one():
    project = Project.new()
    a = project.add_shape("box", size=(2, 2, 2))
    b = project.add_shape("box", size=(2, 2, 2))
    project.select([b])
    project.translate(x=10, y=20, z=30)
    project.group([a, b])
    project.select([a])
    project.center_on_origin()
    assert np.allclose(middle(a) + middle(b), [0, 0, 0])
    assert np.allclose(middle(b) - middle(a), [10, 20, 30])


def test_centering_is_one_undo_step_that_restores_exactly():
    project = Project.new()
    box = off_center_box(project)
    original = box.mesh.vertices.copy()
    depth = len(project._undo)
    project.center_on_origin()
    assert len(project._undo) == depth + 1
    project.undo()
    assert np.array_equal(box.mesh.vertices, original)


def test_a_plane_alone_is_moved_to_the_origin():
    project = Project.new()
    plane = project.add_plane("z", 4)
    project.select_planes([plane])
    project.center_on_origin()
    assert np.allclose(plane.origin, [0, 0, 0])


# ---- the window

def test_the_center_action_follows_the_selection_and_centers(make_window):
    project = Project.new()
    box = off_center_box(project)
    window = make_window(project)
    project.select([])
    window.refresh()
    assert not window.center_action.isEnabled()
    assert window.center_action in window.toolbar_actions
    project.select([box])
    window.refresh()
    assert window.center_action.isEnabled()
    assert all(a.isEnabled() for a in window.center_axis_actions.values())
    window.center_action.trigger()
    assert np.allclose(middle(box), [0, 0, 0])


def test_the_axis_only_actions_leave_the_other_axes(make_window):
    project = Project.new()
    box = off_center_box(project)
    window = make_window(project)
    window.center_axis_actions["y"].trigger()
    assert np.allclose(middle(box), [5, 0, 9])


def test_c_is_the_shortcut_and_no_other_action_uses_it(make_window):
    window = make_window(Project.new())
    keys = [key for name, key in window.keyboard_shortcuts()]
    assert keys.count("C") == 1
    assert window.center_action.shortcut().toString() == "C"
