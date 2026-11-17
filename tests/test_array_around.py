import numpy as np
import pytest

from meshmaster.project import Project


def middle(model):
    v = model.mesh.vertices
    return (v.max(axis=0) + v.min(axis=0)) / 2


def project_with_box_at(x):
    project = Project.new()
    box = project.add_shape("box", size=(1, 1, 1))
    project.select([box])
    project.move_to(x=x, y=0, z=0)
    return project, box


def test_copies_are_spaced_evenly_around_the_full_circle():
    project, box = project_with_box_at(10)
    copies = project.array_around("z", count=4, about="origin")
    assert len(project.models) == 4 and project.selection == copies and len(copies) == 3
    assert np.allclose([middle(m)[:2] for m in copies], [[0, 10], [-10, 0], [0, -10]], atol=1e-9)
    assert [m.name for m in copies] == ["Box 2", "Box 3", "Box 4"]


def test_a_partial_angle_puts_the_first_and_last_at_its_ends():
    project, box = project_with_box_at(10)
    copies = project.array_around("z", count=3, angle=90, about="origin")
    assert np.allclose(middle(copies[-1])[:2], [0, 10], atol=1e-9)
    assert np.allclose(middle(copies[0])[:2], [10 * np.cos(np.pi / 4), 10 * np.sin(np.pi / 4)], atol=1e-9)


def test_axis_through_the_middle_turns_models_where_they_are():
    project, box = project_with_box_at(10)
    copies = project.array_around("z", count=2, angle=180, about="middle")
    assert np.allclose(middle(copies[0]), middle(box), atol=1e-9)


def test_radius_moves_the_selection_that_far_from_the_axis_first():
    project, box = project_with_box_at(3)
    copies = project.array_around("z", count=2, angle=180, radius=25, about="origin")
    assert np.allclose(middle(box), [25, 0, 0], atol=1e-9)
    assert np.allclose(middle(copies[0]), [-25, 0, 0], atol=1e-9)


def test_radius_about_the_middle_uses_an_axis_through_the_old_middle():
    project, box = project_with_box_at(3)
    copies = project.array_around("z", count=2, angle=180, radius=5, about="middle")
    assert np.allclose(middle(box), [8, 0, 0], atol=1e-9)
    assert np.allclose(middle(copies[0]), [-2, 0, 0], atol=1e-9)


def test_rise_makes_a_helix_along_the_axis():
    project, box = project_with_box_at(10)
    copies = project.array_around("z", count=4, rise=2, about="origin")
    assert [round(middle(m)[2] - middle(box)[2], 9) for m in copies] == [2, 4, 6]


def test_one_undo_step_and_errors():
    project, box = project_with_box_at(10)
    project.array_around("z", count=3)
    project.undo()
    assert len(project.models) == 1
    with pytest.raises(ValueError):
        project.array_around("w")
    with pytest.raises(ValueError, match="at least 2"):
        project.array_around("z", count=1)
    assert len(project.models) == 1


def test_array_panel_modes_and_hint(make_window):
    project, box = project_with_box_at(10)
    panel = make_window(project).array_panel
    assert panel.count[0].isVisibleTo(panel) and not panel.around_count.isVisibleTo(panel)
    panel.mode.setCurrentText("Around an axis")
    assert not panel.count[0].isVisibleTo(panel) and panel.around_count.isVisibleTo(panel)
    panel.around_count.setText("6")
    panel.rise.setText("2")
    assert panel.hint_text().startswith("Makes 5 new models, 60° apart, rising 2 cm each")
    panel.axis_through.setCurrentIndex(1)
    panel.apply()
    assert len(project.models) == 6 and len(project.selection) == 5
    panel.around_count.setText("1")
    panel.apply()
    assert "at least 2" in panel.status.text()


# ---- the preview: where the copies will go, worked out without changing anything

def test_the_layout_shows_where_the_copies_go_without_making_them():
    project, box = project_with_box_at(10)
    mesh = box.mesh
    layout = project.array_around_layout("z", count=4, rise=0.5, about="origin")
    assert project.models == [box] and box.mesh is mesh
    assert np.allclose(layout["axis_point"], [0, 0, 0]) and np.allclose(layout["axis_direction"], [0, 0, 1])
    corners = box.mesh.vertices
    previews = [(corners @ m[:3, :3].T + m[:3, 3]) for m in layout["copies"]]
    copies = project.array_around("z", count=4, rise=0.5, about="origin")
    assert all(np.allclose(p, c.mesh.vertices) for p, c in zip(previews, copies))


def test_the_layout_moves_the_original_too_when_a_distance_is_given():
    project, box = project_with_box_at(10)
    layout = project.array_around_layout("z", count=3, radius=4, about="origin")
    assert np.allclose(layout["original"][:3, 3], [-6, 0, 0])
    previews = [(box.mesh.vertices @ m[:3, :3].T + m[:3, 3]) for m in layout["copies"]]
    copies = project.array_around("z", count=3, radius=4, about="origin")
    assert all(np.allclose(p, c.mesh.vertices) for p, c in zip(previews, copies))


def test_the_grid_layout_matches_the_grid_array():
    project, box = project_with_box_at(0)
    layout = project.array_layout(count=(3, 2, 1), gap=(0.5, 0, 0))
    assert layout["axis_point"] is None and len(layout["copies"]) == 5
    previews = [(box.mesh.vertices @ m[:3, :3].T + m[:3, 3]) for m in layout["copies"]]
    project.array(count=(3, 2, 1), gap=(0.5, 0, 0))
    made = [m.mesh.vertices for m in project.models[1:]]
    assert all(any(np.allclose(p, v) for v in made) for p in previews)


@pytest.fixture
def array_window(make_window):
    from PySide6.QtWidgets import QApplication

    project, box = project_with_box_at(10)
    window = make_window(project)
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()
    window.choose_tool("array")
    panel = window.array_panel
    panel.mode.setCurrentIndex(1)
    panel.axis_through.setCurrentIndex(1)  # the origin
    return window


def test_the_window_previews_the_copies_and_the_axis_as_the_values_change(array_window):
    panel, view = array_window.array_panel, array_window.viewport
    panel.around_count.setText("6")
    assert view.array_preview_count() == 5 and view.array_axis_shown()
    panel.around_count.setText("4")
    assert view.array_preview_count() == 3
    panel.radius.setText("5")  # the original moves too: shown where it will be
    assert view.array_preview_count() == 4
    panel.around_count.setText("x")  # not a number: nothing to show
    assert view.array_preview_count() == 0


def test_the_grid_mode_previews_its_copies_without_an_axis(array_window):
    panel, view = array_window.array_panel, array_window.viewport
    panel.mode.setCurrentIndex(0)
    panel.count[0].setText("3")
    assert view.array_preview_count() == 2 and not view.array_axis_shown()


def test_the_preview_goes_when_the_array_is_made_or_the_tool_left(array_window):
    panel, view = array_window.array_panel, array_window.viewport
    panel.around_count.setText("3")
    assert view.array_preview_count() == 2
    array_window.apply_tool()
    assert len(array_window.project.models) == 3 and view.array_preview_count() == 0
    panel.around_count.setText("4")  # a value changes: the preview is back, for what is selected (the 2 copies)
    assert view.array_preview_count() == 2 * 3
    array_window.choose_tool("select")
    assert view.array_preview_count() == 0 and not view.array_axis_shown()


def test_no_preview_without_a_selection(array_window):
    array_window.project.select([])
    array_window.refresh()
    array_window.array_panel.around_count.setText("5")
    assert array_window.viewport.array_preview_count() == 0
