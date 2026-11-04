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


def centre(model):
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

    assert np.isclose(centre(a)[0], 2)


def test_only_the_radio_selected_operation_is_applied(window):
    a = window.project.models[0]
    panel = window.transform_panel
    panel.move_fields[0].setText("5")
    panel.set_mode("rotate")
    panel.rotate_degrees.setText("0")

    panel.apply()

    assert np.isclose(centre(a)[0], 0)


def test_rotate_turns_the_group_about_its_centre_when_transform_group_is_on(window):
    project = window.project
    a, b = project.models
    project.group([a, b], name="Pair")
    window.refresh()
    panel = window.transform_panel
    panel.set_mode("rotate")
    panel.rotate_axis.setCurrentText("Z")
    panel.rotate_degrees.setText("180")

    panel.apply()

    assert np.allclose(centre(a), [10, 0, 0.5], atol=1e-6)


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

    buttons = [b for b in window.transform_panel.findChildren(QPushButton) if b.text() == "Apply"]

    assert len(buttons) == 1


def test_each_transform_input_has_a_reset_button(window):
    panel = window.transform_panel
    panel.move_fields[0].setText("5")
    panel.move_resets[0].click()

    assert panel.move_fields[0].text() == "0"


def test_rotate_and_scale_inputs_reset_to_their_neutral_values(window):
    panel = window.transform_panel
    panel.rotate_degrees.setText("45")
    panel.rotate_reset.click()
    panel.scale_factor.setText("3")
    panel.scale_reset.click()

    assert panel.rotate_degrees.text() == "0"
    assert panel.scale_factor.text() == "1"


def test_array_inputs_have_reset_buttons(window):
    panel = window.array_panel
    panel.count[0].setText("5")
    panel.count_resets[0].click()
    panel.gap[1].setText("2")
    panel.gap_resets[1].click()

    assert panel.count[0].text() == "1"
    assert panel.gap[1].text() == "0"
