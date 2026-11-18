import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp):
    project = Project.new()
    a = project.add_shape("box")
    b = project.add_shape("box")
    project.select([b])
    project.translate(x=10)
    project.select([a])
    win = MainWindow(project)
    win.resize(1280, 800)
    yield win
    win.close()


def center(model):
    pts = model.mesh.vertices
    return (pts.max(axis=0) + pts.min(axis=0)) / 2


def extent(model):
    pts = model.mesh.vertices
    return pts.max(axis=0) - pts.min(axis=0)


def test_the_transform_panel_is_on_the_right_of_the_viewport(window):
    assert window.splitter.count() == 3
    assert window.splitter.widget(2) is window.right_panel
    assert window.right_panel.isAncestorOf(window.transform_panel)


def test_move_applies_the_typed_offset_to_the_selection(window):
    a = window.project.models[0]
    panel = window.transform_panel
    panel.set_mode("move")
    panel.move_fields[0].setText("2")

    panel.apply()

    assert np.isclose(center(a)[0], 2)


def test_only_the_radio_selected_operation_is_applied(window):
    a = window.project.models[0]
    panel = window.transform_panel
    panel.move_fields[0].setText("5")
    panel.set_mode("rotate")
    panel.rotate_degrees.setText("0")

    panel.apply()

    assert np.isclose(center(a)[0], 0)


def test_rotate_turns_the_group_about_its_center_when_transform_group_is_on(window):
    project = window.project
    a, b = project.models
    project.group([a, b], name="Pair")
    window.refresh()
    panel = window.transform_panel
    panel.set_mode("rotate")
    panel.rotate_axis.setCurrentText("Z")
    panel.rotate_degrees.setText("180")

    panel.apply()

    assert np.allclose(center(a), [10, 0, 0.5], atol=1e-6)


def test_scale_with_uniform_uses_one_factor(window):
    a = window.project.models[0]
    panel = window.transform_panel
    panel.set_mode("scale")
    panel.scale_uniform.setChecked(True)
    panel.scale_factor.setText("2")

    panel.apply()

    assert np.allclose(extent(a), [2, 2, 2])


def test_scale_without_uniform_uses_the_three_axis_fields(window):
    a = window.project.models[0]
    panel = window.transform_panel
    panel.set_mode("scale")
    panel.scale_uniform.setChecked(False)
    panel.scale_axes[0].setText("3")
    panel.scale_axes[1].setText("1")
    panel.scale_axes[2].setText("1")

    panel.apply()

    assert np.allclose(extent(a), [3, 1, 1])


def test_transform_group_is_on_by_default_and_saved_as_a_project_setting(window):
    panel = window.transform_panel

    assert panel.transform_group.isChecked()
    assert window.project.transform_groups is True

    panel.transform_group.setChecked(False)

    assert window.project.transform_groups is False


def test_apply_is_disabled_when_nothing_is_selected(window):
    window.project.select([])
    window.refresh()

    assert not window.transform_panel.apply_button.isEnabled()

    window.project.select([window.project.models[0]])
    window.refresh()

    assert window.transform_panel.apply_button.isEnabled()


def test_the_panel_has_one_apply_button(window):
    from PySide6.QtWidgets import QPushButton

    buttons = [b for b in window.tool_page("move").findChildren(QPushButton) if b.text() == "Apply"]

    assert len(buttons) == 1


def test_the_move_reset_puts_x_y_and_z_back_to_zero(window):
    panel = window.transform_panel
    for edit in panel.move_fields:
        edit.setText("5")

    panel.move_reset.click()

    assert [edit.text() for edit in panel.move_fields] == ["0", "0", "0"]


def test_the_rotate_and_scale_resets_put_their_inputs_back(window):
    panel = window.transform_panel
    panel.rotate_degrees.setText("45")
    panel.rotate_reset.click()
    panel.scale_factor.setText("3")
    panel.scale_axes[0].setText("2")
    panel.scale_reset.click()

    assert panel.rotate_degrees.text() == "0"
    assert panel.scale_factor.text() == "1"
    assert panel.scale_axes[0].text() == "1"


def test_each_row_has_one_reset_button_and_no_button_per_field(window):
    from PySide6.QtWidgets import QToolButton

    panel = window.transform_panel
    resets = [b for b in panel.findChildren(QToolButton) if b.accessibleName() == "Reset"]

    assert len(resets) == 3  # move, rotate and scale


def test_each_array_row_has_one_reset_button(window):
    panel = window.array_panel
    for edit in panel.count:
        edit.setText("5")
    panel.count_reset.click()
    for edit in panel.gap:
        edit.setText("2")
    panel.gap_reset.click()

    assert [edit.text() for edit in panel.count] == ["1", "1", "1"]
    assert [edit.text() for edit in panel.gap] == ["0", "0", "0"]


def test_quarter_turn_buttons_turn_the_selection_90_degrees_about_each_axis(window):
    panel = window.transform_panel
    box = window.project.models[0]
    window.project.scale(x=4, y=1, z=1)  # a long box along X, so a turn shows
    window.choose_tool("rotate")
    assert sorted(panel.quarter_turns) == [("x", -90), ("x", 90), ("y", -90), ("y", 90), ("z", -90), ("z", 90)]
    assert [b.text() for b in (panel.quarter_turns[("x", -90)], panel.quarter_turns[("z", 90)])] == ["X −90°", "Z +90°"]
    panel.quarter_turns[("z", 90)].click()
    assert np.allclose(extent(box), [1, 4, 1], atol=1e-5)  # now long along Y
    panel.quarter_turns[("z", -90)].click()
    assert np.allclose(extent(box), [4, 1, 1], atol=1e-5)
    panel.quarter_turns[("y", 90)].click()
    assert np.allclose(extent(box), [1, 1, 4], atol=1e-5)  # long along Z


def test_each_quarter_turn_is_one_undo_step_and_leaves_the_typed_angle_alone(window):
    panel = window.transform_panel
    box = window.project.models[0]
    window.choose_tool("rotate")
    panel.rotate_degrees.setText("33")
    before = box.mesh
    panel.quarter_turns[("x", 90)].click()
    assert panel.rotate_degrees.text() == "33" and box.mesh is not before
    window.project.undo()
    assert box.mesh is before


def test_quarter_turns_are_off_with_nothing_selected_and_only_shown_for_rotate(window):
    panel = window.transform_panel
    window.show()
    window.choose_tool("rotate")
    assert all(b.isVisible() for b in panel.quarter_turns.values())
    window.choose_tool("move")
    assert not any(b.isVisible() for b in panel.quarter_turns.values())
    window.choose_tool("rotate")
    window.project.select([])
    window.refresh()
    assert not any(b.isEnabled() for b in panel.quarter_turns.values())


def test_quarter_turns_turn_about_the_chosen_pivot(window):
    panel = window.transform_panel
    box = window.project.models[0]
    window.choose_tool("rotate")
    panel.pivot.set_picked((5, 0, 0), "a point")
    panel.quarter_turns[("z", 90)].click()
    assert np.allclose(center(box), [5, -5, 0.5], atol=1e-5)
