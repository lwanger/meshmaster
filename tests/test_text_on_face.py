"""Ticket 39, Place on face: text lies on a picked face, reads upright, sinks or rises by an offset, and can join or
cut the model it is on."""
import numpy as np
import pytest

from meshmaster import faces
from meshmaster.project import Project


def normal_of(model, index):
    v = model.mesh.vertices[model.mesh.triangles[index]]
    n = np.cross(v[1] - v[0], v[2] - v[0])
    return n / np.linalg.norm(n)


def pick(project, model, direction):
    direction = np.asarray(direction, dtype=float)
    for i in range(len(model.mesh.triangles)):
        if np.dot(normal_of(model, i), direction) > 0.999:
            project.select_face(model, i)
            return project.face_selection[0]
    raise AssertionError("no face that way")


def block():
    project = Project.new()
    box = project.add_shape("box", size=(60, 30, 10), name="Block")
    project.select([box])
    project.translate(x=100, y=50, z=20)  # off the origin, so placing really has to find the face
    return project, box


def bounds(model):
    v = np.asarray(model.mesh.vertices, dtype=float)
    return v.min(axis=0), v.max(axis=0)


def test_text_on_the_top_face_lies_flat_on_it_and_reads_along_x():
    project, box = block()
    top = bounds(box)[1][2]
    face = pick(project, box, [0, 0, 1])
    text = project.add_text("HELLO", size=8, depth=2, on_face=face)
    low, high = bounds(text)
    assert low[2] == pytest.approx(top) and high[2] == pytest.approx(top + 2)   # stands on the face, outward
    assert (low[1] + high[1]) / 2 == pytest.approx(50, abs=0.6)                  # centered on the face
    assert (low[0] + high[0]) / 2 == pytest.approx(100, abs=0.6)
    assert (high[0] - low[0]) > (high[1] - low[1])                                # reads along x, letters upright (+Y)


def test_text_on_a_side_face_stands_upright_and_reads_left_to_right_seen_from_outside():
    project, box = block()
    face = pick(project, box, [0, -1, 0])  # the front face
    low_box, _ = bounds(box)
    text = project.add_text("HELLO", size=8, depth=2, on_face=face)
    low, high = bounds(text)
    assert high[1] == pytest.approx(low_box[1]) and low[1] == pytest.approx(low_box[1] - 2)  # sticks out toward -Y
    assert (high[2] - low[2]) == pytest.approx(8, abs=0.3)                                    # capitals up the face (O overshoots)
    assert (high[0] - low[0]) > (high[2] - low[2])                                           # reads along x
    right = pick(project, box, [1, 0, 0])
    on_right = project.add_text("HI", size=8, depth=2, on_face=right)
    r_low, r_high = bounds(on_right)
    assert (r_high[1] - r_low[1]) > 5 and (r_high[2] - r_low[2]) == pytest.approx(8, abs=0.1)  # reads along y


def test_offset_sinks_the_text_in_and_shift_and_spin_move_it_on_the_face():
    project, box = block()
    top = bounds(box)[1][2]
    face = pick(project, box, [0, 0, 1])
    sunk = project.add_text("HI", size=8, depth=3, on_face=face, offset=-3)
    assert bounds(sunk)[1][2] == pytest.approx(top) and bounds(sunk)[0][2] == pytest.approx(top - 3)
    shifted = project.add_text("HI", size=8, depth=1, on_face=face, shift=(10, -5))
    low, high = bounds(shifted)
    assert (low[0] + high[0]) / 2 == pytest.approx(110, abs=0.6) and (low[1] + high[1]) / 2 == pytest.approx(45, abs=0.6)
    spun = project.add_text("HELLO", size=8, depth=1, on_face=face, spin=90)
    s_low, s_high = bounds(spun)
    assert (s_high[1] - s_low[1]) > (s_high[0] - s_low[0])  # turned a quarter: now reads along y


def test_cut_sinks_the_letters_into_the_model_and_keeps_its_name_color_and_one_undo_step():
    project, box = block()
    face = pick(project, box, [0, 0, 1])
    before = box.volume
    triangles = len(box.mesh.triangles)
    result = project.add_text("HELLO", size=8, depth=2, on_face=face, offset=-2, operation="cut")
    assert result is box and project.models == [box]
    assert box.volume < before and faces.is_closed(box.mesh) and len(box.mesh.triangles) > triangles
    assert box.name == "Block" and project.selection == [box]
    project.undo()
    assert box.volume == pytest.approx(before) and len(box.mesh.triangles) == triangles


def test_join_raises_letters_from_the_face():
    project, box = block()
    face = pick(project, box, [0, 0, 1])
    before, top = box.volume, bounds(box)[1][2]
    project.add_text("HELLO", size=8, depth=2, on_face=face, operation="join")
    assert box.volume > before and bounds(box)[1][2] == pytest.approx(top + 2)
    assert faces.is_closed(box.mesh) and len(project.models) == 1


def test_join_with_letters_that_only_touch_the_face_still_works():
    """Letters standing exactly on the face share its plane: a hard case for triangle booleans."""
    project, box = block()
    face = pick(project, box, [0, 0, 1])
    project.add_text("It's... 0.5", size=6, depth=1.5, on_face=face, operation="join")
    assert faces.is_closed(box.mesh)


def test_errors():
    project, box = block()
    face = pick(project, box, [0, 0, 1])
    with pytest.raises(ValueError, match="operation"):
        project.add_text("A", on_face=face, operation="melt")
    with pytest.raises(ValueError, match="on_face"):
        project.add_text("A", operation="cut")                       # join and cut need a face
    with pytest.raises(ValueError, match="position"):
        project.add_text("A", on_face=face, position=(1, 2, 3))     # the face decides where it goes
    assert project.models == [box]


@pytest.mark.parametrize("direction", [[0, 0, 1], [0, -1, 0], [1, 0, 0]])
@pytest.mark.parametrize("offset", [0.0, -0.05, -0.75])
def test_join_and_cut_work_for_the_offsets_that_touch_the_face_exactly(direction, offset):
    """Found by hand: Join with offset 0 or -0.05 and plain 'Text' was refused ('could not be combined cleanly')."""
    for operation in ("join", "cut"):
        project = Project.new()
        box = project.add_shape("box", size=(30, 30, 30), name="Block")
        face = pick(project, box, direction)
        before = box.volume
        project.add_text("Text x", size=2, depth=0.75, on_face=face, offset=offset, shift=(0.5, 0.2),
                         operation=operation)
        assert faces.is_closed(box.mesh)
        if operation == "join":
            assert box.volume >= before - 1e-6 and (box.volume > before) == (offset > -0.75)
        else:
            assert box.volume <= before + 1e-6 and (box.volume < before) == (offset < 0)


def test_cutting_twice_in_a_row_stays_exact_and_works():
    project, box = block()
    face = pick(project, box, [0, 0, 1])
    project.add_text("One", size=4, depth=1, on_face=face, offset=-1, shift=(-12, 0), operation="cut")
    once = box.volume
    face = pick(project, box, [0, 0, 1])
    project.add_text("Two x", size=4, depth=1, on_face=face, offset=-1, shift=(12, 0), operation="cut")
    assert box.volume < once and faces.is_closed(box.mesh)


def test_the_radius_of_a_round_wall_is_found_from_a_picked_facet():
    project = Project.new()
    cylinder = project.add_shape("cylinder", diameter=1.54, height=0.73)
    project.select([cylinder])
    index = next(i for i in range(len(cylinder.mesh.triangles))
                 if np.dot(normal_of(cylinder, i), (1, 0, 0)) > 0.99)
    project.select_face(cylinder, index)
    wall = project.face_selection[0]

    assert faces.wall_radius(*wall) == pytest.approx(0.77, rel=0.01)


def test_flat_faces_and_caps_have_no_wall_radius():
    project, box = block()
    assert faces.wall_radius(*pick(project, box, (0, 0, 1))) is None
    cylinder = project.add_shape("cylinder", diameter=10, height=4)
    project.select([cylinder])
    assert faces.wall_radius(*pick(project, cylinder, (0, 0, 1))) is None


def test_text_is_centered_on_the_faces_extent_even_when_the_face_has_a_notch():
    project = Project.new()
    plate = project.add_shape("box", size=(80, 70, 8))
    notch = project.add_shape("box", size=(12, 12, 20))
    project.select([notch])
    project.move_to(x=0, y=-35, z=4)  # cuts a notch out of the front edge
    project.select([plate, notch])
    part = project.boolean("difference")
    project.select_face_toward(part, "top")

    text = project.add_text("PHONE", size=6, depth=1, on_face=project.face_selection[0])

    low, high = text.bounds
    assert (low[0] + high[0]) / 2 == pytest.approx(0, abs=0.5)
    assert (low[1] + high[1]) / 2 == pytest.approx(0, abs=0.5)  # the middle of the plate, not shifted by the notch


def test_describe_lists_the_selected_faces_with_center_normal_area_and_size():
    project = Project.new()
    box = project.add_shape("box", size=(30, 20, 10))
    project.select_face_toward(box, "top")

    face = project.describe()["faces"][0]

    assert face["model"] == box.name
    assert face["normal"] == pytest.approx([0, 0, 1])
    assert face["center"] == pytest.approx([0, 0, 10])
    assert face["area"] == pytest.approx(600)
    assert face["size"] == pytest.approx([30, 20, 0])
