import numpy as np
import pytest

from meshmaster.project import Project


def bounds(model):
    v = model.mesh.vertices
    return v.min(axis=0), v.max(axis=0)


def middle(model):
    lo, hi = bounds(model)
    return (lo + hi) / 2


def size(model):
    lo, hi = bounds(model)
    return hi - lo


def test_move_to_puts_the_middle_of_the_box_at_the_numbers_given():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    project.move_to(x=10, y=-3, z=5)
    assert np.allclose(middle(box), [10, -3, 5])
    assert np.allclose(size(box), [2, 4, 6])


def test_an_axis_left_as_none_stays_where_it_is():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    before = middle(box)
    project.move_to(x=7)
    assert np.allclose(middle(box), [7, before[1], before[2]])


def test_move_to_moves_the_whole_selection_by_the_middle_of_its_box():
    project = Project.new()
    a = project.add_shape("box", size=(2, 2, 2))
    b = project.add_shape("box", size=(2, 2, 2))
    project.select([b])
    project.translate(x=10)
    project.select([a, b])
    project.move_to(x=0)
    assert np.allclose(middle(a)[0], -5)
    assert np.allclose(middle(b)[0], 5)


def test_a_group_moves_as_one():
    project = Project.new()
    a = project.add_shape("box", size=(2, 2, 2))
    b = project.add_shape("box", size=(2, 2, 2))
    project.select([b])
    project.translate(x=10)
    project.group([a, b])
    project.select([a])
    project.move_to(x=0)
    assert np.allclose(middle(a)[0], -5)
    assert np.allclose(middle(b)[0], 5)


def test_a_plane_alone_moves_by_its_origin():
    project = Project.new()
    plane = project.add_plane("z", 4)
    project.select_planes([plane])
    project.move_to(z=1.5)
    assert np.allclose(plane.origin[2], 1.5)
    project.move_to(x=2)
    assert np.allclose(plane.origin, [2, 0, 1.5])


def test_selected_planes_travel_with_the_models():
    project = Project.new()
    box = project.add_shape("box", size=(2, 2, 2))
    plane = project.add_plane("z", 3)
    project.select_items([box], [plane])
    before_gap = plane.origin[2] - middle(box)[2]
    project.move_to(z=10)
    assert np.isclose(plane.origin[2] - middle(box)[2], before_gap)
    assert np.isclose(project.selection_extent()[0][2], 10)


def test_move_to_is_one_undo_step_that_restores_exactly():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    original = box.mesh.vertices.copy()
    depth = len(project._undo)
    project.move_to(x=1, y=2, z=3)
    assert len(project._undo) == depth + 1
    project.undo()
    assert np.array_equal(box.mesh.vertices, original)


def test_moving_to_where_it_already_is_makes_no_undo_step():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    here = middle(box)
    depth = len(project._undo)
    project.move_to(x=here[0], y=here[1], z=here[2])
    project.move_to()
    assert len(project._undo) == depth


def test_move_to_with_nothing_selected_says_so():
    project = Project.new()
    with pytest.raises(ValueError, match="Select something to move"):
        project.move_to(x=1)


def test_resize_to_one_axis_keeps_proportions_about_the_middle():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    project.move_to(x=1, y=2, z=3)
    project.resize_to(x=4)
    assert np.allclose(size(box), [4, 8, 12])
    assert np.allclose(middle(box), [1, 2, 3])


def test_resize_to_without_keeping_proportions_changes_only_the_axes_given():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    project.resize_to(y=1, z=12, keep_proportions=False)
    assert np.allclose(size(box), [2, 1, 12])


def test_several_sizes_with_keep_proportions_is_an_error():
    project = Project.new()
    project.add_shape("box")
    with pytest.raises(ValueError, match="keep proportions"):
        project.resize_to(x=2, y=3)


@pytest.mark.parametrize("bad", [0, -1])
def test_a_size_must_be_greater_than_zero(bad):
    project = Project.new()
    box = project.add_shape("box")
    with pytest.raises(ValueError, match="greater than zero"):
        project.resize_to(x=bad)
    assert np.allclose(size(box), [1, 1, 1])


def test_resize_to_needs_a_selection_and_a_size():
    project = Project.new()
    with pytest.raises(ValueError, match="Select something to resize"):
        project.resize_to(x=1)
    project.add_shape("box")
    with pytest.raises(ValueError, match="at least one axis"):
        project.resize_to()


def test_planes_cannot_be_resized():
    project = Project.new()
    plane = project.add_plane("z", 0)
    project.select_planes([plane])
    with pytest.raises(ValueError, match="Planes cannot be resized"):
        project.resize_to(x=2)


def test_resizing_a_group_scales_it_about_the_middle_of_all_of_it():
    project = Project.new()
    a = project.add_shape("box", size=(2, 2, 2))
    b = project.add_shape("box", size=(2, 2, 2))
    project.select([b])
    project.translate(x=2)  # together they span x -1 to 3, middle 1
    project.group([a, b])
    project.select([a])
    project.resize_to(x=8)
    lo = min(bounds(a)[0][0], bounds(b)[0][0])
    hi = max(bounds(a)[1][0], bounds(b)[1][0])
    assert np.isclose(hi - lo, 8) and np.isclose((lo + hi) / 2, 1)


def test_resize_to_is_one_undo_step_that_restores_exactly():
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    original = box.mesh.vertices.copy()
    depth = len(project._undo)
    project.resize_to(x=5)
    assert len(project._undo) == depth + 1
    project.undo()
    assert np.array_equal(box.mesh.vertices, original)


# ---- the transform page

def make_panel_window(make_window, tool):
    project = Project.new()
    box = project.add_shape("box", size=(2, 4, 6))
    project.move_to(x=0, y=0, z=0)
    project.select([box])
    window = make_window(project)
    window.choose_tool(tool)
    window.refresh()
    return window, window.transform_panel, project, box


def type_in(edit, text):
    edit.setText(text)  # a change that did not come from the page counts as typing


def test_the_position_row_shows_the_middle_in_the_project_unit_with_the_set_decimals(make_window):
    from meshmaster import settings

    window, panel, project, box = make_panel_window(make_window, "move")
    project.move_to(x=1.23456, y=-2, z=3)
    window.refresh()
    assert [e.text() for e in panel.position_fields] == ["1.23", "-2.00", "3.00"]
    settings.set_current(settings.Settings(default_unit="centimeter", length_decimals=3))
    window.refresh()
    assert panel.position_fields[0].text() == "1.235"


def test_the_position_fields_follow_the_selection(make_window):
    window, panel, project, box = make_panel_window(make_window, "move")
    other = project.add_shape("box", size=(2, 2, 2))
    project.move_to(x=20)
    project.select([other])
    window.refresh()
    assert panel.position_fields[0].text() == "20.00"
    project.select([])
    window.refresh()
    assert panel.position_fields[0].text() == "" and not panel.position_fields[0].isEnabled()


def test_applying_an_edited_position_moves_the_middle_there(make_window):
    window, panel, project, box = make_panel_window(make_window, "move")
    type_in(panel.position_fields[0], "12")
    assert panel.move_hint.text().startswith("Apply moves the middle to") and "x = 12" in panel.move_hint.text()
    window.apply_tool()
    assert np.allclose(middle(box), [12, 0, 0])
    assert panel.position_fields[0].text() == "12.00"
    assert not panel._edited["position"]
    assert panel.move_hint.text().startswith("Apply moves by")


def test_without_an_edited_position_apply_moves_by_the_distance(make_window):
    window, panel, project, box = make_panel_window(make_window, "move")
    type_in(panel.move_fields[1], "5")
    assert panel.move_hint.text().startswith("Apply moves by") and "y 5" in panel.move_hint.text()
    window.apply_tool()
    assert np.allclose(middle(box), [0, 5, 0])


def test_edited_fields_are_highlighted_and_cleared_by_typing_a_distance(make_window):
    window, panel, project, box = make_panel_window(make_window, "move")
    assert panel.position_fields[2].styleSheet() == ""
    type_in(panel.position_fields[2], "4")
    assert panel.position_fields[2].styleSheet() != ""
    type_in(panel.move_fields[0], "1")
    assert panel.position_fields[2].styleSheet() == ""
    assert panel.position_fields[2].text() == "0.00"
    assert panel.move_hint.text().startswith("Apply moves by")


def test_a_number_that_is_not_a_number_is_reported(make_window):
    window, panel, project, box = make_panel_window(make_window, "move")
    type_in(panel.position_fields[0], "abc")
    window.apply_tool()
    assert panel.status.text() == "Enter numbers only."


def test_a_plane_alone_can_be_placed_by_number(make_window):
    project = Project.new()
    plane = project.add_plane("z", 4)
    project.select_planes([plane])
    window = make_window(project)
    window.choose_tool("move")
    window.refresh()
    panel = window.transform_panel
    assert panel.position_fields[2].text() == "4.00"
    type_in(panel.position_fields[2], "9")
    window.apply_tool()
    assert np.isclose(plane.origin[2], 9)
    window.choose_tool("scale")
    assert not any(e.isEnabled() for e in panel.size_fields)
    assert panel.status.text() != ""


def test_the_size_row_shows_the_box_size_and_keeps_proportions_by_default(make_window):
    window, panel, project, box = make_panel_window(make_window, "scale")
    assert [e.text() for e in panel.size_fields] == ["2.00", "4.00", "6.00"]
    assert panel.keep_proportions.isChecked()
    type_in(panel.size_fields[0], "6")
    assert [e.text() for e in panel.size_fields] == ["6", "12.00", "18.00"]
    assert panel.scale_hint.text().startswith("Apply resizes to x = 6")
    window.apply_tool()
    assert np.allclose(size(box), [6, 12, 18])
    assert [e.text() for e in panel.size_fields] == ["6.00", "12.00", "18.00"]


def test_without_keeping_proportions_each_size_is_set_on_its_own(make_window):
    window, panel, project, box = make_panel_window(make_window, "scale")
    panel.keep_proportions.setChecked(False)
    type_in(panel.size_fields[1], "1")
    type_in(panel.size_fields[2], "3")
    assert panel.size_fields[0].text() == "2.00"
    window.apply_tool()
    assert np.allclose(size(box), [2, 1, 3])


def test_a_bad_size_is_reported_and_changes_nothing(make_window):
    window, panel, project, box = make_panel_window(make_window, "scale")
    type_in(panel.size_fields[0], "0")
    window.apply_tool()
    assert "greater than zero" in panel.status.text()
    assert np.allclose(size(box), [2, 4, 6])


def test_without_an_edited_size_apply_scales_by_the_factor(make_window):
    window, panel, project, box = make_panel_window(make_window, "scale")
    type_in(panel.scale_factor, "2")
    assert panel.scale_hint.text() == "Apply scales by 2"
    window.apply_tool()
    assert np.allclose(size(box), [4, 8, 12])
