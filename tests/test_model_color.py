"""Model display color and opacity: set from scripts and the Set color window, drawn, saved, kept by copies and
booleans, and left out of exports."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from meshmaster import colors
from meshmaster.app import MainWindow
from meshmaster.color_dialog import ColorDialog
from meshmaster.project import Project
from meshmaster.viewport import DEFAULT_COLOR, SELECTED_COLOR


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def project():
    project = Project.new()
    project.add_shape("box", name="Block")
    project.add_shape("sphere", name="Ball")
    return project


@pytest.fixture
def window(qapp, project):
    win = MainWindow(project)
    yield win
    win.close()


# ---- reading colors


@pytest.mark.parametrize("value, rgb", [
    ((255, 0, 0), (255, 0, 0)),
    ([10.0, 20, 30], (10, 20, 30)),
    ("#ff8000", (255, 128, 0)),
    ("00ff00", (0, 255, 0)),
    ("red", colors.parse("RED")),
    ("grey", colors.parse("gray")),
])
def test_colors_are_read_from_numbers_hex_names_and_atoms(value, rgb):
    assert colors.parse(value) == rgb


@pytest.mark.parametrize("value", [(256, 0, 0), (1, 2), (0.5, 0, 0), "nope", "#12345", None, (True, 0, 0), ("a", 1, 2),
                                   "oxygen", "O"])
def test_what_is_not_a_color_is_refused(value):
    with pytest.raises(ValueError):
        colors.parse(value)


@pytest.mark.parametrize("value", [-0.1, 1.5, "half", True])
def test_opacity_outside_zero_to_one_is_refused(value):
    with pytest.raises(ValueError):
        colors.opacity(value)


# ---- the project


def test_a_new_model_has_no_color_of_its_own_and_is_solid(project):
    block = project.get("Block")
    assert block.color is None
    assert block.opacity == 1.0


def test_set_appearance_sets_color_and_opacity_on_models_and_groups(project):
    project.group(["Block", "Ball"], name="pair")
    project.set_appearance("pair", color=(255, 13, 13), opacity=0.5)
    for model in project.models:
        assert model.color == (255, 13, 13)
        assert model.opacity == 0.5
    assert project.dirty


def test_only_the_settings_given_change(project):
    project.set_appearance("Block", color=(1, 2, 3), opacity=0.4)
    project.set_appearance("Block", opacity=0.8)
    assert project.get("Block").color == (1, 2, 3)
    project.set_appearance("Block", color="blue")
    assert project.get("Block").opacity == 0.8


def test_default_goes_back_to_the_usual_color(project):
    project.set_appearance("Block", color="red")
    project.set_appearance("Block", color="default")
    assert project.get("Block").color is None


def test_color_and_opacity_are_undone_and_redone(project):
    steps = project.undo_steps
    project.set_appearance("Block", color="red", opacity=0.5)
    assert project.undo_steps == steps + 1
    project.set_appearance("Block", color="blue")
    project.undo()
    assert project.get("Block").color == colors.parse("red")
    project.undo()
    assert (project.get("Block").color, project.get("Block").opacity) == (None, 1.0)
    project.redo()
    assert (project.get("Block").color, project.get("Block").opacity) == (colors.parse("red"), 0.5)


def test_showing_hiding_and_wireframe_are_still_not_undo_steps(project):
    steps = project.undo_steps
    project.set_appearance("Block", visible=False, wireframe=True)
    assert project.undo_steps == steps


def test_setting_the_same_color_again_is_not_a_step(project):
    project.set_appearance("Block", color="red")
    steps = project.undo_steps
    project.set_appearance("Block", color="red")
    assert project.undo_steps == steps


def test_ctrl_z_in_the_window_undoes_a_color(window, monkeypatch):
    window.project.select(["Ball"])

    def pick(dialog):
        dialog.set_color((1, 2, 3))
        return ColorDialog.Accepted

    monkeypatch.setattr(ColorDialog, "exec", pick)
    window.open_color_dialog()
    window.refresh()
    assert window.viewport.color_of(window.project.get("Ball")) == "#010203"
    window.undo_action.trigger()
    window.refresh()
    assert window.project.get("Ball").color is None
    assert window.viewport.color_of(window.project.get("Ball")) != "#010203"


def test_planes_have_no_color(project):
    project.add_plane("z", 0)
    with pytest.raises(ValueError, match="plane has no color"):
        project.set_appearance(project.planes[0], color="red")
    with pytest.raises(ValueError, match="plane has no opacity"):
        project.set_appearance(project.planes[0], opacity=0.5)


def test_a_bad_color_changes_nothing(project):
    with pytest.raises(ValueError):
        project.set_appearance(["Block", "Ball"], color="nope", visible=False)
    assert all(m.color is None and m.visible for m in project.models)


def test_a_script_sets_and_reads_color(project):
    project.run_source('project.set_appearance("Ball", color=(144, 144, 144), opacity=0.25)\n'
                       'print(project.get("Ball").color, project.get("Ball").opacity)')
    assert project.last_output.strip() == "(144, 144, 144) 0.25"


def test_describe_gives_color_and_opacity(project):
    project.set_appearance("Ball", color=(255, 128, 0), opacity=0.5)
    facts = {m["name"]: m for m in project.describe()["models"]}
    assert facts["Ball"]["color"] == "#ff8000"
    assert facts["Ball"]["opacity"] == 0.5
    assert facts["Block"]["color"] is None


@pytest.mark.parametrize("operation", ["union", "difference", "intersection"])
def test_a_boolean_result_takes_the_color_of_a(operation):
    project = Project.new()
    a = project.add_shape("box", name="A")
    b = project.add_shape("sphere", name="B")
    project.set_appearance(a, color="red", opacity=0.7)
    project.set_appearance(b, color="blue")
    project.select([a, b])
    result = project.boolean(operation)
    assert result.color == colors.parse("red")
    assert result.opacity == 0.7


def test_a_difference_takes_the_color_of_the_chosen_base():
    project = Project.new()
    a = project.add_shape("box", name="A")
    b = project.add_shape("sphere", name="B")
    project.select(b)
    project.translate(x=0.4)
    project.set_appearance(a, color="red")
    project.set_appearance(b, color="blue")
    project.select([a, b])
    result = project.boolean("difference", base=b)
    assert result.color == colors.parse("blue")


def test_copies_keep_color_and_opacity(project):
    project.set_appearance("Block", color="green", opacity=0.3)
    project.select("Block")
    copy = project.duplicate()[0]
    assert (copy.color, copy.opacity) == (colors.parse("green"), 0.3)
    project.select("Block")
    project.array(count=(3, 1, 1), gap=1.0)
    assert all(m.color == colors.parse("green") for m in project.selection)
    project.select("Block")
    mirrored = project.mirror(axis="x")
    assert mirrored[0].color == colors.parse("green")


def test_split_pieces_keep_color(project):
    project.set_appearance("Block", color="purple")
    plane = project.add_plane("z", project.get("Block").center[2])
    pieces = project.split(plane, on="Block")
    assert pieces and all(p.color == colors.parse("purple") for p in pieces)


# ---- the file


def test_color_and_opacity_are_saved_and_opened(project, tmp_path):
    project.set_appearance("Ball", color=(12, 34, 56), opacity=0.6)
    path = tmp_path / "colored.meshmaster"
    project.save(path)
    opened = Project.open(path)
    ball, block = opened.get("Ball"), opened.get("Block")
    assert ball.color == (12, 34, 56)
    assert ball.opacity == 0.6
    assert block.color is None and block.opacity == 1.0


def test_a_file_without_colors_still_opens(project, tmp_path):
    import json
    import zipfile

    path = tmp_path / "plain.meshmaster"
    project.save(path)
    with zipfile.ZipFile(path) as archive:
        data = json.loads(archive.read("project.json"))
    assert all("color" not in m and "opacity" not in m for m in data["models"])
    assert all(m.color is None for m in Project.open(path).models)


def test_stl_export_has_no_color(project, tmp_path):
    plain = tmp_path / "plain.stl"
    project.select("Block")
    project.export_stl(plain)
    project.set_appearance("Block", color="red", opacity=0.5)
    colored = tmp_path / "colored.stl"
    project.export_stl(colored)
    assert plain.read_bytes() == colored.read_bytes()


# ---- the window


def test_a_colored_model_is_drawn_in_its_color_and_opacity(window):
    window.project.select([])
    window.project.set_appearance("Ball", color=(255, 0, 0), opacity=0.4)
    window.refresh()
    ball = window.project.get("Ball")
    assert window.viewport.color_of(ball) == "#ff0000"
    assert window.viewport.opacity_of(ball) == 0.4
    assert window.viewport.color_of(window.project.get("Block")) == DEFAULT_COLOR


def test_a_selected_colored_model_keeps_its_color_outlined(window):
    window.project.set_appearance("Ball", color=(255, 0, 0))
    window.project.select("Ball")
    window.refresh()
    ball = window.project.get("Ball")
    assert window.viewport.color_of(ball) == "#ff0000"
    assert window.viewport.is_outlined(ball)
    window.project.select("Block")
    window.refresh()
    assert not window.viewport.is_outlined(ball)
    assert window.viewport.color_of(window.project.get("Block")) == SELECTED_COLOR


def test_reset_to_default_draws_the_usual_color_again(window):
    window.project.select([])
    window.project.set_appearance("Ball", color="red")
    window.refresh()
    window.project.set_appearance("Ball", color="default")
    window.refresh()
    assert window.viewport.color_of(window.project.get("Ball")) == DEFAULT_COLOR


def test_the_model_tree_swatch_shows_the_color(window):
    window.project.set_appearance("Ball", color=(0, 128, 255))
    window.refresh()
    index = window.model_list.row_names().index("Ball")
    assert window.model_list.row_swatch_color(index) == "#0080ff"


def test_the_right_click_menu_has_set_color(window):
    index = window.model_list.row_names().index("Ball")
    menu = window.model_list.context_menu(index)
    labels = [window.model_list.menu_label(a) for a in menu.actions()]
    assert "Set color…" in labels
    action = next(a for a in menu.actions() if window.model_list.menu_label(a) == "Set color…")
    assert action.isEnabled()


def test_set_color_is_in_the_view_menu_and_needs_a_model(window):
    window.project.select([])
    window.refresh()
    assert not window.color_action.isEnabled()
    window.project.select("Ball")
    window.refresh()
    assert window.color_action.isEnabled()


def test_the_dialog_applies_to_every_selected_model_on_ok(window, monkeypatch):
    window.project.select(["Block", "Ball"])

    def pick(dialog):
        dialog.preset_buttons["blue"].click()
        dialog.opacity_slider.setValue(50)
        return ColorDialog.Accepted

    monkeypatch.setattr(ColorDialog, "exec", pick)
    window.open_color_dialog()
    for model in window.project.models:
        assert model.color == colors.parse("blue")
        assert model.opacity == 0.5


def test_cancel_changes_nothing(window, monkeypatch):
    window.project.select(["Ball"])

    def pick(dialog):
        dialog.set_color((1, 2, 3))
        return ColorDialog.Rejected

    monkeypatch.setattr(ColorDialog, "exec", pick)
    window.open_color_dialog()
    assert window.project.get("Ball").color is None


def test_changing_only_opacity_keeps_different_colors(qapp, project):
    project.set_appearance("Block", color="red")
    project.set_appearance("Ball", color="blue")
    dialog = ColorDialog(project.models)
    assert dialog.note.text()
    dialog.opacity_spin.setValue(30)
    assert dialog.changes() == {"opacity": 0.3}


def test_the_dialog_reads_rgb_and_hex(qapp, project):
    dialog = ColorDialog([project.get("Ball")])
    assert dialog.changes() == {}
    dialog.spins[0].setValue(200)
    assert dialog.changes()["color"][0] == 200
    dialog.hex_edit.setText("#102030")
    dialog.hex_edit.editingFinished.emit()
    assert dialog.changes()["color"] == (16, 32, 48)
    assert [s.value() for s in dialog.spins] == [16, 32, 48]


def test_the_dialog_has_no_atom_presets(qapp, project):
    dialog = ColorDialog([project.get("Ball")])
    assert "oxygen" not in dialog.preset_buttons
    assert set(dialog.preset_buttons) == {name for name, _ in colors.BASIC}


def test_each_channel_can_be_set_as_a_percentage(qapp, project):
    dialog = ColorDialog([project.get("Ball")])
    dialog.percent_spins[0].setValue(100)
    dialog.percent_spins[1].setValue(50)
    dialog.percent_spins[2].setValue(0)
    assert dialog.changes()["color"] == (255, 128, 0)
    assert [s.value() for s in dialog.spins] == [255, 128, 0]
    dialog.spins[2].setValue(51)
    assert dialog.percent_spins[2].value() == 20
    assert isinstance(dialog.percent_spins[2].value(), int)


def test_a_percent_changes_only_its_own_channel(qapp, project):
    dialog = ColorDialog([project.get("Ball")])
    dialog.set_color((200, 13, 77))
    dialog.percent_spins[1].setValue(100)
    assert dialog.changes()["color"] == (200, 255, 77)


def test_reset_in_the_dialog_gives_default_and_full_opacity(qapp, project):
    project.set_appearance("Ball", color="red", opacity=0.2)
    dialog = ColorDialog([project.get("Ball")])
    dialog.reset_button.click()
    assert dialog.changes() == {"color": "default", "opacity": 1.0}


# ---- the Boolean panel's Color from


def _panel(project):
    from meshmaster.operation_panels import BooleanPanel

    return BooleanPanel(project, on_change=lambda: None)


def test_boolean_color_from_picks_any_selected_model():
    project = Project.new()
    a = project.add_shape("box", name="A")
    b = project.add_shape("sphere", name="B")
    project.set_appearance(a, color="red")
    project.set_appearance(b, color="blue", opacity=0.5)
    project.select([a, b])
    result = project.boolean("union", color_from="B")
    assert (result.color, result.opacity) == (colors.parse("blue"), 0.5)


def test_boolean_color_from_must_be_selected():
    project = Project.new()
    a = project.add_shape("box", name="A")
    b = project.add_shape("sphere", name="B")
    project.add_shape("cone", name="C")
    project.select([a, b])
    with pytest.raises(ValueError, match="color comes from"):
        project.boolean("union", color_from="C")


def test_the_panel_lists_each_selected_model_once_with_the_default_chosen(qapp, project):
    project.select(["Block", "Ball"])
    panel = _panel(project)
    labels = [panel.color_combo.itemText(i) for i in range(panel.color_combo.count())]
    assert labels == ["Block", "Ball"]
    assert panel.color_model() is project.get("Block")
    panel.set_operation("difference")
    panel.set_base(project.get("Ball"))
    assert panel.color_model() is project.get("Ball")  # the default follows the kept piece


def test_a_picked_model_stays_chosen_when_the_base_changes(qapp, project):
    project.select(["Block", "Ball"])
    panel = _panel(project)
    panel.set_operation("difference")
    panel.set_color_model(project.get("Block"))
    panel.set_base(project.get("Ball"))
    assert panel.color_model() is project.get("Block")


def test_the_panel_applies_the_chosen_color(qapp):
    project = Project.new()
    a = project.add_shape("box", name="A")
    b = project.add_shape("sphere", name="B")
    project.set_appearance(a, color="red")
    project.set_appearance(b, color="blue")
    project.select([a, b])
    panel = _panel(project)
    panel.set_color_model(b)
    panel.apply()
    assert project.models[-1].color == colors.parse("blue")
