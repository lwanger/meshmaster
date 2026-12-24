"""One meaning per parameter name, and one way to say what to act on."""
import inspect

import pytest

from meshmaster.project import Project


def box():
    project = Project.new()
    project.add_shape("box", name="a")
    project.select([])
    return project


def test_split_takes_on_not_models():
    project = box()
    project.add_plane("x", 0.0, name="cut")
    assert "on" in inspect.signature(Project.split).parameters
    assert "models" not in inspect.signature(Project.split).parameters
    pieces = project.split("cut", on="a")
    assert [m.name for m in pieces] == ["a low", "a high"]


@pytest.mark.parametrize("name", ["translate", "rotate", "scale", "move_to", "resize_to", "center_on_origin",
                                  "lay_flat", "transform_by", "array", "array_around", "mirror", "boolean",
                                  "export_stl", "export_3mf", "export_glb", "split"])
def test_every_call_that_acts_on_the_selection_takes_on(name):
    assert "on" in inspect.signature(getattr(Project, name)).parameters


def test_center_on_origin_acts_on_what_on_names_and_leaves_the_selection():
    project = box()
    project.add_shape("box", name="b")
    project.select(["b"])
    project.translate(x=9, on="a")
    project.center_on_origin(on="a")
    assert tuple(project.get("a").center)[0] == pytest.approx(0.0)
    assert [m.name for m in project.selection] == ["b"]


def test_about_means_the_same_in_rotate_scale_and_array_around():
    project = box()
    for about in (None, "middle", "origin", (1, 2, 3)):
        project.rotate("z", 10, about=about, on="a")
        project.scale(1.0, about=about, on="a")
    project.array_around("z", 2, about=(1, 2, 3), on="a")
    project.array_around("z", 2, about=None, on="a")
    with pytest.raises(ValueError, match="about"):
        project.rotate("z", 10, about="nowhere", on="a")


def test_the_rotation_about_a_point_matches_the_named_points():
    project = box()
    project.add_shape("box", name="b")
    project.rotate("z", 90, about="origin", on="a")
    project.select(["b"])
    project.rotate("z", 90, about=(0, 0, 0), on="b")
    assert tuple(project.get("a").center) == pytest.approx(tuple(project.get("b").center))


def test_array_count_can_be_one_number_along_x():
    project = box()
    copies = project.array(count=3, gap=(1, 0, 0), on="a")
    assert len(copies) == 2


def test_what_to_act_on_is_always_called_on():
    for name in dir(Project):
        if name.startswith("_"):
            continue
        member = inspect.getattr_static(Project, name)
        if callable(member):
            parameters = inspect.signature(getattr(Project, name)).parameters
            assert "items" not in parameters, f"{name} still has an items parameter"
    for name in ("select", "delete", "duplicate", "set_appearance", "group", "ungroup", "move_to_group"):
        assert "on" in inspect.signature(getattr(Project, name)).parameters


def test_the_verbs_take_on_by_keyword_or_first_and_the_transforms_take_it_last():
    project = box()
    project.add_shape("box", name="b")
    project.select(on="b")
    assert [m.name for m in project.selection] == ["b"]
    project.set_appearance(on="b", visible=False)
    assert not project.get("b").visible
    project.translate(x=1, on="a")
