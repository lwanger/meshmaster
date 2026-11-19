"""Section view: one side of a plane hidden in the 3D view. Display state only: nothing is cut."""
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.project import Project


@pytest.fixture
def scene(make_window):
    project = Project.new()
    box = project.add_shape("box")  # 1 x 1 x 1, standing on z = 0
    low = project.add_plane("z", 0.25)
    high = project.add_plane("x", 0.1)
    window = make_window(project)
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()
    window.refresh()
    return window, project, box, low, high


def test_a_plane_starts_with_no_section_and_the_models_are_not_clipped(scene):
    window, project, box, low, _ = scene
    assert low.section == "off" and project.section_plane is None
    assert window.viewport.section_clipping_planes(box) == []


def test_switching_a_plane_on_hides_the_side_away_from_its_normal(scene):
    """An XY plane's normal points up: switched on, it keeps what is above and hides what is below."""
    window, project, box, low, _ = scene
    project.toggle_section(low)
    window.refresh()
    (origin, normal), = window.viewport.section_clipping_planes(box)
    assert np.allclose(origin, low.origin)
    assert np.allclose(normal, low.normal)  # the clipping plane keeps the side its normal points to
    assert low.section == "back"
    assert project.section_plane is low


def test_flipping_hides_the_other_side(scene):
    window, project, box, low, _ = scene
    project.toggle_section(low)
    project.flip_section(low)
    window.refresh()
    (origin, normal), = window.viewport.section_clipping_planes(box)
    assert np.allclose(normal, -low.normal) and low.section == "front"
    project.flip_section(low)
    assert low.section == "back"


def test_toggling_again_turns_it_off_and_the_models_are_whole_again(scene):
    window, project, box, low, _ = scene
    project.toggle_section(low)
    project.toggle_section(low)
    window.refresh()
    assert low.section == "off"
    assert window.viewport.section_clipping_planes(box) == []


def test_flipping_a_plane_that_is_not_the_section_is_refused(scene):
    _, project, _, low, _ = scene
    with pytest.raises(ValueError):
        project.flip_section(low)


def test_only_one_plane_is_the_section_at_a_time(scene):
    window, project, box, low, high = scene
    project.toggle_section(low)
    project.toggle_section(high)
    window.refresh()
    assert low.section == "off" and high.section == "back"
    assert project.section_plane is high
    assert len(window.viewport.section_clipping_planes(box)) == 1


def test_every_model_drawn_is_clipped(scene):
    window, project, box, low, _ = scene
    other = project.add_shape("sphere")
    project.toggle_section(low)
    window.refresh()
    assert len(window.viewport.section_clipping_planes(box)) == 1
    assert len(window.viewport.section_clipping_planes(other)) == 1


def test_a_model_shown_again_after_being_hidden_is_clipped(scene):
    window, project, box, low, _ = scene
    project.toggle_section(low)
    project.set_appearance(box, visible=False)
    window.refresh()
    project.set_appearance(box, visible=True)
    window.refresh()
    assert len(window.viewport.section_clipping_planes(box)) == 1


def test_moving_the_section_plane_moves_the_clipping(scene):
    window, project, box, low, _ = scene
    project.toggle_section(low)
    project.select([low])
    project.translate(z=0.5)
    window.refresh()
    (origin, _), = window.viewport.section_clipping_planes(box)
    assert origin[2] == pytest.approx(0.75)


def test_the_section_plane_itself_stays_drawn(scene):
    window, project, _, low, _ = scene
    before = window.viewport.drawn_plane_count()
    project.toggle_section(low)
    window.refresh()
    assert window.viewport.drawn_plane_count() == before


def test_deleting_the_section_plane_turns_the_section_off(scene):
    window, project, box, low, high = scene
    project.toggle_section(low)
    project.delete([low])
    window.refresh()
    assert project.section_plane is None
    assert window.viewport.section_clipping_planes(box) == []


def test_it_is_display_state_not_an_undo_step_and_it_changes_the_project(scene):
    window, project, _, low, _ = scene
    project.dirty = False
    project._display_changed = False
    steps = len(project._undo)
    project.toggle_section(low)
    assert len(project._undo) == steps and project.dirty
    project.undo()
    assert low.section == "back"  # undo does not touch it


def test_a_copy_of_the_section_plane_is_not_a_section(scene):
    _, project, _, low, _ = scene
    project.toggle_section(low)
    project.duplicate([low])
    assert [p.section for p in project.planes].count("back") == 1


# ---- the file

def test_the_section_is_saved_and_opened(scene, tmp_path):
    _, project, _, low, high = scene
    project.toggle_section(high)
    project.flip_section(high)
    path = tmp_path / "a.meshmaster"
    project.save(path)
    opened = Project.open(path)
    assert [p.section for p in opened.planes] == ["off", "front"]
    assert opened.section_plane is opened.planes[1]


def test_a_file_without_the_key_opens_with_no_section(scene, tmp_path):
    import json
    import zipfile

    _, project, _, _, _ = scene
    path = tmp_path / "a.meshmaster"
    project.save(path)
    old = tmp_path / "old.meshmaster"
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(old, "w") as target:
        for entry in source.namelist():
            data = source.read(entry)
            if entry == "project.json":
                content = json.loads(data)
                for plane in content["planes"]:
                    del plane["section"]
                del content["views"]
                data = json.dumps(content)
            target.writestr(entry, data)
    opened = Project.open(old)
    assert opened.section_plane is None and opened.views == []


def test_the_format_number_stays_2(scene, tmp_path):
    import json
    import zipfile

    _, project, _, _, _ = scene
    path = tmp_path / "a.meshmaster"
    project.save(path)
    with zipfile.ZipFile(path) as archive:
        assert json.loads(archive.read("project.json"))["format"] == 2


# ---- picking

def pixel_over(viewport, point):
    x, y = viewport.to_display(point)
    return x, y


def test_a_pick_ignores_the_hidden_side_of_the_section_plane(scene):
    window, project, box, _, _ = scene
    below = project.add_plane("z", -0.1)  # under the whole box
    viewport = window.viewport
    viewport.standard_view("top")
    x, y = pixel_over(viewport, (0.1, 0.1, 0.0))
    window.refresh()
    assert viewport.pick_at(x, y, only="model")[0] == "model"
    project.set_section(below, "front")  # hides everything above z = -0.1: the whole box
    window.refresh()
    assert viewport.pick_at(x, y, only="model") == (None, None)
    assert viewport.pick_face_at(x, y) == (None, None)
    project.set_section(below, "back")  # hides only what is below it: the box is whole
    window.refresh()
    assert viewport.pick_at(x, y, only="model")[0] == "model"


def test_a_pick_reaches_the_visible_surface_behind_a_hidden_one(scene):
    window, project, box, low, _ = scene
    viewport = window.viewport
    viewport.standard_view("top")
    x, y = pixel_over(viewport, (0.1, 0.1, 0.0))
    project.set_section(low, "front")  # the top of the box (z = 1) is hidden; its floor (z = 0) is not
    window.refresh()
    model, triangle = viewport.pick_face_at(x, y)
    assert model is box
    assert box.mesh.vertices[box.mesh.triangles[triangle]][:, 2].max() == pytest.approx(0.0)


# ---- the list and the menus

def select_plane(window, plane):
    window.project.select([plane])
    window.refresh()


def test_the_section_planes_row_is_labeled(scene):
    window, project, _, low, high = scene
    project.toggle_section(low)
    window.refresh()
    rows = window.model_list
    labels = {name: rows.row_labels(i) for i, name in enumerate(rows.row_names())}
    assert labels[low.name] == ["section"] and labels[high.name] == []


def test_the_view_menu_entry_acts_on_the_one_selected_plane(scene):
    window, project, _, low, high = scene
    assert not window.section_action.isEnabled()
    select_plane(window, low)
    assert window.section_action.isEnabled() and not window.section_action.isChecked()
    assert not window.flip_section_action.isEnabled()
    window.section_action.trigger()
    assert low.section == "back" and window.section_action.isChecked()
    assert window.flip_section_action.isEnabled()
    window.flip_section_action.trigger()
    assert low.section == "front"
    window.section_action.trigger()
    assert low.section == "off"
    project.select([low, high])
    window.refresh()
    assert not window.section_action.isEnabled()


def test_the_entries_are_in_the_view_menu_and_found_by_command_search(scene):
    from meshmaster.command_search import collect_commands, command_name

    window, _, _, low, _ = scene
    view_menu = next(a.menu() for a in window.menuBar().actions() if a.text().replace("&", "") == "View")
    assert window.section_action in view_menu.actions() and window.flip_section_action in view_menu.actions()
    select_plane(window, low)
    assert "Section view" in [command_name(a) for a in collect_commands(window)]


def test_the_plane_rows_right_click_menu_has_section_view_and_flip(scene):
    window, project, _, low, _ = scene
    rows = window.model_list
    index = rows.row_names().index(low.name)
    menu = rows.context_menu(index)
    items = {rows.menu_label(a): a for a in menu.actions()}
    assert items["Section view"].isCheckable() and not items["Section view"].isChecked()
    assert items["Section view"].isEnabled() and not items["Flip section side"].isEnabled()
    items["Section view"].trigger()
    assert low.section == "back"
    menu = rows.context_menu(index)
    items = {rows.menu_label(a): a for a in menu.actions()}
    assert items["Section view"].isChecked() and items["Flip section side"].isEnabled()
    items["Flip section side"].trigger()
    assert low.section == "front"


def test_a_model_rows_menu_has_no_section_items(scene):
    window, _, _, _, _ = scene
    rows = window.model_list
    menu = rows.context_menu(rows.row_kinds().index("model"))
    assert "Section view" not in [rows.menu_label(a) for a in menu.actions()]


# ---- caps: the cut is filled, so a solid does not look hollow

def cap_area(window, model):
    return sum(cap.area for cap in window.viewport.section_caps(model))


def test_the_cut_through_a_solid_is_capped(scene):
    window, project, box, low, _ = scene
    project.toggle_section(low)
    window.refresh()
    caps = window.viewport.section_caps(box)
    assert cap_area(window, box) == pytest.approx(1.0, rel=1e-3)  # the box is 1 x 1 across
    assert np.allclose(caps[0].points[:, 2], 0.25, atol=1e-4)  # it lies in the plane


def test_flipping_keeps_the_cap_and_moving_the_plane_moves_it(scene):
    window, project, box, low, _ = scene
    project.toggle_section(low)
    project.flip_section(low)
    project.select([low])
    project.translate(z=0.5)
    window.refresh()
    caps = window.viewport.section_caps(box)
    assert cap_area(window, box) == pytest.approx(1.0, rel=1e-3)
    assert np.allclose(caps[0].points[:, 2], 0.75, atol=1e-4)


def test_caps_can_be_turned_off_and_are_gone_with_the_section(scene):
    from meshmaster import settings

    window, project, box, low, _ = scene
    project.toggle_section(low)
    window.refresh()
    assert window.section_caps_action.isChecked()
    window.section_caps_action.trigger()
    assert settings.get().section_caps is False
    assert window.viewport.section_caps(box) == []
    window.section_caps_action.trigger()
    assert window.viewport.section_caps(box)
    project.toggle_section(low)
    window.refresh()
    assert window.viewport.section_caps(box) == []


def test_a_plane_that_misses_a_model_gives_it_no_cap(scene):
    window, project, box, low, _ = scene
    other = project.add_shape("box")
    project.select([other])
    project.translate(z=5)
    project.toggle_section(low)
    window.refresh()
    assert window.viewport.section_caps(other) == []
    assert window.viewport.section_caps(box)


def test_a_wireframe_or_hidden_model_is_not_capped(scene):
    window, project, box, low, _ = scene
    project.toggle_section(low)
    project.set_appearance(box, wireframe=True)
    window.refresh()
    assert window.viewport.section_caps(box) == []


def test_the_section_can_be_turned_off_or_flipped_without_selecting_its_plane(scene):
    window, project, box, low, _ = scene
    select_plane(window, low)
    window.section_action.trigger()
    project.select([box])  # the plane is no longer selected
    window.refresh()
    assert window.section_action.isEnabled() and window.section_action.isChecked()
    assert window.flip_section_action.isEnabled()
    window.flip_section_action.trigger()
    assert low.section == "front"
    window.section_action.trigger()
    assert low.section == "off"
    assert not window.section_action.isEnabled()  # nothing to act on now


def test_capping_can_be_switched_whatever_is_selected(scene):
    window, project, box, low, _ = scene
    project.toggle_section(low)
    project.select([])
    window.refresh()
    assert window.section_caps_action.isEnabled()
    assert window.section_caps_action.text() == "Cap the cut"
