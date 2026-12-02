"""Ticket 39: the Text tool on the rail, its right panel, its preview, and Add > Text."""
import pytest
from PySide6.QtWidgets import QApplication

from meshmaster import fonts
from meshmaster.app import MainWindow
from meshmaster.project import Project
from meshmaster.tools import TOOLS


@pytest.fixture
def text_window(qapp):
    project = Project.new()
    window = MainWindow(project)
    window.show()
    window.choose_tool("add_text")
    QApplication.processEvents()
    yield window, project
    window.close()


def test_text_is_a_tool_on_the_rail_after_add_plane(qapp):
    names = [t.name for t in TOOLS]
    assert names.index("add_text") == names.index("add_plane") + 1


def test_the_add_menu_has_text_and_opens_the_tool(text_window):
    window, project = text_window
    window.choose_tool("select")
    window.add_text_action.trigger()
    assert window.tool_title() == "Add text"


def test_the_font_list_has_the_bundled_fonts_and_lato_first(text_window):
    window, _ = text_window
    panel = window.text_panel
    items = [panel.font.itemText(i) for i in range(panel.font.count())]
    assert items[:len(fonts.names())] == fonts.names()
    assert panel.font.currentText() == "Lato"
    assert panel.facing.currentText() == "Front" and panel.align.currentText() == "Center"


def test_add_makes_the_text_with_the_values_typed(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.text.setPlainText("Hi")
    panel.size.setText("12")
    panel.depth.setText("3")
    panel.font.setCurrentText("Lora")
    panel.add()
    model = project.models[0]
    assert model.name == "Text 1"
    assert model.size[2] == pytest.approx(12, abs=1)   # standing up, facing the front view
    assert model.size[1] == pytest.approx(3)


def test_the_button_is_disabled_without_text(text_window):
    window, _ = text_window
    panel = window.text_panel
    panel.text.setPlainText("")
    panel.settle()
    assert not panel.add_button.isEnabled()
    panel.text.setPlainText("A")
    panel.settle()
    assert panel.add_button.isEnabled()


def test_the_preview_shows_the_letters_and_goes_when_added(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.text.setPlainText("Hello")
    panel.settle()
    QApplication.processEvents()
    assert window.viewport.array_preview_count() == 2
    panel.add()
    QApplication.processEvents()
    assert window.viewport.array_preview_count() == 0


def test_bad_values_show_a_message_and_no_preview(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.size.setText("0")
    panel.settle()
    QApplication.processEvents()
    assert "size" in panel.info.text().lower()
    assert window.viewport.array_preview_count() == 0
    panel.add()
    assert project.models == []
    assert "size" in panel.status.text().lower()


def test_a_font_file_can_be_used(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.set_font_file(str(fonts.path_of("Lora Bold")))
    assert panel.font.currentText().startswith("Lora-Bold")
    panel.add()
    assert project.models and project.models[0].volume > 0


def test_a_bad_character_shows_the_reason(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.font.setCurrentText("Nothing You Could Do")
    panel.text.setPlainText("50%")
    panel.settle()
    assert "could not be made" in panel.info.text()


def test_position_facing_alignment_and_spin_reach_the_text(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.text.setPlainText("HH\nH")
    panel.facing.setCurrentText("Top")
    panel.align.setCurrentText("Right")
    for edit, value in zip(panel.position, ("5", "6", "7")):
        edit.setText(value)
    panel.add()
    low, high = project.models[0].bounds
    assert low[2] == pytest.approx(7)           # facing the top view: it lies flat, depth up
    assert high[0] == pytest.approx(5, abs=2)   # right-aligned: the lines end at x = 5
    assert panel.TYPING_PAUSE_MS >= 900          # waits for a pause in typing, as Reduce does


def test_several_lines_are_taller_than_one(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.text.setPlainText("HH")
    panel.text.setPlainText("HH\nHH")
    two = panel.lettering()
    assert two.vertices[:, 2].max() - two.vertices[:, 2].min() > 20


def test_choosing_a_file_that_is_not_a_font_says_so_and_keeps_the_font(text_window, tmp_path):
    window, project = text_window
    panel = window.text_panel
    bad = tmp_path / "arial.ttf"
    bad.write_bytes(b"not a font" * 20)
    panel.set_font_file(str(bad))
    assert "arial.ttf is not a font" in panel.status.text()
    assert panel.font.currentText() == "Lato"
    assert panel.font.findText("arial.ttf") < 0


def test_curve_choice_enables_radius_and_angle_and_each_gives_the_other(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.text.setPlainText("HELLO")
    assert panel.curve.currentText() == "Flat"
    assert not panel.radius.isEnabled() and not panel.angle.isEnabled()
    panel.curve.setCurrentText("Outward")
    assert panel.radius.isEnabled() and panel.angle.isEnabled()
    panel.radius.setText("40")
    panel.settle()
    shown = float(panel.angle.text())
    assert 30 < shown < 90          # the angle the text covers on a radius of 40
    panel.angle.setText("45")
    panel.angle.textEdited.emit("45")  # typed by the user: the angle now decides the radius
    panel.settle()
    assert float(panel.radius.text()) > 40  # a smaller angle needs a bigger radius


def test_adding_curved_text_makes_a_wrapped_model(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.text.setPlainText("HELLO")
    panel.curve.setCurrentText("Inward")
    panel.radius.setText("30")
    panel.settle()
    panel.add()
    low, high = project.models[0].bounds
    assert low[1] < -2  # inward: the ends come toward the viewer, past the depth of the text


def test_a_radius_too_small_for_the_text_shows_why_and_no_preview(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.text.setPlainText("A LONG LINE OF TEXT")
    panel.curve.setCurrentText("Outward")
    panel.radius.setText("3")
    panel.settle()
    assert "would wrap" in panel.info.text()
    assert window.viewport.array_preview_count() == 0


def _box_with_top_face(window, project):
    box = project.add_shape("box", size=(60, 30, 10), name="Block")
    for i in range(len(box.mesh.triangles)):
        v = box.mesh.vertices[box.mesh.triangles[i]]
        n = __import__("numpy").cross(v[1] - v[0], v[2] - v[0])
        if n[2] > 0 and abs(n[0]) < 1e-9 and abs(n[1]) < 1e-9:
            project.select_face(box, i)
            break
    window.refresh()
    return box


def test_place_on_face_needs_exactly_one_selected_face(text_window):
    window, project = text_window
    panel = window.text_panel
    assert not panel.on_face.isEnabled()
    box = _box_with_top_face(window, project)
    assert panel.on_face.isEnabled()
    project.select([box])
    window.refresh()
    assert not panel.on_face.isEnabled()


def test_on_a_face_the_facing_and_position_rows_give_way_to_offset_and_shift(text_window):
    window, project = text_window
    panel = window.text_panel
    _box_with_top_face(window, project)
    panel.on_face.setChecked(True)
    assert not panel.facing.isEnabled() and not any(e.isEnabled() for e in panel.position)
    assert panel.offset.isEnabled() and all(e.isEnabled() for e in panel.shift) and panel.then.isEnabled()
    panel.on_face.setChecked(False)
    assert panel.facing.isEnabled() and not panel.offset.isEnabled()


def test_cut_sinks_the_letters_flush_by_default_and_join_raises_them(text_window):
    window, project = text_window
    panel = window.text_panel
    box = _box_with_top_face(window, project)
    before = box.volume
    panel.text.setPlainText("HELLO")
    panel.depth.setText("2")
    panel.on_face.setChecked(True)
    panel.then.setCurrentText("Cut from the model (sunk in)")
    assert float(panel.offset.text()) == -2.0 and panel.add_button.text() == "Cut text"
    panel.add()
    assert project.models == [box] and box.volume < before
    cut_volume = box.volume
    panel.then.setCurrentText("Join to the model (raised)")
    assert float(panel.offset.text()) == 0.0 and panel.add_button.text() == "Join text"
    window.refresh()
    panel.on_face.setChecked(True)
    panel.add()
    assert box.volume > cut_volume


def test_the_preview_follows_the_face(text_window):
    window, project = text_window
    panel = window.text_panel
    box = _box_with_top_face(window, project)
    panel.on_face.setChecked(True)
    panel.settle()
    mesh = panel.lettering()
    assert abs(mesh.vertices[:, 2].min() - box.bounds[1][2]) < 1e-6  # the letters stand on the top of the box
    assert window.viewport.array_preview_count() == 2


def test_installed_fonts_can_be_picked_from_a_list_without_the_file_dialog(text_window, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QDialog
    from meshmaster import fonts, operation_panels
    window, project = text_window
    panel = window.text_panel
    good = fonts.path_of("Lora")
    monkeypatch.setattr(fonts, "installed", lambda folders=None: [("Arial", tmp_path / "missing.ttf"),
                                                                 ("Lora Installed", good)])
    assert "Installed fonts…" in [panel.font.itemText(i) for i in range(panel.font.count())]
    chosen = {}

    def fake_exec(dialog):
        dialog.filter.setText("lora")  # the list narrows to what matches
        chosen["shown"] = [dialog.list.item(i).text() for i in range(dialog.list.count())]
        dialog.list.setCurrentRow(0)
        dialog.accept()
        return QDialog.Accepted
    monkeypatch.setattr(operation_panels.InstalledFontsDialog, "exec", fake_exec)
    panel.font.setCurrentText("Installed fonts…")
    panel._font_chosen(panel.font.currentIndex())
    assert chosen["shown"] == ["Lora Installed"]
    assert panel.font.currentText() == "Lora Installed"
    panel.add()
    assert project.models and project.models[0].volume > 0


def test_each_row_of_numbers_has_a_reset_button_that_puts_the_defaults_back(text_window):
    window, project = text_window
    panel = window.text_panel
    panel.size.setText("33")
    panel.depth.setText("7")
    panel.spin.setText("45")
    panel.facing.setCurrentText("Top")
    for edit in panel.position:
        edit.setText("9")
    panel.curve.setCurrentText("Inward")
    panel.radius.setText("12")
    for button in panel.findChildren(type(panel.size_reset)):
        button.click()
    assert (panel.size.text(), panel.depth.text(), panel.spin.text()) == ("10", "2", "0")
    assert [e.text() for e in panel.position] == ["0", "0", "0"]
    assert panel.facing.currentText() == "Front" and panel.curve.currentText() == "Flat"
    assert panel.radius.text() == "50" and panel.angle.text() == ""


def test_the_shift_fields_are_named_x_and_y(text_window):
    window, project = text_window
    labels = [w.text() for w in window.text_panel.findChildren(type(window.text_panel.info)) if w.text()]
    assert "Shift X" in labels and "Y" in labels


def test_undo_after_adding_text_keeps_the_panels_settings(text_window):
    window, project = text_window
    panel = window.text_panel
    box = _box_with_top_face(window, project)
    panel.text.setPlainText("Keep")
    panel.depth.setText("1.5")
    panel.on_face.setChecked(True)
    panel.then.setCurrentText("Join to the model (raised)")
    panel.shift[0].setText("3")
    panel.add()
    project.undo()
    window.refresh()
    assert panel.on_face.isChecked() and panel.text.toPlainText() == "Keep" and panel.depth.text() == "1.5"
    assert panel.then.currentText().startswith("Join") and panel.shift[0].text() == "3"


def test_undo_does_not_reset_the_offset_after_a_cut(text_window):
    window, project = text_window
    panel = window.text_panel
    _box_with_top_face(window, project)
    panel.depth.setText("2")
    panel.on_face.setChecked(True)
    panel.then.setCurrentText("Cut from the model (sunk in)")
    panel.add()
    assert panel.offset.text() == "-2"
    project.undo()
    window.refresh()
    assert panel.offset.text() == "-2" and panel.then.currentText().startswith("Cut")


def test_picking_a_face_on_a_round_wall_sets_the_curve_radius_to_the_walls(qapp):
    import numpy as np
    window = MainWindow(Project.new())
    project = window.project
    cylinder = project.add_shape("cylinder", diameter=20, height=8)
    project.select([cylinder])
    window.choose_tool("add_text")
    panel = window.text_panel
    vertices, triangles = np.asarray(cylinder.mesh.vertices), np.asarray(cylinder.mesh.triangles)

    def normal(i):
        a, b, c = vertices[triangles[i]]
        return np.cross(b - a, c - a)

    index = next(i for i in range(len(triangles)) if np.dot(normal(i), (1, 0, 0)) > 0.9 * np.linalg.norm(normal(i)))
    project.select_face(cylinder, index)
    window.refresh()
    panel.on_face.setChecked(True)

    assert float(panel.radius.text()) == pytest.approx(10, rel=0.01)
