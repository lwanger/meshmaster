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

    panel.kind.setCurrentText("Pyramid (4-sided)")
    assert visible(panel.fields["base"]) and visible(panel.fields["height"]) and not visible(panel.fields["diameter"])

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


def test_an_unknown_shape_kind_shows_a_message_and_adds_nothing(window, monkeypatch):
    from meshmaster import operation_panels

    monkeypatch.setitem(operation_panels.SHAPE_KINDS, "Dodecahedron", ("dodecahedron", []))
    panel = window.shape_panel
    panel.kind.addItem("Dodecahedron")
    panel.kind.setCurrentText("Dodecahedron")
    before = len(window.project.models)

    panel.add()

    assert len(window.project.models) == before
    assert "Unknown shape kind" in panel.status.text()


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
    wait_for_boolean(window)

    assert len(window.project.models) == 1


def test_boolean_keep_originals_leaves_them_in_place(window):
    window.project.select_all()
    window.refresh()
    window.boolean_panel.keep_originals.setChecked(True)

    window.boolean_panel.apply()
    wait_for_boolean(window)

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
    assert "Est. file size:" in text


def test_black_separator_lines_sit_between_the_sections(window):
    from PySide6.QtWidgets import QFrame

    separators = window.separators

    assert len(separators) == 5
    for line in separators:
        assert line.frameShape() == QFrame.HLine
        assert "black" in line.styleSheet()


def test_the_shape_section_is_titled_add_shape(window):
    assert window.shape_panel.title.text() == "Add shape"


def test_difference_defaults_the_base_to_the_first_selected_model(window):
    window.project.select_all()
    window.refresh()
    window.boolean_panel.set_operation("difference")

    assert window.boolean_panel.base_model() is window.project.models[0]


def test_difference_base_can_be_chosen_from_the_selection(window):
    project = window.project
    project.select_all()
    window.refresh()
    panel = window.boolean_panel
    panel.set_operation("difference")
    panel.set_base(project.models[1])

    panel.apply()

    result = project.models[-1]
    centre_x = (result.mesh.vertices[:, 0].max() + result.mesh.vertices[:, 0].min()) / 2
    assert np.isclose(centre_x, 10)


def test_difference_explains_what_is_kept_and_what_is_cut(window):
    window.project.select_all()
    window.refresh()
    panel = window.boolean_panel
    panel.set_operation("difference")

    assert "minus" in panel.rule_text()
    assert window.project.models[0].name in panel.rule_text()
    assert window.project.models[1].name in panel.rule_text()


def test_the_base_picker_is_only_shown_for_difference(window):
    window.project.select_all()
    window.refresh()
    panel = window.boolean_panel

    panel.set_operation("union")
    assert panel.base_combo.isHidden()

    panel.set_operation("difference")
    assert not panel.base_combo.isHidden()


def test_the_difference_option_is_labelled_subtract(window):
    assert window.boolean_panel._radios["difference"].text() == "Subtract"


def test_the_array_section_explains_count_and_gap(window):
    hint = window.array_panel.hint_text()

    assert "including the original" in hint
    assert "touch" in hint


def test_an_empty_intersection_shows_a_message_and_adds_no_model(window):
    project = window.project
    project.select_all()
    window.refresh()
    window.boolean_panel.set_operation("intersection")
    count = len(project.models)

    window.boolean_panel.apply()
    wait_for_boolean(window)

    assert len(project.models) == count
    assert "do not overlap" in window.boolean_panel.status.text()


def test_the_base_picker_offers_a_fully_selected_group(window):
    project = window.project
    a, b = project.models[0], project.models[1]
    group = project.group([a, b])
    window.refresh()
    project.select_all()
    window.refresh()
    panel = window.boolean_panel
    panel.set_operation("difference")

    labels = [panel.base_combo.itemText(i) for i in range(panel.base_combo.count())]

    assert labels[0] == f"{group.name} (group)"
    assert panel.base_combo.itemData(0) is group


def test_subtract_roles_keep_the_base_and_cut_the_rest(window):
    project = window.project
    project.select_all()
    window.refresh()
    panel = window.boolean_panel
    panel.set_operation("difference")
    panel.set_base(project.models[0])

    base, kept, cut = panel.subtract_roles()

    assert base is project.models[0]
    assert [m is project.models[0] for m in kept] == [True]
    assert [m is project.models[1] for m in cut] == [True]


def test_there_are_no_subtract_roles_unless_subtract_is_chosen(window):
    window.project.select_all()
    window.refresh()

    base, kept, cut = window.boolean_panel.subtract_roles()

    assert base is None and kept == [] and cut == []


def test_a_group_base_keeps_every_member(window):
    project = window.project
    project.select_all()
    project.group(name="Pair")
    window.refresh()
    panel = window.boolean_panel
    panel.set_operation("difference")
    panel.set_base(project.groups[0])

    base, kept, cut = panel.subtract_roles()

    assert base is project.groups[0]
    assert len(kept) == 2 and cut == []


def test_a_group_cutter_is_named_by_its_group_in_the_result_text(window):
    project = window.project
    a = project.models[0]
    b = project.add_shape("box")
    c = project.add_shape("box")
    project.select([b, c])
    project.group()
    project.select([a, *project.groups[0].members])
    window.refresh()
    panel = window.boolean_panel
    panel.set_operation("difference")
    panel.set_base(a)

    assert panel.rule_text() == f"Result: {a.name} minus {project.groups[0].name}."


def test_the_box_sizes_sit_in_one_row_in_non_uniform_mode(window):
    window.resize(1280, 800)
    window.show()
    from PySide6.QtWidgets import QApplication

    panel = window.shape_panel
    panel.kind.setCurrentText("Box")
    panel.uniform.setChecked(False)
    QApplication.processEvents()

    tops = {panel.fields[key].geometry().y() for key in ("size_x", "size_y", "size_z")}
    assert len(tops) == 1
    window.close()


def test_one_reset_button_puts_the_shape_sizes_back_to_one(window):
    from PySide6.QtWidgets import QToolButton

    panel = window.shape_panel
    panel.kind.setCurrentText("Box")
    panel.uniform.setChecked(False)
    for key in ("size_x", "size_y", "size_z"):
        panel.fields[key].setText("3")

    panel.size_reset.click()

    assert [panel.fields[k].text() for k in ("size_x", "size_y", "size_z")] == ["1", "1", "1"]
    assert len([b for b in panel.findChildren(QToolButton) if b.accessibleName() == "Reset"]) == 1


def wait_for_boolean(window, seconds=60):
    """Booleans run in a worker process; let the window's timer finish them."""
    import time
    deadline = time.time() + seconds
    while window._boolean is not None and time.time() < deadline:
        QApplication.processEvents()
        time.sleep(0.02)
