import numpy as np

from meshmaster.project import Project


def center(model):
    pts = model.mesh.vertices
    return (pts.max(axis=0) + pts.min(axis=0)) / 2


def two_boxes_ten_apart():
    project = Project.new()
    a = project.add_shape("box")
    project.select([a])
    b = project.add_shape("box")
    project.select([b])
    project.translate(x=10)
    return project, a, b


def test_a_new_group_is_named_group_1_then_group_2():
    project, a, b = two_boxes_ten_apart()

    first = project.group([a])
    second = project.group([b])

    assert first.name == "Group 1"
    assert second.name == "Group 2"


def test_a_model_belongs_to_only_one_group():
    project, a, b = two_boxes_ten_apart()
    first = project.group([a, b])

    second = project.group([b])

    assert project.group_of(b) is second
    assert [m.name for m in first.members] == ["Box 1"]


def test_transforming_a_grouped_model_moves_the_whole_group():
    project, a, b = two_boxes_ten_apart()
    project.group([a, b])
    project.select([a])

    project.translate(x=2)

    assert np.isclose(center(a)[0], 2)
    assert np.isclose(center(b)[0], 12)


def test_with_transform_group_off_only_the_selected_model_moves():
    project, a, b = two_boxes_ten_apart()
    project.group([a, b])
    project.transform_groups = False
    project.select([a])

    project.translate(x=2)

    assert np.isclose(center(a)[0], 2)
    assert np.isclose(center(b)[0], 10)


def test_rotating_a_group_turns_it_about_the_group_center():
    project, a, b = two_boxes_ten_apart()
    project.group([a, b])
    project.select([a])

    project.rotate("z", 180)

    # Group center is x = 5, so a box centered at x = 0 moves to x = 10.
    assert np.allclose(center(a), [10, 0, 0.5], atol=1e-6)


def test_ungrouping_keeps_the_models_and_removes_the_group():
    project, a, b = two_boxes_ten_apart()
    group = project.group([a, b])

    project.ungroup(group)

    assert project.groups == []
    assert project.models == [a, b]


def test_renaming_a_model_and_a_group():
    project, a, b = two_boxes_ten_apart()
    group = project.group([a, b])

    project.rename_model(a, "Left block")
    project.rename_group(group, "Pair")

    assert a.name == "Left block"
    assert group.name == "Pair"


def test_a_rename_can_be_undone():
    project, a, _ = two_boxes_ten_apart()

    project.rename_model(a, "Left block")
    project.undo()

    assert a.name == "Box 1"


def test_new_shape_numbers_follow_the_highest_existing_number():
    project = Project.new()
    a = project.add_shape("box")
    project.add_shape("box")
    project.rename_model(a, "Foo")

    third = project.add_shape("box")

    assert third.name == "Box 3"


def test_delete_removes_the_selected_models_and_empties_their_group():
    project, a, b = two_boxes_ten_apart()
    group = project.group([a])
    project.select([a])

    project.delete()

    assert project.models == [b]
    assert project.groups == []
    assert project.selection == []


def test_deleting_a_group_removes_its_members():
    project, a, b = two_boxes_ten_apart()
    group = project.group([a, b])

    project.delete_group(group)

    assert project.models == []
    assert project.groups == []


def test_duplicate_copies_the_selected_models_and_selects_the_copies():
    project, a, b = two_boxes_ten_apart()
    project.select([a])

    copies = project.duplicate()

    assert len(project.models) == 3
    assert copies[0] is not a
    assert np.allclose(copies[0].mesh.vertices, a.mesh.vertices)
    assert copies[0].name == "Box 3"
    assert project.selection == copies


def test_duplicate_group_makes_a_new_group_of_copies():
    project, a, b = two_boxes_ten_apart()
    group = project.group([a, b])

    new_group = project.duplicate_group(group)

    assert new_group.name == "Group 2"
    assert len(new_group.members) == 2
    assert all(m is not a and m is not b for m in new_group.members)
    assert project.selection == new_group.members


def test_delete_and_group_changes_can_be_undone():
    project, a, b = two_boxes_ten_apart()
    group = project.group([a, b])

    project.ungroup(group)
    project.undo()
    assert project.groups == [group]

    project.select([a])
    project.delete()
    project.undo()
    assert project.models == [a, b]


def test_groups_and_the_transform_group_setting_survive_save_and_reopen(tmp_path):
    project, a, b = two_boxes_ten_apart()
    project.group([a, b], name="Pair")
    project.transform_groups = False
    path = tmp_path / "project.mmproj"
    project.save(path)

    reopened = Project.open(path)

    assert [g.name for g in reopened.groups] == ["Pair"]
    assert [m.name for m in reopened.groups[0].members] == ["Box 1", "Box 2"]
    assert reopened.transform_groups is False


def test_duplicating_a_copy_numbers_it_instead_of_adding_copy_copy():
    project = Project.new()
    sphere = project.add_shape("sphere")
    project.select([sphere])
    project.duplicate()
    project.select([project.models[-1]])

    project.duplicate()

    assert [m.name for m in project.models] == ["Sphere 1", "Sphere 2", "Sphere 3"]


def test_move_to_group_puts_a_model_in_that_group_and_undo_takes_it_back():
    project, a, b = two_boxes_ten_apart()
    group = project.group([a])

    project.move_to_group(b, group)

    assert group.members == [a, b]
    project.undo()
    assert group.members == [a]
    assert project.group_of(b) is None


def test_move_to_group_takes_the_model_out_of_its_old_group_and_drops_an_emptied_group():
    project, a, b = two_boxes_ten_apart()
    first = project.group([a])
    second = project.group([b])

    project.move_to_group(a, second)

    assert project.groups == [second]
    assert second.members == [b, a]
    project.undo()
    assert project.groups == [first, second]
    assert first.members == [a]


def test_move_to_the_group_it_is_already_in_changes_nothing():
    project, a, b = two_boxes_ten_apart()
    group = project.group([a, b])
    steps = len(project._undo)

    project.move_to_group(a, group)

    assert group.members == [a, b]
    assert len(project._undo) == steps


def test_remove_from_group_leaves_the_model_ungrouped_and_undo_restores_it():
    project, a, b = two_boxes_ten_apart()
    group = project.group([a, b])

    project.remove_from_group(a)

    assert group.members == [b]
    assert project.group_of(a) is None
    project.undo()
    assert group.members == [a, b]


def test_removing_the_last_member_removes_the_group():
    project, a, b = two_boxes_ten_apart()
    group = project.group([a])

    project.remove_from_group(a)

    assert project.groups == []
    project.undo()
    assert project.groups == [group]


def test_remove_from_group_on_an_ungrouped_model_changes_nothing():
    project, a, b = two_boxes_ten_apart()
    steps = len(project._undo)

    project.remove_from_group(a)

    assert len(project._undo) == steps
