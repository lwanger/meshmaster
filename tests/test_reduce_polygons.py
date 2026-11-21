"""Ticket 45: reduce the triangles of models while keeping their shape, as one undo step."""
import numpy as np
import pytest

from meshmaster.decimate import reduce_mesh, reduction_for
from meshmaster.project import Project


def sphere_project(diameter=20.0):
    project = Project.new()
    sphere = project.add_shape("sphere", diameter=diameter, name="Ball")
    project.select(sphere)
    return project, sphere


def test_keep_half_removes_about_half_the_triangles():
    project, ball = sphere_project()
    before = project.polygon_count(ball)
    project.reduce_polygons(keep=0.5)
    assert abs(project.polygon_count(ball) - before / 2) <= before * 0.02


def test_a_count_gives_about_that_many_triangles():
    project, ball = sphere_project()
    project.reduce_polygons(count=200)
    assert abs(project.polygon_count(ball) - 200) <= 10


def test_the_default_keeps_half():
    project, ball = sphere_project()
    before = project.polygon_count(ball)
    project.reduce_polygons()
    assert abs(project.polygon_count(ball) - before / 2) <= before * 0.02


def test_a_reduced_closed_model_stays_closed_and_keeps_its_volume_roughly():
    project, ball = sphere_project()
    volume = ball.volume
    project.reduce_polygons(keep=0.5)
    assert project.is_watertight(ball)
    assert ball.volume == pytest.approx(volume, rel=0.03)


def test_a_sphere_keeps_its_roundness():
    project, ball = sphere_project(diameter=20)
    project.reduce_polygons(keep=0.5)
    radii = np.linalg.norm(ball.mesh.vertices - ball.mesh.vertices.mean(axis=0), axis=1)
    assert radii.max() - radii.min() < 0.5  # every vertex still about 10 from the middle


def test_undo_restores_the_same_triangles():
    project, ball = sphere_project()
    original = np.asarray(ball.mesh.triangles).copy()
    project.reduce_polygons(keep=0.5)
    project.undo()
    assert np.array_equal(np.asarray(ball.mesh.triangles), original)


def test_it_is_one_undo_step_for_several_models():
    project, ball = sphere_project()
    other = project.add_shape("sphere", diameter=10, name="Other")
    project.select([ball, other])
    project.reduce_polygons(keep=0.5)
    project.undo()
    assert project.polygon_count(ball) == 960 and project.polygon_count(other) > 0
    project.redo()
    assert project.polygon_count(ball) < 960


def test_a_count_not_below_the_current_count_is_refused_and_changes_nothing():
    project, ball = sphere_project()
    before = project.polygon_count(ball)
    with pytest.raises(ValueError, match="not more than"):
        project.reduce_polygons(count=before * 2)
    assert project.polygon_count(ball) == before


@pytest.mark.parametrize("keep", [0, 1, 1.5, -0.2])
def test_keep_must_be_between_0_and_1(keep):
    with pytest.raises(ValueError, match="keep must be"):
        reduction_for(100, keep=keep)


def test_keep_and_count_together_are_refused():
    with pytest.raises(ValueError, match="not both"):
        reduction_for(100, keep=0.5, count=10)


def test_nothing_selected_is_refused():
    project = Project.new()
    with pytest.raises(ValueError, match="nothing selected"):
        project.reduce_polygons(keep=0.5)


def test_the_input_mesh_is_not_changed_by_reduce_mesh():
    project, ball = sphere_project()
    before = np.asarray(ball.mesh.triangles).copy()
    reduce_mesh(ball.mesh, keep=0.5)
    assert np.array_equal(np.asarray(ball.mesh.triangles), before)


def test_a_box_with_flat_faces_reduces_hard_without_changing_its_shape():
    project = Project.new()
    box = project.add_shape("box", size=(10, 10, 10), name="Box")
    project.select(box)
    project.reduce_polygons(keep=0.5)
    assert project.is_watertight(box)
    low, high = box.mesh.vertices.min(axis=0), box.mesh.vertices.max(axis=0)
    assert np.allclose(high - low, 10)


def test_a_count_that_would_move_the_surface_too_far_is_refused_and_changes_nothing():
    project, ball = sphere_project()
    before = project.polygon_count(ball)
    with pytest.raises(ValueError, match="would move the surface"):
        project.reduce_polygons(keep=0.1, tolerance=0.1)
    assert project.polygon_count(ball) == before


def test_a_closed_model_is_never_opened_by_a_reduction():
    project, ball = sphere_project()
    with pytest.raises(ValueError, match="open the surface"):
        project.reduce_polygons(count=1)
    assert project.polygon_count(ball) == 960


def test_a_tolerance_refuses_a_reduction_that_moves_the_surface_further():
    project, ball = sphere_project()
    with pytest.raises(ValueError, match="would move the surface"):
        project.reduce_polygons(keep=0.1, tolerance=0.05)
    project.reduce_polygons(keep=0.5, tolerance=1.0)
    assert project.polygon_count(ball) < 960


def test_without_a_tolerance_the_reduction_is_not_limited_by_movement():
    project, ball = sphere_project()
    project.reduce_polygons(keep=0.1)
    assert project.polygon_count(ball) < 200



def test_a_count_with_several_models_is_the_total_shared_out_among_them():
    project = Project.new()
    big = project.add_shape("sphere", diameter=20, name="Big")
    small = project.add_shape("sphere", diameter=10, name="Small")
    project.select([big, small])
    project.reduce_polygons(count=300)
    total = project.polygon_count(big) + project.polygon_count(small)
    assert abs(total - 300) <= 20
    assert abs(project.polygon_count(big) - project.polygon_count(small)) <= 2  # equal models, equal shares


def test_a_total_count_not_below_the_models_together_is_refused():
    project = Project.new()
    a = project.add_shape("sphere", diameter=20, name="A")
    b = project.add_shape("sphere", diameter=10, name="B")
    project.select([a, b])
    with pytest.raises(ValueError, match="together"):
        project.reduce_polygons(count=5000)
    assert project.polygon_count(a) == 960


def test_a_cone_reduces_a_long_way_and_stays_closed():
    project = Project.new()
    cone = project.add_shape("cone", diameter=20, height=30, name="Cone")
    project.select(cone)
    project.reduce_polygons(keep=0.1)
    assert project.polygon_count(cone) <= 10
    assert project.is_watertight(cone)
