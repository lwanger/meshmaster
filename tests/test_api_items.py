"""One call per verb: delete, duplicate, hide, show, set_wireframe, rename, group, ungroup and select take models,
planes, groups, names or patterns, or nothing (the selection)."""
import pytest

from meshmaster.project import Project


def scene():
    project = Project.new()
    for n in ("peg 1", "peg 2", "base"):
        project.add_shape("box", name=n)
    project.add_plane("x", 0.0, name="cut")
    project.group(["peg 1", "peg 2"], name="pegs")
    project.select([])
    return project


def names(items):
    return [i.name for i in items]


def test_select_takes_models_planes_and_groups_and_nothing_else_is_needed():
    project = scene()
    project.select(["base", "cut"])
    assert names(project.selection) == ["base"] and names(project.plane_selection) == ["cut"]
    project.select("pegs")
    assert names(project.selection) == ["peg 1", "peg 2"]
    for old in ("select_items", "select_planes"):
        assert not hasattr(Project, old)


def test_delete_takes_anything_and_a_group_takes_its_models_with_it():
    project = scene()
    project.delete("cut")
    assert project.planes == []
    project.delete("pegs")
    assert names(project.models) == ["base"] and project.groups == []
    project.select(["base"])
    project.delete()
    assert project.models == []
    with pytest.raises(ValueError, match="nothing"):
        project.delete()


def test_delete_with_nothing_given_removes_the_selected_models_and_planes_together():
    project = scene()
    project.select(["base", "cut"])
    project.delete()
    assert names(project.models) == ["peg 1", "peg 2"] and project.planes == []
    project.undo()
    assert len(project.models) == 3 and len(project.planes) == 1


def test_duplicate_returns_everything_it_made_and_selects_the_copies():
    project = scene()
    made = project.duplicate(["base", "cut"])
    assert [type(i).__name__ for i in made] == ["Model", "Plane"]
    assert project.selection == [made[0]] and project.plane_selection == [made[1]]
    for old in ("duplicate_planes", "duplicate_group", "duplicate_selection"):
        assert not hasattr(Project, old)


def test_duplicating_a_group_makes_a_new_group_of_copies_and_can_name_it():
    project = scene()
    made = project.duplicate("pegs", name="more")
    assert names(made) == ["peg 1 copy", "peg 2 copy", "more"] or names(made)[-1] == "more"
    assert len(project.groups) == 2 and len(project.models) == 5


def test_set_appearance_sets_visibility_and_wireframe_for_models_planes_groups_and_patterns():
    project = scene()
    project.set_appearance("peg*", visible=False)
    assert [m.visible for m in project.models] == [False, False, True]
    project.set_appearance("pegs", visible=True, wireframe=True)
    assert [m.visible for m in project.models] == [True, True, True]
    assert [m.wireframe for m in project.models] == [True, True, False]
    project.set_appearance("cut", visible=False)
    assert project.planes[0].hidden
    project.select(["base"])
    project.set_appearance(visible=False)  # the selection
    assert not project.get("base").visible
    project.set_appearance(project.find(name="base"), wireframe=True)
    assert project.get("base").wireframe


def test_set_appearance_leaves_alone_what_is_not_given_and_needs_something_to_change():
    project = scene()
    project.set_appearance("base", wireframe=True)
    project.set_appearance("base", visible=False)
    assert project.get("base").wireframe and not project.get("base").visible
    with pytest.raises(ValueError, match="visible"):
        project.set_appearance("base")
    with pytest.raises(ValueError, match="wireframe"):
        project.set_appearance("cut", wireframe=True)  # a plane has no wireframe


def test_the_old_display_calls_are_gone():
    for old in ("hide", "show", "set_wireframe", "set_plane_hidden", "set_planes_hidden", "set_group_wireframe"):
        assert not hasattr(Project, old)


def test_rename_takes_a_model_plane_or_group_and_is_one_undo_step():
    project = scene()
    project.rename("base", "plate")
    project.rename("cut", "middle")
    project.rename("pegs", "posts")
    assert project.get("plate") and project.get("middle") and project.get("posts")
    project.undo()
    assert project.get("pegs")
    with pytest.raises(ValueError, match="empty|needs a name"):
        project.rename("plate", " ")
    for old in ("rename_model", "rename_plane", "rename_group"):
        assert not hasattr(Project, old)


def test_ungroup_dissolves_groups_and_takes_models_out_of_theirs():
    project = scene()
    project.ungroup("pegs")
    assert project.groups == []
    project.group(["peg 1", "peg 2"], name="again")
    project.ungroup("peg 1")
    assert project.groups == [] or names(project.groups[0].members) == ["peg 2"]
    for old in ("ungroup_models", "remove_from_group"):
        assert not hasattr(Project, old)


def test_move_to_group_takes_models_patterns_or_a_list():
    project = scene()
    project.group(["base"], name="other")
    project.move_to_group("peg*", "other")
    assert names(project.get("other").members) == ["base", "peg 1", "peg 2"] and len(project.groups) == 1
