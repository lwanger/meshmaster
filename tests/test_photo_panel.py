"""Photos in the Plane tool: adding one, its settings with their live preview, clicks on it, and the handles."""
import numpy as np
import pytest
from PIL import Image
from PySide6.QtWidgets import QApplication, QFileDialog

from meshmaster.plane_panel import ON_SELECTED
from meshmaster.project import Project
from tests.test_viewport import click


@pytest.fixture
def picture(tmp_path):
    path = tmp_path / "picture.png"
    Image.new("RGB", (40, 80), "red").save(path)
    return path


@pytest.fixture
def window(make_window, picture, monkeypatch):
    project = Project.new()
    project.add_shape("box", size=(2, 2, 4))
    project.select([])
    window = make_window(project)
    window.resize(1280, 800)
    window.show()
    window.choose_tool("add_plane")
    window.plane_panel.with_photo.click()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: (str(picture), ""))
    QApplication.processEvents()
    window.viewport.render_window.SetSize(window.viewport.width(), window.viewport.height())
    return window


@pytest.fixture
def photo(window):
    window.plane_panel.button.click()
    window.viewport.standard_view("front")
    QApplication.processEvents()
    return window.project.planes[0]


def pixel(window, point):
    x, y = window.viewport.to_display(np.asarray(point, dtype=float))
    return x, y


def type_in(window, name, text):
    field = window.photo_panel.fields[name]
    field.setText(text)
    field.textEdited.emit(text)


def drawn_size(window, plane):
    """The width and height of the photo as the view shows it now."""
    corners = np.array(window.viewport._plane_actors[id(plane)].GetMapper().GetInput().GetPoints().GetData())
    return np.linalg.norm(corners[1] - corners[0]), np.linalg.norm(corners[3] - corners[0])


def test_the_page_adds_a_plane_until_photo_is_ticked(window):
    page = window.plane_panel
    assert page.button.text() == "Choose a photo…" and page.privacy.isVisible() and page.view.isVisible()
    assert "anyone you send the project to" in page.privacy.text()
    assert page.plane_kind.currentText() == "XZ" and page.view.currentData() == "front"
    assert float(page.fields["offset"].text()) > 1  # behind the box, which is 2 deep
    page.with_photo.click()
    assert page.button.text() == "Add plane" and not page.view.isVisible() and not page.privacy.isVisible()
    page.button.click()
    [plane] = window.project.planes
    assert plane.photo is None and plane.axis == "z"


def test_the_kind_of_plane_gives_the_views_and_the_page_then_shows_the_photo(window):
    page = window.plane_panel
    page.plane_kind.setCurrentText("YZ")
    page.plane_kind.activated.emit(page.plane_kind.currentIndex())
    assert [page.view.itemData(i) for i in range(page.view.count())] == ["right", "left"]
    page.button.click()
    [plane] = window.project.planes
    assert plane.name == "Right photo" and plane.origin[0] < -1
    assert window.photo_panel.isVisible() and page.button.text() == "Apply" and not page.button.isEnabled()
    assert page.with_photo.isChecked() and not page.plane_kind.isVisible()
    assert float(window.photo_panel.fields["height"].text()) == pytest.approx(4)
    assert window.project.undo_steps == 2  # the box and the photo


def test_a_typed_offset_is_used(window):
    page = window.plane_panel
    page.fields["offset"].setText("7")
    page.fields["offset"].textEdited.emit("7")
    window.refresh()
    page.button.click()
    assert window.project.planes[0].origin == pytest.approx((0, 7, window.project.models[0].center[2]))


def test_giving_up_on_the_file_window_changes_nothing(window, monkeypatch):
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: ("", ""))
    window.plane_panel.button.click()
    assert window.project.planes == [] and window.plane_panel.with_photo.isChecked()


def test_a_bad_picture_shows_why(window, tmp_path):
    (tmp_path / "bad.png").write_text("no")
    window.plane_panel.add_photo(str(tmp_path / "bad.png"))
    assert window.plane_panel.status.text() and window.project.planes == []


def test_a_photo_goes_on_the_selected_plane(window):
    page, plane = window.plane_panel, window.project.add_plane("x", 3)
    window.project.select([plane])
    window.refresh()
    assert page.plane_kind.currentText() == ON_SELECTED and not page.view.isVisible()
    assert not page.fields["offset"].isVisible()
    page.button.click()
    assert plane.photo is not None and len(window.project.planes) == 1


def test_a_photo_parallel_to_a_face_is_one_undo_step_and_reads_from_outside(window):
    page, project = window.plane_panel, window.project
    box = project.models[0]
    index = int(np.argmin([box.mesh.vertices[t].mean(axis=0)[0] for t in box.mesh.triangles]))  # the left face
    project.select_face(box, index)
    window.refresh()
    steps = project.undo_steps
    page.button.click()
    [plane] = project.planes
    assert plane.photo.facing == pytest.approx((-1, 0, 0)) and project.undo_steps == steps + 1
    project.undo()
    assert project.planes == []


def test_a_bad_picture_for_a_parallel_plane_leaves_no_plane(window, tmp_path):
    (tmp_path / "bad.png").write_text("no")
    window.project.select_face(window.project.models[0], 0)
    window.refresh()
    window.plane_panel.add_photo(str(tmp_path / "bad.png"))
    assert window.plane_panel.status.text() and window.project.planes == []


def test_another_plane_can_be_added_while_a_photo_is_selected(window, photo):
    page = window.plane_panel
    page.another.click()
    assert page.button.text() == "Add plane" and page.plane_kind.isVisible() and not window.photo_panel.isVisible()
    page.button.click()
    assert len(window.project.planes) == 2 and window.project.planes[1].photo is None


def test_the_add_menu_starts_with_photo_ticked(window, photo):
    window.choose_tool("select")
    assert not window.plane_panel._wants_photo
    window.add_photo_action.trigger()
    page = window.plane_panel
    assert window.active_tool() == "add_plane" and page.with_photo.isChecked()
    assert page.button.text() == "Choose a photo…" and page.button.isEnabled()


def test_typing_a_size_shows_at_once_and_apply_keeps_it(window, photo):
    panel, button, steps = window.photo_panel, window.plane_panel.button, window.project.undo_steps
    type_in(window, "width", "5")
    assert float(panel.fields["height"].text()) == pytest.approx(10)
    assert drawn_size(window, photo) == pytest.approx((5, 10)) and photo.photo.width == pytest.approx(2)
    type_in(window, "turn", "20")
    window.refresh()  # something else redraws the view
    assert drawn_size(window, photo) == pytest.approx((5, 10))
    button.click()
    assert (photo.photo.width, photo.photo.height, photo.photo.turn) == pytest.approx((5, 10, 20))
    assert window.project.undo_steps == steps + 1 and not button.isEnabled()
    type_in(window, "width", "-1")
    assert drawn_size(window, photo) == pytest.approx((5, 10))
    button.click()
    assert window.plane_panel.status.text() and photo.photo.width == pytest.approx(5)


def test_turning_shows_at_once(window, photo):
    type_in(window, "turn", "90")
    points = np.array(window.viewport._plane_actors[id(photo)].GetMapper().GetInput().GetPoints().GetData())
    assert np.ptp(points[:, 0]) == pytest.approx(4) and np.ptp(points[:, 2]) == pytest.approx(2)
    assert photo.photo.turn == pytest.approx(0)


def test_scale_by_resizes_both_ways(window, photo):
    panel = window.photo_panel
    type_in(window, "scale", "3")
    assert [float(panel.fields[n].text()) for n in ("width", "height")] == pytest.approx([6, 12])
    assert drawn_size(window, photo) == pytest.approx((6, 12))
    type_in(window, "width", "4")
    assert panel.fields["scale"].text() == "1" and drawn_size(window, photo) == pytest.approx((4, 8))
    panel.size_reset.click()
    assert drawn_size(window, photo) == pytest.approx((2, 4)) and not window.plane_panel.button.isEnabled()


def test_without_uniform_the_photo_is_stretched_and_can_go_back(window, photo):
    panel, button = window.photo_panel, window.plane_panel.button
    assert not panel.unstretch.isVisible() and not panel.fields["scale_width"].isVisible()
    panel.uniform.click()
    assert panel.fields["scale_width"].isVisible() and not panel.fields["scale"].isVisible()
    type_in(window, "scale_width", "3")
    type_in(window, "scale_height", "2")
    assert drawn_size(window, photo) == pytest.approx((6, 8))
    type_in(window, "height", "5")
    button.click()
    assert (photo.photo.width, photo.photo.height) == pytest.approx((6, 5))
    assert panel.unstretch.isVisible()
    panel.uniform.click()
    type_in(window, "width", "12")
    assert drawn_size(window, photo) == pytest.approx((12, 10))  # uniform keeps the shape it has
    panel.unstretch.click()
    button.click()
    assert (photo.photo.width, photo.photo.height, photo.photo.stretch) == pytest.approx((12, 24, 1))


def test_leaving_the_tool_drops_what_was_typed(window, photo):
    type_in(window, "width", "5")
    window.choose_tool("select")
    assert drawn_size(window, photo) == pytest.approx((2, 4)) and photo.photo.width == pytest.approx(2)
    window.choose_tool("add_plane")
    assert float(window.photo_panel.fields["width"].text()) == pytest.approx(2)


def test_a_typed_size_survives_an_opacity_change(window, photo):
    type_in(window, "width", "5")
    window.photo_panel.opacity.setValue(50)
    assert photo.photo.opacity == pytest.approx(0.5) and drawn_size(window, photo) == pytest.approx((5, 10))


def test_the_slider_makes_one_undo_step(window, photo):
    panel, steps = window.photo_panel, []
    panel.opacity.setSliderDown(True)
    for value in (80, 60, 40):
        panel.opacity.setValue(value)
        steps.append(photo.photo.opacity)
        assert window.viewport._plane_actors[id(photo)].GetProperty().GetOpacity() == pytest.approx(value / 100)
    assert steps == [1.0, 1.0, 1.0]  # only shown so far
    panel.opacity.setSliderDown(False)
    assert photo.photo.opacity == pytest.approx(0.4)
    window.project.undo()
    assert window.project.planes[0].photo.opacity == 1.0


def test_two_clicks_and_a_distance_resize_the_photo(window, photo):
    panel, project = window.photo_panel, window.project
    a, b = photo.origin + [0.6, 0, -1.5], photo.origin + [0.6, 0, 0.5]  # the box is in front of them
    height = photo.photo.height
    panel.two_points.click()
    click(window, *pixel(window, a))
    click(window, *pixel(window, b))
    assert len(panel.points()) == 2 and panel.points()[0] == pytest.approx(a, abs=0.05)
    assert float(panel.distance.text()) == pytest.approx(2, abs=0.05)
    assert project.plane_selection == [photo]  # the clicks picked points, not models
    assert "Step 3 of 3" in panel.hint.text()
    panel.distance.setText("6")
    panel.distance.textEdited.emit("6")
    first, second = panel.shown_points()
    assert first == pytest.approx(a, abs=0.05) and np.linalg.norm(second - first) == pytest.approx(6)
    shown = drawn_size(window, photo)
    assert shown[1] == pytest.approx(height * 3, rel=0.03) and photo.photo.height == pytest.approx(height)
    window.plane_panel.button.click()
    assert photo.photo.height == pytest.approx(height * 3, rel=0.03)
    assert panel.points() == [] and not panel.two_points.isChecked()
    assert window.viewport.click_picks_photo_points is None


def test_a_click_beside_the_photo_says_so(window, photo):
    panel = window.photo_panel
    panel.two_points.click()
    click(window, *pixel(window, photo.origin + [3, 0, 0]))
    assert panel.points() == [] and "beside" in panel.hint.text()


def test_leaving_the_tool_ends_the_picking(window, photo):
    window.photo_panel.two_points.click()
    window.choose_tool("move")
    assert window.viewport.click_picks_photo_points is None


def test_a_locked_photo_is_not_picked_or_dragged(window, photo):
    panel, view = window.photo_panel, window.viewport
    place = pixel(window, photo.origin + [0, 0, 0])
    window.project.set_appearance(window.project.models[0], visible=False)
    window.refresh()
    assert view.pick_at(*place)[1] is photo or photo in view.pick_at(*place)
    panel.lock.click()
    assert photo.locked and not panel.fields["width"].isEnabled() and not panel.two_points.isEnabled()
    assert photo not in [x for x in view.pick_at(*place) if x is not None]
    window.choose_tool("move")
    assert not window.gizmo.available() and "locked" in window.transform_panel.status.text()
    window.choose_tool("add_plane")
    panel.lock.click()
    assert not photo.locked


def test_scale_handles_scale_a_photo_as_a_whole(window, photo):
    window.choose_tool("scale")
    assert window.transform_panel._radios["scale"].isEnabled() and window.gizmo.available()
    assert {h.constraint for h in window.gizmo.handles() if h.constraint} == {("free",)}


def test_unticking_photo_takes_it_off_and_leaves_the_plane(window, photo):
    window.plane_panel.with_photo.click()
    assert window.project.planes == [photo] and photo.photo is None
    assert window.plane_panel.button.text() == "Add plane" and not window.plane_panel.with_photo.isChecked()
    window.project.undo()
    window.refresh()
    assert photo.photo is not None and window.plane_panel.with_photo.isChecked()


def test_giving_up_on_two_points_shows_the_photo_as_it_was(window, photo):
    panel = window.photo_panel
    panel.two_points.click()
    panel.add_point(photo.origin)
    panel.add_point(photo.origin + [0, 0, 1])
    panel.distance.setText("5")
    panel.distance.textEdited.emit("5")
    assert drawn_size(window, photo) == pytest.approx((10, 20))
    panel.two_points.click()
    assert drawn_size(window, photo) == pytest.approx((2, 4)) and panel.points() == []


def test_a_photo_can_be_edited_from_the_list_and_from_the_select_tool(window, photo):
    window.choose_tool("select")
    assert "Edit photo" in window.select_panel.text()
    window.select_panel.linkActivated.emit("photo")
    assert window.active_tool() == "add_plane" and window.photo_panel.isVisible()
    window.choose_tool("select")
    rows = window.model_list
    index = next(i for i, entry in enumerate(rows._entries) if entry[0] == "plane" and entry[1] is photo)
    items = {rows.menu_label(a): a for a in rows.context_menu(index).actions()}
    items["Edit photo…"].trigger()
    assert window.active_tool() == "add_plane" and window.plane_panel.button.text() == "Apply"


def test_a_photo_can_be_added_to_a_plane_from_the_list(window):
    plane = window.project.add_plane("y", 3)
    window.choose_tool("select")
    window.project.select([plane])
    window.refresh()
    assert "Edit photo" not in window.select_panel.text()
    rows = window.model_list
    index = next(i for i, entry in enumerate(rows._entries) if entry[0] == "plane" and entry[1] is plane)
    items = {rows.menu_label(a): a for a in rows.context_menu(index).actions()}
    items["Add a photo…"].trigger()
    assert window.plane_panel.plane_kind.currentText() == ON_SELECTED
