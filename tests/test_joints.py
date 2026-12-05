"""Splitting with joints: round pegs with matching holes, or a dovetail that slides together. The pieces are
exact solids, so volumes can be checked closely."""
import math

import pytest

from meshmaster import joints, solids
from meshmaster.project import Project

R, L, C = 0.1, 0.2, 0.02
PEGS = {"kind": "pegs", "count": 2, "diameter": 2 * R, "length": L, "clearance": C}
SIZE = (2.0, 1.5, 1.0)  # x from -1 to 1, y from -0.75 to 0.75, z from 0 to 1: cut at x = 0 is 1.5 by 1
VOLUME = 3.0


def box_project(size=SIZE):
    project = Project.new()
    box = project.add_shape("box", size=size)
    plane = project.add_plane("x", 0.0)
    project.select([box])
    return project, box, plane


def parts(project):
    low = next(m for m in project.models if m.name.endswith(" low"))
    high = next(m for m in project.models if m.name.endswith(" high"))
    return solids.solid_of(low.mesh).part, solids.solid_of(high.mesh).part


def overlap(low, high):
    shared = low.intersect(high)
    return 0.0 if shared is None else shared.volume


def test_pegs_add_volume_to_the_piece_above_and_holes_take_it_from_the_piece_below():
    project, box, plane = box_project()
    project.split(plane, joints=PEGS)
    low, high = parts(project)
    assert high.volume == pytest.approx(VOLUME / 2 + 2 * math.pi * R ** 2 * L, rel=1e-3)
    assert low.volume == pytest.approx(VOLUME / 2 - 2 * math.pi * (R + C) ** 2 * (L + C), rel=1e-3)


def test_the_pieces_fit_together_without_overlapping():
    project, box, plane = box_project()
    project.split(plane, joints=PEGS)
    low, high = parts(project)
    assert overlap(low, high) == pytest.approx(0.0, abs=1e-9)


def test_every_peg_lies_inside_the_cut_face_with_a_diameter_to_spare():
    project, box, plane = box_project()
    project.split(plane, joints=PEGS)
    _, high = parts(project)
    pegs = [f for f in high.faces() if f.geom_type == "cylinder"]
    assert len(pegs) == 2
    for peg in pegs:
        b = peg.bbox()
        assert b.min.x == pytest.approx(-L) and b.max.x == pytest.approx(0.0)  # standing on the cut, pointing down
        assert b.min.y >= -0.75 + 2 * R - 1e-9 and b.max.y <= 0.75 - 2 * R + 1e-9
        assert b.min.z >= 0 + 2 * R - 1e-9 and b.max.z <= 1 - 2 * R + 1e-9


def test_pegs_are_spread_along_the_longest_direction_of_the_cut():
    project, box, plane = box_project()
    project.split(plane, joints=PEGS)
    _, high = parts(project)
    centers = sorted(((f.bbox().min.y + f.bbox().max.y) / 2) for f in high.faces() if f.geom_type == "cylinder")
    assert centers == pytest.approx([-0.25, 0.25], abs=1e-6)


def test_the_pieces_are_remembered_solids_and_closed():
    project, box, plane = box_project()
    project.split(plane, joints=PEGS)
    for model in project.models:
        assert solids.known(model.mesh) is not None
        assert project.is_watertight(model)
    assert project.selection == project.models


def test_pegs_chosen_from_the_cut_when_not_given():
    project, box, plane = box_project()
    project.split(plane, joints={"kind": "pegs"})
    low, high = parts(project)
    assert high.volume > VOLUME / 2 and low.volume < VOLUME / 2
    assert overlap(low, high) == pytest.approx(0.0, abs=1e-9)
    [peg, _] = [f for f in high.faces() if f.geom_type == "cylinder"]
    assert (peg.bbox().max.y - peg.bbox().min.y) == pytest.approx(1.0 / 6, rel=1e-6)  # a sixth of the smaller side


@pytest.mark.parametrize("kind", ["pegs", "dovetail"])
def test_a_part_sized_block_in_millimeters_takes_the_default_joints(kind):
    project, box, plane = box_project(size=(40.0, 20.0, 20.0))
    project.unit = "millimeter"
    project.split(plane, joints={"kind": kind})
    low, high = parts(project)
    assert high.volume > 8000 and low.volume < 8000
    assert overlap(low, high) == pytest.approx(0.0, abs=1e-6)


def test_a_dovetail_adds_a_tab_and_cuts_a_slot_that_leaves_room():
    project, box, plane = box_project()
    width, depth = 0.5, 0.2
    project.split(plane, joints={"kind": "dovetail", "width": width, "depth": depth, "clearance": C})
    low, high = parts(project)
    neck = width / 2 - depth * math.tan(math.radians(15))
    tab = (neck + width / 2) * depth * 1.5  # runs the whole length of the cut, along y
    assert high.volume - VOLUME / 2 == pytest.approx(tab, rel=1e-3)
    assert VOLUME / 2 - low.volume > tab  # the slot is bigger than the tab by the clearance
    assert overlap(low, high) == pytest.approx(0.0, abs=1e-9)


def test_a_cut_too_small_for_the_pegs_is_refused_and_nothing_changes():
    project, box, plane = box_project()
    models, meshes = list(project.models), [m.mesh for m in project.models]
    with pytest.raises(ValueError, match="too small"):
        project.split(plane, joints={"kind": "pegs", "count": 2, "diameter": 0.4, "length": 0.2})
    assert project.models == models and [m.mesh for m in project.models] == meshes


def test_pegs_that_would_break_through_are_refused():
    project, box, plane = box_project()
    with pytest.raises(ValueError, match="break through"):
        project.split(plane, joints={"kind": "pegs", "count": 1, "diameter": 0.2, "length": 5.0})
    assert len(project.models) == 1


def test_a_dovetail_wider_than_the_cut_allows_is_refused():
    project, box, plane = box_project()
    with pytest.raises(ValueError, match=r"width 1.2 is too wide.*at most 0.627"):
        project.split(plane, joints={"kind": "dovetail", "width": 1.2, "depth": 0.2})
    assert len(project.models) == 1


def test_one_dovetail_is_the_default_and_a_count_of_one_gives_the_same_pieces():
    volumes = []
    for joints in ({"kind": "dovetail", "clearance": C}, {"kind": "dovetail", "count": 1, "clearance": C}):
        project, box, plane = box_project()
        project.split(plane, joints=joints)
        volumes.append([round(part.volume, 9) for part in parts(project)])
    assert volumes[0] == volumes[1]


def test_two_dovetails_add_twice_the_tab_and_fit_without_overlapping():
    project, box, plane = box_project()
    width, depth = 0.15, 0.1
    project.split(plane, joints={"kind": "dovetail", "count": 2, "width": width, "depth": depth, "clearance": C})
    low, high = parts(project)
    neck = width / 2 - depth * math.tan(math.radians(15))
    tab = (neck + width / 2) * depth * 1.5
    assert high.volume - VOLUME / 2 == pytest.approx(2 * tab, rel=1e-3)
    assert VOLUME / 2 - low.volume > 2 * tab
    assert overlap(low, high) == pytest.approx(0.0, abs=1e-9)


def test_two_dovetails_are_spread_evenly_across_the_cut():
    project, box, plane = box_project()
    project.split(plane, joints={"kind": "dovetail", "count": 2, "width": 0.15, "depth": 0.1, "clearance": C})
    _, high = parts(project)
    tips = [f.bbox() for f in high.faces() if f.bbox().min.x == pytest.approx(-0.1) and
            f.bbox().max.x == pytest.approx(-0.1)]  # the tabs' flat tips, 0.1 past the cut at x = 0
    middles = sorted(round((b.min.z + b.max.z) / 2, 6) for b in tips)
    assert middles == pytest.approx([1 / 3, 2 / 3])  # the cut runs along y, so the tabs are spread across z


def test_too_many_dovetails_for_their_width_are_refused_and_say_the_most_that_fits():
    project, box, plane = box_project()
    with pytest.raises(ValueError, match=r"3 dovetails 0.3 wide do not fit.*at most 0.127"):
        project.split(plane, joints={"kind": "dovetail", "count": 3, "width": 0.3, "depth": 0.1})
    assert len(project.models) == 1


@pytest.mark.parametrize("count", [0, 1.5])
def test_a_dovetail_count_must_be_a_whole_number(count):
    project, box, plane = box_project()
    with pytest.raises(ValueError, match="whole number"):
        project.split(plane, joints={"kind": "dovetail", "count": count})
    assert len(project.models) == 1


def tiny_box_project():
    """A 2 by 1 by 1 mm block cut at half its height: the default 0.2 mm clearance is most of a dovetail there."""
    project = Project.new()
    project.set_unit("millimeter")
    box = project.add_shape("box", size=(2.0, 1.0, 1.0))
    plane = project.add_plane("z", 0.5)
    project.select([box])
    return project, box, plane


@pytest.mark.parametrize("count, most", [(1, "0.11"), (2, "0.037")])
def test_a_clearance_too_big_for_the_dovetails_is_refused_and_says_the_most_that_fits(count, most):
    project, box, plane = tiny_box_project()
    with pytest.raises(ValueError, match=rf"clearance 0.2 is too big.*at most {most}"):
        project.split(plane, joints={"kind": "dovetail", "count": count})
    assert len(project.models) == 1


@pytest.mark.parametrize("count, most", [(1, 0.11), (2, 0.037)])
def test_the_clearance_suggested_for_a_small_part_works(count, most):
    project, box, plane = tiny_box_project()
    project.split(plane, joints={"kind": "dovetail", "count": count, "clearance": most})
    low, high = parts(project)
    assert overlap(low, high) == pytest.approx(0.0, abs=1e-9)


def test_a_dovetail_much_narrower_than_its_clearance_is_refused():
    project, box, plane = box_project()
    with pytest.raises(ValueError, match=r"width 0.05 is too narrow for the clearance 0.02.*at least 0.08"):
        project.split(plane, joints={"kind": "dovetail", "width": 0.05, "depth": 0.02, "clearance": C})
    assert len(project.models) == 1


@pytest.mark.parametrize("count", [1, 2, 3])
def test_automatic_dovetails_fit_a_printable_part(count):
    project = Project.new()
    project.set_unit("millimeter")
    box = project.add_shape("box", size=(40.0, 20.0, 20.0))
    plane = project.add_plane("z", 10.0)
    pieces = project.split(plane, on=box, joints={"kind": "dovetail", "count": count})
    assert len(pieces) == 2 and all(project.is_watertight(p) for p in pieces)
    low, high = parts(project)
    assert overlap(low, high) == pytest.approx(0.0, abs=1e-6)


def thin_box_project():
    """A 2 by 2 by 1 block cut across at half its height: the automatic dovetail is too deep for the 0.5 below."""
    project = Project.new()
    box = project.add_shape("box", size=(2.0, 2.0, 1.0))
    plane = project.add_plane("z", 0.5)
    project.select([box])
    return project, box, plane


def test_an_automatic_dovetail_depth_is_made_shallow_enough_for_the_piece_below():
    project, box, plane = thin_box_project()
    project.split(plane, joints={"kind": "dovetail", "clearance": C})
    low, high = parts(project)
    assert high.volume > 2.0 > low.volume
    assert overlap(low, high) == pytest.approx(0.0, abs=1e-9)


def test_a_dovetail_depth_too_deep_for_the_piece_below_says_the_most_that_fits():
    project, box, plane = thin_box_project()
    with pytest.raises(ValueError, match=r"depth 0.5 is too deep.*0.5 thick.*at most 0.32"):
        project.split(plane, joints={"kind": "dovetail", "depth": 0.5, "clearance": C})
    assert len(project.models) == 1


def test_joints_need_both_pieces():
    project, box, plane = box_project()
    with pytest.raises(ValueError, match="both pieces"):
        project.split(plane, keep="above", joints=PEGS)


def test_it_is_one_undo_step():
    project, box, plane = box_project()
    project.split(plane, joints=PEGS)
    assert len(project.models) == 2
    project.undo()
    assert project.models == [box] and box.mesh.volume == pytest.approx(VOLUME)
    project.redo()
    assert len(project.models) == 2


def test_a_plane_that_misses_the_model_leaves_it_as_it_is():
    project, box, _ = box_project()
    far = project.add_plane("x", 5.0)
    with pytest.raises(ValueError, match="does not cut"):
        project.split(far, joints=PEGS)
    assert project.models == [box]


def test_the_default_clearance_is_a_fifth_of_a_millimeter_in_the_project_unit():
    assert joints.normalized({"kind": "pegs"}, "millimeter")["clearance"] == pytest.approx(0.2)
    assert joints.normalized({"kind": "pegs"}, "centimeter")["clearance"] == pytest.approx(0.02)
    assert joints.normalized({"kind": "pegs"}, "inch")["clearance"] == pytest.approx(0.2 / 25.4)


def test_the_pieces_with_joints_survive_save_and_open(tmp_path):
    project, box, plane = box_project()
    project.split(plane, joints=PEGS)
    project.save(tmp_path / "p.meshmaster")
    opened = Project.open(tmp_path / "p.meshmaster")
    assert all(solids.known(m.mesh) is not None for m in opened.models)


def test_a_round_model_can_be_joined_too():
    project = Project.new()
    cylinder = project.add_shape("cylinder", diameter=2.0, height=1.0)
    plane = project.add_plane("z", 0.5)
    project.select([cylinder])
    project.split(plane, joints={"kind": "pegs", "diameter": 0.2, "length": 0.2, "clearance": C})
    low, high = parts(project)
    assert overlap(low, high) == pytest.approx(0.0, abs=1e-9)
    assert high.volume > low.volume
