"""Bend, taper and twist (ticket 35)."""
import numpy as np
import pytest

from meshmaster.project import Project
from meshmaster.reshape import Reshape, cut


@pytest.fixture
def project():
    return Project.new()


def bar(project, height=20, size=2):
    return project.add_shape("box", size=(size, size, height))  # it stands on z = 0


def bounds(model):
    return model.mesh.vertices.min(axis=0), model.mesh.vertices.max(axis=0)


def open_edges(triangles):
    edges = np.sort(np.vstack([triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [2, 0]]]), axis=1)
    return int((np.unique(edges, axis=0, return_counts=True)[1] != 2).sum())


SHAPES = [("box", {"size": (2, 3, 20)}), ("cylinder", {"diameter": 4, "height": 20}), ("sphere", {"diameter": 8}),
          ("tube", {"height": 20}), ("torus", {}), ("cone", {"height": 9})]


@pytest.mark.parametrize("kind, sizes", SHAPES)
@pytest.mark.parametrize("change", [("bend", 12), ("taper", 0.4), ("twist", 200)])
@pytest.mark.parametrize("part", [None, (0.2, 0.7)])
def test_every_reshape_keeps_a_closed_model_closed(project, kind, sizes, change, part):
    model = project.add_shape(kind, **sizes)
    getattr(project, change[0])(change[1], axis="z", part=part)
    assert open_edges(np.asarray(model.mesh.triangles)) == 0 and model.volume > 0
    assert project.is_watertight(model)


@pytest.mark.parametrize("kind, sizes", SHAPES)
def test_cutting_triangles_does_not_change_the_surface(project, kind, sizes):
    mesh = project.add_shape(kind, **sizes).mesh
    vertices, triangles = np.asarray(mesh.vertices), np.asarray(mesh.triangles)
    low, high = vertices[:, 2].min(), vertices[:, 2].max()
    more = cut(vertices, triangles, Reshape("bend", 90, 2, low + 0.1, high - 0.3, (0, 0, 0), (1, 0, 0)))

    def areas(v, t):
        return np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1) / 2

    assert areas(*more).sum() == pytest.approx(areas(vertices, triangles).sum())
    assert areas(*more).min() > 0


def test_a_quarter_bend_makes_a_quarter_circle(project):
    model = bar(project)
    project.bend(90, toward="right")
    low, high = bounds(model)
    radius = 20 / (np.pi / 2)
    assert high[0] == pytest.approx(radius) and high[2] == pytest.approx(radius + 1, abs=0.01)
    assert low == pytest.approx([-1, -1, 0], abs=1e-6)  # the bottom has not moved
    assert model.volume == pytest.approx(80, rel=0.01)


def test_a_negative_bend_goes_the_other_way_and_toward_can_be_any_side(project):
    first, second = bar(project), bar(project)
    project.bend(-90, toward="right", on=first)
    project.bend(90, toward="left", on=second)
    assert np.allclose(bounds(first), bounds(second))
    third = bar(project)
    project.bend(90, toward="back", on=third)
    assert bounds(third)[1][1] > 10
    with pytest.raises(ValueError, match="toward an end"):
        project.bend(90, toward="top", on=third)


@pytest.mark.parametrize("change", [("bend", 60), ("taper", 0.5), ("twist", 90)])
def test_what_is_held_stays_where_it_is(project, change):
    for hold, height in (("start", 0), ("end", 20), ("middle", 10)):
        model = bar(project)
        before = np.asarray(model.mesh.vertices)
        plan = project.plan_reshape(*change, hold=hold)
        ring = np.array([[1, 1, height], [-1, 1, height], [1, -1, height]], dtype=float)
        assert plan.move(ring) == pytest.approx(ring)
        far = 0 if height else 20
        corner = np.array([[1, 1, far]], dtype=float)
        assert not np.allclose(plan.move(corner), corner)
        assert np.array_equal(before, model.mesh.vertices)


def test_a_taper_sizes_the_far_end(project):
    model = bar(project)
    project.taper(0.5)
    top = model.mesh.vertices[np.isclose(model.mesh.vertices[:, 2], 20)]
    assert np.abs(top[:, :2]).max() == pytest.approx(0.5)
    assert bounds(model)[1][0] == pytest.approx(1)
    assert model.volume == pytest.approx(20 * (4 + 1 + 2) / 3)


def test_part_of_the_length_leaves_the_rest_straight(project):
    model = bar(project)
    project.bend(90, toward="right", part=(0.5, 1))
    v = np.asarray(model.mesh.vertices)
    assert np.abs(v[v[:, 2] <= 10][:, 1]).max() == pytest.approx(1) and bounds(model)[1][0] > 5
    assert v[v[:, 2] < 5][:, 0].min() == pytest.approx(-1) and v[v[:, 2] < 5][:, 0].max() == pytest.approx(1)
    straight = bar(project)
    project.taper(0.5, part=(0.25, 0.5), curve="straight")
    v = np.asarray(straight.mesh.vertices)
    widest = {z: np.abs(v[np.isclose(v[:, 2], z)][:, 0]).max() for z in (0, 5, 10, 20)}
    assert widest == pytest.approx({0: 1, 5: 1, 10: 0.5, 20: 0.5})
    assert set(v[:, 2].round(6)) == {0, 5, 10, 20}


def test_several_models_are_reshaped_as_one(project):
    low = project.add_shape("box", size=(2, 2, 10))
    high = project.add_shape("box", size=(2, 2, 10))
    project.translate(z=10, on=high)
    project.select([low, high])
    project.bend(90, toward="right")
    one = bar(project)
    project.bend(90, toward="right", on=one)
    assert bounds(high)[1][0] == pytest.approx(bounds(one)[1][0])
    assert low.volume + high.volume == pytest.approx(one.volume, rel=1e-3)


def test_each_is_one_undo_step(project):
    model = bar(project)
    before = np.array(model.mesh.vertices)
    for change in (lambda: project.bend(30), lambda: project.taper(2), lambda: project.twist(45)):
        change()
        assert not np.array_equal(before, project.models[0].mesh.vertices)
        project.undo()
        assert np.array_equal(before, project.models[0].mesh.vertices)


def test_triangles_are_added_only_where_needed_and_can_be_left_out(project):
    model = bar(project)
    project.bend(90, add_triangles=False)
    assert len(model.mesh.triangles) == 12
    project.undo()
    project.bend(10, on=project.models[0])
    few = len(project.models[0].mesh.triangles)
    project.undo()
    project.bend(90, on=project.models[0])
    assert 12 < few < len(project.models[0].mesh.triangles) < 600
    ball = project.add_shape("sphere", segments=200)
    count = len(ball.mesh.triangles)
    project.twist(60, axis="z")
    assert len(ball.mesh.triangles) == count  # it was fine enough already


def test_a_bend_that_would_fold_into_itself_is_refused_with_the_most_it_can_be(project):
    model = project.add_shape("box", size=(10, 10, 10))
    before = np.array(model.mesh.vertices)
    with pytest.raises(ValueError, match=r"too sharp.* 113 degrees"):
        project.bend(170, axis="z")
    project.bend(113, axis="z")
    project.undo()
    assert np.array_equal(before, project.models[0].mesh.vertices)


@pytest.mark.parametrize("call", ["bend(400)", "taper(0)", "taper(-1)", "twist(5000)", "bend(10, axis='q')",
                                  "bend(10, hold='top')", "taper(2, part=(0.5, 0.5))", "twist(10, part=(0, 2))",
                                  "bend(float('nan'))"])
def test_values_that_make_no_sense_are_refused(project, call):
    project.add_shape("box", size=(1, 1, 30))
    with pytest.raises(ValueError):
        eval(f"project.{call}")
    assert len(project.models[0].mesh.triangles) == 12


def test_nothing_selected_is_refused(project):
    with pytest.raises(ValueError, match="Select"):
        project.bend(10)


def test_the_longest_way_is_guessed(project):
    project.add_shape("box", size=(30, 2, 3))
    plan = project.plan_reshape("bend", 10)
    assert plan.axis == 0 and plan.toward == (0, 1, 0)


def test_a_script_can_use_them(project):
    project.run_source("arm = project.add_shape('cylinder', diameter=4, height=30)\n"
                       "project.taper(0.6)\nproject.bend(45, toward='right')\nproject.twist(20, on=arm)")
    assert bounds(project.models[0])[1][0] > 5


def creases(mesh):
    """The angles between triangles that share a side, in degrees, where they are not the edges of the shape."""
    v, t = np.asarray(mesh.vertices), np.asarray(mesh.triangles)
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    edges = np.sort(np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    order = np.lexsort(edges.T)
    pair = np.tile(np.arange(len(t)), 3)[order].reshape(-1, 2)
    return np.degrees(np.arccos(np.clip((n[pair[:, 0]] * n[pair[:, 1]]).sum(axis=1), -1, 1)))


def test_a_twisted_box_has_smooth_sides(project):
    model = project.add_shape("box", size=(20, 20, 40))
    project.twist(90)
    angles = creases(model.mesh)
    assert np.percentile(angles[angles < 45], 99) < 10  # it was near 45 with triangles added only along the length
    assert len(model.mesh.triangles) < 8000


def test_the_middle_held_tapers_both_ends_the_same(project):
    model = bar(project)
    project.taper(0.5, hold="middle")
    v = np.asarray(model.mesh.vertices)
    widest = {z: np.abs(v[np.isclose(v[:, 2], z)][:, 0]).max() for z in (0, 10, 20)}
    assert widest == pytest.approx({0: 0.5, 10: 1, 20: 0.5})


@pytest.mark.parametrize("factor", [0.4, 2.0])
@pytest.mark.parametrize("hold", ["start", "end", "middle"])
def test_a_taper_can_curve(project, factor, hold):
    halfway = {}
    for curve in ("straight", "smooth", "bulge", "hollow"):
        model = bar(project)
        project.taper(factor, hold=hold, curve=curve)
        v = np.asarray(model.mesh.vertices)
        assert open_edges(np.asarray(model.mesh.triangles)) == 0
        for end in (0, 20):
            size = 1 if (hold, end) in (("start", 0), ("end", 20)) else factor
            assert np.abs(v[np.isclose(v[:, 2], end)][:, 0]).max() == pytest.approx(size)
        plan = project.plan_reshape("taper", factor, hold=hold, curve=curve)
        halfway[curve] = plan.move(np.array([[1.0, 0, 5.0]]))[0, 0]
        count = len(model.mesh.triangles)
        assert count <= 28 if curve == "straight" else count > 28
    assert halfway["hollow"] < halfway["straight"] < halfway["bulge"]


def test_part_of_a_taper_or_twist_blends_into_the_rest(project):
    for kind, amount in (("taper", 0.5), ("twist", 60)):
        bar(project)
        smooth = project.plan_reshape(kind, amount, part=(0.25, 0.75))
        assert smooth.curve == "smooth" and project.plan_reshape(kind, amount).curve == "straight"
        near = smooth.move(np.array([[1.0, 0, 5.0], [1.0, 0, 5.1]]))
        assert np.abs(near[1, :2] - near[0, :2]).max() < 0.002
    with pytest.raises(ValueError, match="curve"):
        project.twist(10, curve="bulge")
