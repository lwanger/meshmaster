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
    project.select([])
    win = MainWindow(project)
    win.resize(1280, 800)
    yield win
    win.close()


def extent(model):
    pts = model.mesh.vertices
    return pts.max(axis=0) - pts.min(axis=0)


def visible(widget):
    return not widget.isHidden()


def test_shape_fields_change_with_the_shape_kind(window):
    panel = window.shape_panel

    panel.kind.setCurrentText("Sphere")
    assert visible(panel.fields["diameter"]) and not visible(panel.fields["height"])

    panel.kind.setCurrentText("Cylinder")
    assert visible(panel.fields["diameter"]) and visible(panel.fields["height"])

    panel.kind.setCurrentText("Teapot")
    assert visible(panel.fields["size"]) and not visible(panel.fields["diameter"])

    panel.kind.setCurrentText("Box")
    assert visible(panel.uniform)
    assert visible(panel.fields["size_x"]) and not visible(panel.fields["size_y"])
    panel.uniform.setChecked(False)
    assert visible(panel.fields["size_x"]) and visible(panel.fields["size_y"]) and visible(panel.fields["size_z"])


def test_adding_a_box_uses_the_typed_x_y_z_sizes(window):
    panel = window.shape_panel
    panel.kind.setCurrentText("Box")
    panel.uniform.setChecked(False)
    panel.fields["size_x"].setText("2")
    panel.fields["size_y"].setText("3")
    panel.fields["size_z"].setText("4")

    panel.add()

    new = window.project.selection[0]
    assert np.allclose(extent(new), [2, 3, 4])
    assert new.name == "Box 3"


def test_uniform_box_uses_the_x_size_for_all_three(window):
    panel = window.shape_panel
    panel.kind.setCurrentText("Box")
    panel.uniform.setChecked(True)
    panel.fields["size_x"].setText("2")

    panel.add()

    assert np.allclose(extent(window.project.selection[0]), [2, 2, 2])


def test_adding_a_sphere_uses_the_diameter(window):
    panel = window.shape_panel
    panel.kind.setCurrentText("Sphere")
    panel.fields["diameter"].setText("2")

    panel.add()

    assert np.allclose(extent(window.project.selection[0]), [2, 2, 2], atol=0.1)


def test_three_sided_pyramid_is_added_with_base_and_height(window):
    panel = window.shape_panel
    panel.kind.setCurrentText("Pyramid (3-sided)")
    panel.fields["base"].setText("2")
    panel.fields["height"].setText("3")

    panel.add()

    new = window.project.selection[0]
    assert np.isclose(extent(new)[2], 3)
    assert len(new.mesh.triangles) == 6  # three side faces and a three-triangle base


def test_adding_a_teapot_uses_the_size_as_the_largest_dimension(window):
    panel = window.shape_panel
    panel.kind.setCurrentText("Teapot")
    panel.fields["size"].setText("2")

    panel.add()

    assert np.isclose(extent(window.project.selection[0]).max(), 2)


def test_a_bad_number_shows_a_message_and_adds_nothing(window):
    panel = window.shape_panel
    before = len(window.project.models)
    panel.kind.setCurrentText("Sphere")
    panel.fields["diameter"].setText("abc")

    panel.add()

    assert len(window.project.models) == before
    assert panel.status.text() != ""


def test_boolean_union_replaces_the_selection_with_one_model(window):
    window.project.select_all()
    window.refresh()

    window.boolean_panel.apply()

    assert len(window.project.models) == 1


def test_boolean_keep_originals_leaves_them_in_place(window):
    window.project.select_all()
    window.refresh()
    window.boolean_panel.keep_originals.setChecked(True)

    window.boolean_panel.apply()

    assert len(window.project.models) == 3


def test_boolean_needs_at_least_two_selected(window):
    window.project.select([window.project.models[0]])
    window.refresh()

    assert not window.boolean_panel.apply_button.isEnabled()


def test_array_makes_copies_along_the_chosen_axis(window):
    window.project.select([window.project.models[0]])
    window.refresh()
    panel = window.array_panel
    panel.count[0].setText("3")

    panel.apply()

    assert len(window.project.models) == 4


def test_the_status_bar_shows_the_selection_facts(window):
    window.project.select([window.project.models[0]])
    window.refresh()

    text = window.status_text()

    assert "Selected: 1" in text
    assert "Watertight: yes" in text
    assert "Est. file size:" in text
