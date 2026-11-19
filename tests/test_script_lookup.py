"""Scripts find things and refer to them the way a person would: by the name in the model list, or by the object
a call gave back. One item or a list, and nothing at all, are fine where they make sense."""
import pytest

from meshmaster.project import Project


@pytest.fixture
def project():
    project = Project.new()
    project.set_unit("millimeter")
    project.add_shape("box", name="base", size=(10, 10, 10))
    project.add_shape("sphere", name="ball")
    project.add_shape("box", name="left peg")
    project.add_shape("box", name="right peg")
    project.group(["left peg", "right peg"], name="pegs")
    project.add_plane("z", 5)
    project.select([])
    return project


def names(items):
    return [i.name for i in items]


# ---- find and get

def test_models_planes_and_groups_are_lists_a_script_can_read(project):
    assert names(project.models) == ["base", "ball", "left peg", "right peg"]
    assert len(project.planes) == 1 and names(project.groups) == ["pegs"]


def test_find_gives_models_by_default_and_can_ask_for_planes_or_groups(project):
    assert names(project.find()) == ["base", "ball", "left peg", "right peg"]
    assert names(project.find(kind="group")) == ["pegs"]
    assert [p.name for p in project.find(kind="plane")] == [project.planes[0].name]
    assert len(project.find(kind="all")) == 4 + 1 + 1


def test_find_by_name_exactly_or_with_a_star_pattern(project):
    assert names(project.find(name="ball")) == ["ball"]
    assert names(project.find(name="*peg")) == ["left peg", "right peg"]
    assert names(project.find(name="b*")) == ["base", "ball"]
    assert project.find(name="nothing") == []


def test_find_in_a_group_or_among_the_selected(project):
    assert names(project.find(group="pegs")) == ["left peg", "right peg"]
    assert names(project.find(group=project.groups[0], name="left*")) == ["left peg"]
    project.select(["ball"])
    assert names(project.find(selected=True)) == ["ball"]
    assert names(project.find(selected=False)) == ["base", "left peg", "right peg"]


def test_find_refuses_a_kind_it_does_not_know(project):
    with pytest.raises(ValueError, match="kind"):
        project.find(kind="shape")


def test_get_gives_the_one_item_with_that_name(project):
    assert project.get("ball") is project.models[1]
    assert project.get("pegs") is project.groups[0]
    assert project.get(project.planes[0].name) is project.planes[0]


def test_get_says_when_there_is_none_or_more_than_one(project):
    with pytest.raises(ValueError, match="no model, plane or group named 'ballx'.*Did you mean 'ball'"):
        project.get("ballx")
    project.rename(project.planes[0], "ball")
    with pytest.raises(ValueError, match="more than one"):
        project.get("ball")


# ---- select

def test_select_takes_one_item_a_list_or_nothing(project):
    block = project.models[0]
    project.select(block)
    assert project.selection == [block]
    project.select([block, "ball"])
    assert names(project.selection) == ["base", "ball"]
    project.select(None)
    assert project.selection == []
    project.select([])
    assert project.selection == []


def test_select_by_name(project):
    project.select("base")
    assert names(project.selection) == ["base"]


def test_select_a_group_selects_its_members_and_a_plane_selects_as_a_plane(project):
    project.select("pegs")
    assert names(project.selection) == ["left peg", "right peg"]
    plane = project.planes[0]
    project.select([plane, "base"])
    assert project.plane_selection == [plane] and names(project.selection) == ["base"]
    project.select(plane.name)
    assert project.plane_selection == [plane] and project.selection == []


def test_select_says_what_it_did_not_understand(project):
    with pytest.raises(ValueError, match="no model, plane or group named 'Blok'"):
        project.select("Blok")
    with pytest.raises(ValueError, match=r"select expects a model, plane, group or name.*not int"):
        project.select(3)
    with pytest.raises(ValueError, match="not a list of int"):
        project.select([1, 2])
    assert project.selection == []  # a refused select changes nothing


def test_a_refused_select_leaves_the_selection_alone(project):
    project.select(["ball"])
    with pytest.raises(ValueError):
        project.select(["base", "nope"])
    assert names(project.selection) == ["ball"]


# ---- names or objects in other calls

def test_calls_that_take_models_accept_names(project):
    project.rename("ball", "sphere one")
    assert project.models[1].name == "sphere one"
    assert project.is_watertight("base")
    project.set_appearance("base", visible=False)
    assert project.models[0].hidden
    project.set_appearance(project.models[0], visible=True)
    copies = project.duplicate(["sphere one"])
    assert names(copies) == ["sphere one copy"]
    project.delete(copies)
    project.group(["base", "sphere one"], name="two")
    assert names(project.find(group="two")) == ["base", "sphere one"]
    project.ungroup("two")
    assert project.find(kind="group", name="two") == []


def test_calls_that_take_planes_accept_names(project):
    plane = project.planes[0]
    project.select(["base"])
    pieces = project.split(plane.name)
    assert len(project.models) == 5 or len(pieces) == 2
    project.rename(plane.name, "top cut")
    assert project.planes[0].name == "top cut"


def test_a_model_given_where_a_plane_is_wanted_is_refused_in_words(project):
    with pytest.raises(ValueError, match="plane"):
        project.split("base", on=["ball"])
