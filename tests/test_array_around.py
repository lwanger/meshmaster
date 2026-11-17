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
