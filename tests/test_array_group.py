"""Ticket 42: an array can put the originals and their copies into one new group, as one undo step."""
import pytest

from meshmaster.project import Project


@pytest.fixture
def box_project():
    project = Project.new()
    box = project.add_shape("box", size=(2, 2, 2), name="Box")
    project.select(box)
    return project, box


def test_a_grid_array_in_a_group_holds_the_originals_and_the_copies(box_project):
    project, box = box_project
    copies = project.array(count=(3, 1, 1), gap=1, group=True)
    group = project.group_of(box)
    assert group is not None and group.name == "Box array"
    assert set(group.members) == {box, *copies}
    assert all(project.group_of(c) is group for c in copies)


def test_the_group_name_given_is_used_and_made_unique(box_project):
    project, box = box_project
    project.array(count=(2, 1, 1), group="Row")
    project.select(project.find(name="Box"))
    project.array(count=(2, 1, 1), group="Row")
    names = [g.name for g in project.groups]
    assert "Row" in names and "Row 2" in names


def test_an_array_around_an_axis_can_go_in_a_group_too(box_project):
    project, box = box_project
    copies = project.array_around("z", count=4, radius=10, group=True)
    group = project.group_of(box)
    assert group is not None and set(group.members) == {box, *copies}
    assert len(copies) == 3


def test_the_originals_leave_the_group_they_were_in(box_project):
    project, box = box_project
    other = project.add_shape("box", size=(1, 1, 1), name="Other")
    project.group(on=[box, other], name="Pair")
    project.select(box)
    project.array(count=(2, 1, 1), group=True)
    pair = [g for g in project.groups if g.name == "Pair"]
    assert pair == [] or box not in pair[0].members
    assert project.group_of(box).name == "Box array"


def test_without_the_option_copies_are_ungrouped_like_duplicate(box_project):
    project, box = box_project
    project.group(on=box, name="Solo")
    copies = project.array(count=(2, 1, 1))
    assert all(project.group_of(c) is None for c in copies)
    assert project.group_of(box).name == "Solo"


def test_one_undo_step_covers_the_copies_and_the_group(box_project):
    project, box = box_project
    project.array(count=(3, 1, 1), group=True)
    project.undo()
    assert [m.name for m in project.models] == ["Box"]
    assert project.groups == []
    project.redo()
    assert project.group_of(box).name == "Box array"

