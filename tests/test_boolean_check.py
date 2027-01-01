"""The kernel can lose a whole part where surfaces almost touch, and call it done. Nothing may be lost silently."""
import math

import numpy as np
import pytest
from smlibpy import Mesh, ModelingError

from meshmaster import booleans, faces
from meshmaster.boolean_check import apart, kept
from meshmaster.project import Project


def ball(project, at, size, turn):
    shape = project.add_shape("sphere", diameter=10, segments=64)
    project.resize_to(*size, keep_proportions=False, on=shape)
    project.rotate("z", turn, on=shape)
    project.move_to(*at, on=shape)
    return shape


def leg_and_hip():
    """A dog's front leg and paw, and a thigh that comes within a hair of the leg."""
    project = Project.new()
    project.set_unit("millimeter")
    low, high, thick, thin = (9, -13.4, 6.6), (8, -6.2, 27), 13.5, 10.5
    way = [low[k] - high[k] for k in range(3)]
    long = math.dist(low, high)
    leg = project.add_shape("capsule", diameter=thick, length=long + thick, segments=48)
    project.move_to(x=0, y=0, z=long / 2, on=leg)
    project.taper(thin / thick, axis="z", curve="smooth", on=leg)
    project.rotate("y", math.degrees(math.acos(way[2] / long)), about="origin", on=leg)
    project.rotate("z", math.degrees(math.atan2(way[1], way[0])), about="origin", on=leg)
    project.translate(*high, on=leg)
    paw = ball(project, (9.3, -16.5, 4.1), (12, 15, 8.8), 5)
    thigh = ball(project, (14, 5, 10.5), (15, 25, 22), 8)
    middle = project.add_plane("x", 0)  # the kernel gets it right on one side and wrong on the other
    return project, *project.mirror(plane=middle, on=[leg, paw, thigh])


def box(low, high):
    project = Project.new()
    shape = project.add_shape("box", size=tuple(h - l for l, h in zip(low, high)))
    project.move_to(*[(l + h) / 2 for l, h in zip(low, high)], on=shape)
    return shape.mesh


A, B = box((0, 0, 0), (2, 2, 2)), box((1, 0.5, 0.5), (4, 1.5, 1.5))
FAR, SMALL = box((10, 0, 0), (11, 1, 1)), box((0.5, 0.5, 0.5), (1, 1, 1))
NOTHING = Mesh(np.zeros((0, 3)), np.zeros((0, 3), dtype=int))


def test_joining_parts_that_almost_touch_loses_none_of_them():
    project, leg, paw, thigh = leg_and_hip()
    low = min(m.bounds[0][1] for m in (leg, paw, thigh))
    high = max(m.bounds[1][2] for m in (leg, paw, thigh))
    most = leg.volume + paw.volume + thigh.volume

    joined = project.boolean("union", on=[leg, paw, thigh])

    assert joined.bounds[0][1] == pytest.approx(low, abs=1e-3)  # the paw is there
    assert joined.bounds[1][2] == pytest.approx(high, abs=1e-3)  # and the top of the leg
    assert 0.9 * most < joined.volume < most
    assert project.is_watertight(joined)


@pytest.mark.parametrize("operation, result", [
    ("union", A + B), ("difference", A - B), ("intersection", A & B)])
def test_a_right_answer_is_accepted(operation, result):
    assert kept(operation, A, B, result)


@pytest.mark.parametrize("operation, a, b, result", [
    ("union", A, SMALL, A),  # the small one is inside
    ("union", SMALL, A, A),
    ("difference", A, FAR, A),
    ("difference", SMALL, A, NOTHING),
    ("intersection", A, SMALL, SMALL),
    ("intersection", A, FAR, NOTHING)])
def test_an_answer_that_is_one_of_the_models_or_nothing_can_be_right(operation, a, b, result):
    assert kept(operation, a, b, result)


@pytest.mark.parametrize("operation, a, b, result", [
    ("union", A, B, A), ("union", A, B, B), ("union", A, FAR, FAR), ("union", A, B, NOTHING),
    ("difference", A, FAR, NOTHING), ("difference", A, B, NOTHING), ("difference", A, SMALL, A),
    ("intersection", A, SMALL, NOTHING)])
def test_an_answer_that_lost_a_part_is_noticed(operation, a, b, result):
    assert not kept(operation, a, b, result)


def test_a_lost_part_of_a_model_in_several_parts_is_noticed():
    several = booleans._together(A, FAR)
    assert kept("union", several, B, booleans._together(A + B, FAR))
    assert not kept("union", several, B, A + B)


def test_apart_is_only_for_models_that_share_nothing():
    assert apart(A, FAR)
    assert not apart(A, B)
    assert not apart(A, SMALL) and not apart(SMALL, A)


def test_models_that_share_nothing_are_combined_even_when_the_kernel_loses_one(monkeypatch):
    monkeypatch.setattr(booleans, "_KERNEL", {"union": lambda a, b: a, "difference": lambda a, b: NOTHING})

    joined = booleans.combine("union", [A], [FAR])
    cut = booleans.combine("difference", [A], [FAR])

    assert joined.volume == pytest.approx(9) and joined.is_closed()
    assert cut.volume == pytest.approx(8)


def test_a_part_lost_every_way_is_refused_not_returned(monkeypatch):
    def refuse(*_):
        raise ModelingError("no")
    monkeypatch.setattr(booleans, "_KERNEL", {"union": lambda a, b: A})
    monkeypatch.setattr(booleans, "_on_solids", refuse)

    with pytest.raises(ValueError, match="could not be combined cleanly"):
        booleans.combine("union", [A], [B])


def heart(thick=2.4, across=9.6):
    """A heart-shaped tag with a loop: a square on its corner and two round lobes, their flat faces exactly flush."""
    project = Project.new()
    project.set_unit("millimeter")
    parts = [project.add_shape("box", size=(across, thick, across))]
    project.move_to(0, 0, 0, on=parts[0])
    project.rotate("y", 45, about="origin", on=parts[0])
    for x in (-3.394, 3.394):
        lobe = project.add_shape("cylinder", diameter=across, height=thick, segments=64)
        project.rotate("x", 90, on=lobe)
        project.move_to(x, 0, 3.394, on=lobe)
        parts.append(lobe)
    loop = project.add_shape("torus", ring_diameter=3.4, thickness=1.5, segments=32)
    project.rotate("y", 90, on=loop)
    project.move_to(0, 0, 8, on=loop)
    return [p.mesh for p in parts + [loop]]


def test_flush_faces_do_not_bring_the_process_down():
    # VTK's intersection filter crashed here (an access violation, 2026-12-31), and with it the worker process
    square, left, right, _ = heart()
    assert not apart(booleans._pair("union", square, left), right)


def test_shapes_with_flush_faces_are_joined():
    parts = heart()
    joined = booleans.combine("union", parts[:1], parts[1:])
    assert faces.is_closed(joined)
    assert joined.volume == pytest.approx(408.95, abs=0.5)
