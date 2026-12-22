"""The Photo tool in the window: its panel, clicks on the photo, and the handles."""
import numpy as np
import pytest
from PIL import Image
from PySide6.QtWidgets import QApplication, QFileDialog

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
    window.choose_tool("add_photo")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: (str(picture), ""))
    QApplication.processEvents()
    window.viewport.render_window.SetSize(window.viewport.width(), window.viewport.height())
    return window


@pytest.fixture
def photo(window):
    window.photo_panel.button.click()
    window.viewport.standard_view("front")
    QApplication.processEvents()
    return window.project.planes[0]


def pixel(window, point):
    x, y = window.viewport.to_display(np.asarray(point, dtype=float))
    return x, y


def test_choosing_a_picture_adds_it_and_shows_its_settings(window):
    panel = window.photo_panel
    assert panel.isVisible() and not panel.settings_box.isVisible()
    assert "anyone you send the project to" in panel.privacy.text() and panel.privacy.isVisible()
    panel.view.setCurrentIndex(panel.view.findData("right"))
    panel.button.click()
    plane = window.project.planes[0]
    assert plane.name == "Right photo"
    assert panel.settings_box.isVisible() and panel.button.text() == "Apply"
    assert float(panel.fields["height"].text()) == pytest.approx(4)


def test_giving_up_on_the_file_window_changes_nothing(window, monkeypatch):
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args, **kwargs: ("", ""))
    window.photo_panel.button.click()
    assert window.project.planes == []


def test_a_bad_picture_shows_why(window, tmp_path):
    (tmp_path / "bad.png").write_text("no")
    window.photo_panel.add(str(tmp_path / "bad.png"))
    assert window.photo_panel.status.text() and window.project.planes == []


def test_a_photo_goes_on_the_selected_plane(window):
    plane = window.project.add_plane("x", 3)
    window.project.select([plane])
    window.refresh()
    assert not window.photo_panel.view.isVisible()
    window.photo_panel.button.click()
    assert plane.photo is not None and len(window.project.planes) == 1


def test_typing_a_width_shows_the_height_and_apply_sets_both(window, photo):
    panel = window.photo_panel
    panel.fields["width"].setText("5")
    panel.fields["width"].textEdited.emit("5")
    assert float(panel.fields["height"].text()) == pytest.approx(10)
    panel.fields["turn"].setText("20")
    panel.fields["turn"].textEdited.emit("20")
    panel.button.click()
    assert (photo.photo.width, photo.photo.height, photo.photo.turn) == pytest.approx((5, 10, 20))
    panel.fields["width"].setText("-1")
    panel.fields["width"].textEdited.emit("-1")
    panel.button.click()
    assert panel.status.text() and photo.photo.width == pytest.approx(5)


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
    panel.distance.setText("6")
    panel.button.click()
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
    window.choose_tool("add_photo")
    panel.lock.click()
    assert not photo.locked


def test_scale_handles_scale_a_photo_as_a_whole(window, photo):
    window.choose_tool("scale")
    assert window.transform_panel._radios["scale"].isEnabled() and window.gizmo.available()
    assert {h.constraint for h in window.gizmo.handles() if h.constraint} == {("free",)}


def test_remove_takes_the_photo_and_leaves_the_plane(window, photo):
    window.photo_panel.remove.click()
    assert window.project.planes == [photo] and photo.photo is None
    assert window.photo_panel.button.text() == "Choose a photo…"
