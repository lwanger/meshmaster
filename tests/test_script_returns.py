"""Scripts: calls that make things say what they made, and can be told what to call it."""
import re

import pytest

from meshmaster.project import Project


def two_boxes():
    project = Project.new()
    a = project.add_shape("box", name="a")
    b = project.add_shape("box", name="b")
    project.select([b])
    project.translate(x=0.5)
    project.select([a, b])
    return project, a, b


def test_split_returns_the_new_pieces_and_remembers_what_it_skipped():
    project = Project.new()
    box = project.add_shape("box", name="box")
    far = project.add_shape("box", name="far")
    project.select([far])
    project.translate(x=10)
    plane = project.add_plane("x", 0.0)
    pieces = project.split(plane, models=[box, far])
    assert [m.name for m in pieces] == ["box low", "box high"]
    assert project.last_skipped == ["far"]
    project.split(project.add_plane("z", 0.5), models=[pieces[0]])
    assert project.last_skipped == []


def test_array_returns_the_copies_only():
    project = Project.new()
    box = project.add_shape("box", name="peg")
    copies = project.array(count=(3, 1, 1), gap=(0.5, 0, 0))
    assert [m.name for m in copies] == ["peg 2", "peg 3"]
    assert box not in copies


def test_array_names_the_copies():
    project = Project.new()
    project.add_shape("box", name="peg")
    copies = project.array(count=(3, 1, 1), name="post")
    assert [m.name for m in copies] == ["post", "post 2"]


def test_array_around_names_the_copies():
    project = Project.new()
    project.add_shape("box", name="peg")
    copies = project.array_around("z", count=3, name="spoke")
    assert [m.name for m in copies] == ["spoke", "spoke 2"]


def test_duplicate_names_the_copy():
    project = Project.new()
    box = project.add_shape("box", name="a")
    [copy] = project.duplicate([box], name="twin")
    assert copy.name == "twin"


def test_a_boolean_can_be_named():
    project, a, b = two_boxes()
    result = project.boolean("union", name="joined")
    assert result.name == "joined"


def test_a_taken_name_gets_a_number():
    project, a, b = two_boxes()
    result = project.boolean("union", name="a", keep_originals=True)
    assert result.name == "a 2"


def test_mirror_names_the_copies():
    project = Project.new()
    project.add_shape("box", name="a")
    plane = project.add_plane("x", 2.0)
    [copy] = project.mirror(plane=plane, name="flip")
    assert copy.name == "flip"


def test_models_planes_and_groups_print_readably():
    project = Project.new()
    box = project.add_shape("box", name="a")
    plane = project.add_plane("x", 1.0, name="cut")
    group = project.group([box])
    assert repr(box) == "<Model 'a'>"
    assert repr(plane) == "<Plane 'cut'>"
    assert repr(group) == f"<Group {group.name!r} of 1 model>"
    assert str(box) == "a"


def test_find_takes_a_compiled_regular_expression():
    project = Project.new()
    for n in ("peg 1", "peg 2", "base"):
        project.add_shape("box", name=n)
    assert [m.name for m in project.find(name=re.compile(r"peg \d"))] == ["peg 1", "peg 2"]
    assert [m.name for m in project.find(name="peg *")] == ["peg 1", "peg 2"]


# ---- on=: act on these without selecting them first

def test_a_transform_acts_on_what_on_names_and_leaves_the_selection_alone():
    project, a, b = two_boxes()
    project.select([a])
    project.translate(x=5, on="b")
    assert b.mesh.vertices[:, 0].min() == pytest.approx(5.0)
    assert a.mesh.vertices[:, 0].min() == pytest.approx(-0.5)
    assert project.selection == [a]


def test_on_takes_a_list_and_a_group():
    project, a, b = two_boxes()
    project.group([a, b], name="both")
    project.select([])
    project.move_to(z=10, on="both")
    assert a.mesh.vertices[:, 2].min() == pytest.approx(9.5) and b.mesh.vertices[:, 2].min() == pytest.approx(9.5)
    project.rotate("z", 90, on=[a])
    assert project.selection == []


def test_a_transform_with_on_is_one_undo_step():
    project, a, b = two_boxes()
    before = b.mesh
    project.translate(x=1, on=b)
    project.undo()
    assert b.mesh is before


def test_a_call_that_makes_copies_selects_them_as_usual():
    project, a, b = two_boxes()
    copies = project.array(count=(2, 1, 1), on="a")
    assert [m.name for m in copies] == ["a 2"] and project.selection == [a, *copies]


def test_boolean_with_on():
    project, a, b = two_boxes()
    project.select([])
    result = project.boolean("union", on=["a", "b"])
    assert project.models == [result]


def test_on_with_nothing_found_says_so():
    project, a, b = two_boxes()
    with pytest.raises(ValueError, match="no model.* named 'c'"):
        project.translate(x=1, on="c")


def test_the_signature_shows_on():
    import inspect
    assert "on" in inspect.signature(Project.translate).parameters
    assert "x" in inspect.signature(Project.translate).parameters


# ---- read-only facts

def test_a_model_knows_its_size_center_bounds_volume_and_triangles():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6), name="a")
    assert tuple(box.size) == pytest.approx((2, 4, 6))
    assert tuple(box.bounds[0]) == pytest.approx((-1, -2, 0)) and tuple(box.bounds[1]) == pytest.approx((1, 2, 6))
    assert tuple(box.center) == pytest.approx((0, 0, 3))
    assert box.volume == pytest.approx(48.0)
    assert box.triangle_count == 12


def test_a_plane_knows_its_origin_and_normal_and_a_group_its_members():
    project = Project.new()
    box = project.add_shape("box", name="a")
    plane = project.add_plane("x", 2.0)
    group = project.group([box])
    assert tuple(plane.origin) == pytest.approx((2, 0, 0)) and tuple(plane.normal) == pytest.approx((1, 0, 0))
    assert group.members == [box]


def test_a_group_knows_its_size_and_center():
    project = Project.new()
    a = project.add_shape("box", size=(1, 1, 1), name="a")
    b = project.add_shape("box", size=(1, 1, 1), name="b")
    project.select([b])
    project.translate(x=3)
    group = project.group([a, b])
    assert tuple(group.size) == pytest.approx((4, 1, 1))
    assert tuple(group.center) == pytest.approx((1.5, 0, 0.5))


# ---- name strings: exact, wildcard or regular expression

def pegs():
    project = Project.new()
    for n in ("peg 1", "peg 2", "peg 10", "base", "a (1)"):
        project.add_shape("box", name=n)
    return project


def names(found):
    return [m.name for m in found]


def test_a_plain_string_is_an_exact_name_even_with_odd_characters():
    project = pegs()
    assert names(project.find(name="a (1)")) == ["a (1)"]
    assert names(project.find(name="peg")) == []


def test_a_string_without_regexp_characters_is_a_wildcard():
    project = pegs()
    assert names(project.find(name="peg*")) == ["peg 1", "peg 2", "peg 10"]
    assert names(project.find(name="peg ?")) == ["peg 1", "peg 2"]
    assert len(project.find(name="*")) == 5


def test_a_string_with_regexp_characters_is_a_regular_expression():
    project = pegs()
    assert names(project.find(name=r"peg \d+")) == ["peg 1", "peg 2", "peg 10"]
    assert names(project.find(name=r"peg \d")) == ["peg 1", "peg 2"]
    assert names(project.find(name="(peg 1|base)")) == ["peg 1", "base"]
    assert names(project.find(name="peg.*")) == ["peg 1", "peg 2", "peg 10"]


def test_a_bad_regular_expression_says_so():
    project = pegs()
    with pytest.raises(ValueError, match="regular expression"):
        project.find(name="peg (")


def test_select_and_on_take_patterns():
    project = pegs()
    project.select("peg ?")
    assert names(project.selection) == ["peg 1", "peg 2"]
    project.select([])
    project.translate(x=5, on="peg*")
    assert all(m.bounds[0][0] == pytest.approx(4.5) for m in project.find(name="peg*"))
    assert project.selection == []


def test_a_pattern_that_matches_nothing_says_so_and_a_one_call_needs_exactly_one():
    project = pegs()
    with pytest.raises(ValueError, match="Nothing matches"):
        project.select("zzz*")
    with pytest.raises(ValueError, match="more than one"):
        project.rename_model("peg*", "x")
