"""An animated GIF that goes once around the model (project.render_orbit, and File > Save turning picture...)."""
import numpy as np
import pytest

from meshmaster.project import Project


def a_post_off_center():
    """A wide plate with a red post at one end, so that every side looks different."""
    project = Project.new()
    project.set_unit("millimeter")
    plate = project.add_shape("box", size=(60, 20, 4), name="Plate")
    post = project.add_shape("box", size=(8, 8, 30), name="Post")
    project.move_to(x=22, y=0, z=15)
    project.set_appearance(post, color="#d02020")
    project.select([])
    return project, plate, post


def frames_of(path):
    from PIL import Image, ImageSequence
    with Image.open(path) as image:
        return [np.asarray(f.convert("RGB")).astype(int) for f in ImageSequence.Iterator(image)]


def red(frame):
    return (frame[:, :, 0] > 90) & (frame[:, :, 1] < 70)


def red_middle(frame):
    """How far across the picture the red post is, from 0 to 1."""
    return np.nonzero(red(frame))[1].mean() / frame.shape[1]


def test_the_picture_goes_around_the_model_and_repeats(tmp_path):
    from PIL import Image
    project, _, _ = a_post_off_center()
    out = tmp_path / "turn.gif"
    project.render_orbit(out, fps=8, seconds=1, size=(160, 120))
    with Image.open(out) as image:
        assert (image.size, image.n_frames, image.info["loop"]) == ((160, 120), 8, 0)
    frames = frames_of(out)
    assert all(np.abs(a - b).max() > 50 for a, b in zip(frames, frames[1:] + frames[:1]))  # the camera does move
    assert red_middle(frames[0]) > .55 and red_middle(frames[4]) < .45  # half a turn later it is on the other side


def test_nothing_touches_the_edge_of_the_picture_even_when_it_is_narrow(tmp_path):
    project, _, _ = a_post_off_center()
    for size in ((160, 90), (80, 160)):
        project.render_orbit(tmp_path / "turn.gif", fps=8, seconds=1, size=size)
        for frame in frames_of(tmp_path / "turn.gif"):
            edge = np.concatenate([frame[0], frame[-1], frame[:, 0], frame[:, -1]])
            assert (edge == 255).all()  # plain white all around


def test_a_turn_takes_the_time_asked_for(tmp_path):
    from PIL import Image, ImageSequence
    project, _, _ = a_post_off_center()
    project.render_orbit(tmp_path / "turn.gif", fps=7, seconds=1, size=(80, 60))  # 1/7 s is no whole 1/100 s
    with Image.open(tmp_path / "turn.gif") as image:
        assert sum(f.info["duration"] for f in ImageSequence.Iterator(image)) == 1000


def test_it_starts_from_the_camera_given_and_draws_only_the_models_named(tmp_path):
    from PIL import Image
    project, _, _ = a_post_off_center()
    camera = {"position": (0, -150, 15), "look_at": (0, 0, 15), "up": (0, 0, 1), "view_angle": 40}
    project.render_orbit(tmp_path / "turn.gif", fps=4, seconds=1, size=(200, 150), camera=camera)
    project.render(tmp_path / "still.png", size=(200, 150), camera=camera)
    still = np.asarray(Image.open(tmp_path / "still.png").convert("RGB")).astype(int)
    assert np.abs(frames_of(tmp_path / "turn.gif")[0] - still).mean() < 3
    project.render_orbit(tmp_path / "plate.gif", fps=4, seconds=1, size=(200, 150), camera=camera, models=["Plate"])
    assert not any(red(f).any() for f in frames_of(tmp_path / "plate.gif"))


@pytest.mark.parametrize("name, wrong, words", [
    ("turn.png", {}, "end in .gif"), ("turn.gif", {"fps": 0}, "fps"), ("turn.gif", {"fps": 60}, "fps"),
    ("turn.gif", {"seconds": .1}, "seconds"), ("turn.gif", {"degrees": 0}, "degrees"),
    ("turn.gif", {"axis": "up"}, "axis"), ("turn.gif", {"view": "sheet"}, "view"), ("turn.gif", {"background": "no such"}, "color"),
    ("turn.gif", {"seconds": 120}, "different pictures"), ("turn.gif", {"size": (0, 50)}, "size"),
    ("turn.gif", {"size": (4000, 4000)}, "too large"), ("turn.gif", {"camera": {"up": (0, 0, 1)}}, "position")])
def test_what_cannot_be_drawn_is_refused_and_writes_nothing(tmp_path, name, wrong, words):
    project, _, _ = a_post_off_center()
    with pytest.raises(ValueError, match=words):
        project.render_orbit(tmp_path / name, **wrong)
    assert not (tmp_path / name).exists()


def test_an_empty_project_is_refused(tmp_path):
    with pytest.raises(ValueError, match="nothing to draw"):
        Project.new().render_orbit(tmp_path / "turn.gif")


def test_a_script_can_write_one_only_inside_its_folder(tmp_path):
    project, _, _ = a_post_off_center()
    project.script_folder = tmp_path
    project.run_source("project.render_orbit('turn.gif', fps=3, seconds=1, size=(60, 40))")
    assert (tmp_path / "turn.gif").exists()
    with pytest.raises(Exception):
        project.run_source("project.render_orbit('../outside.gif', fps=3, seconds=1, size=(60, 40))")
    assert not (tmp_path.parent / "outside.gif").exists()


def test_it_turns_the_way_and_as_far_as_asked(tmp_path):
    project, _, _ = a_post_off_center()
    out = tmp_path / "turn.gif"

    def places(**given):
        project.render_orbit(out, view="front", fps=8, seconds=1, size=(160, 120), **given)
        return [red_middle(f) for f in frames_of(out)]

    # From the front the post starts on the right. Seen from above, counterclockwise takes it to the back first.
    project.render_orbit(out, view="front", fps=8, seconds=1, size=(160, 120), clockwise=False)
    away = [red(f).sum() for f in frames_of(out)]
    project.render_orbit(out, view="front", fps=8, seconds=1, size=(160, 120), clockwise=True)
    near = [red(f).sum() for f in frames_of(out)]
    assert away[2] < near[2]  # a quarter on: small and far, or large and near
    half = places(degrees=180)
    assert len(half) == 5 and half[0] > .55 and half[-1] < .45
    there_and_back = places(degrees=180, back_and_forth=True)
    assert len(there_and_back) == 8  # both ends once, so that it repeats without a pause
    assert there_and_back[4] == pytest.approx(half[4]) and there_and_back[7] == pytest.approx(half[1])


def test_centered_turns_to_both_sides_of_the_view(tmp_path):
    from PIL import Image
    project, _, _ = a_post_off_center()
    camera = {"position": (0, -250, 15), "look_at": (0, 0, 15), "up": (0, 0, 1)}
    given = dict(camera=camera, fps=8, seconds=2, degrees=90, size=(200, 150))
    project.render_orbit(tmp_path / "turn.gif", centered=True, **given)
    project.render(tmp_path / "still.png", size=(200, 150), camera=camera)
    frames = frames_of(tmp_path / "turn.gif")
    assert len(frames) == 5
    still = np.asarray(Image.open(tmp_path / "still.png").convert("RGB")).astype(int)
    assert np.abs(frames[2] - still).mean() < 3  # the view itself is in the middle
    # It starts 45 degrees counterclockwise (the post, on the right, farther away), then goes clockwise toward us.
    sizes = [red(f).sum() for f in frames]
    assert sizes[0] < .9 * sizes[4]


def test_a_large_sky_leaves_the_other_colors_alone(tmp_path):
    from PIL import Image
    project, _, _ = a_post_off_center()
    shades = np.linspace(0, 255, 256).astype(np.uint8)
    sky = np.stack([np.tile(shades // 2, (256, 1)), np.tile(shades[:, None], (1, 256)), np.full((256, 256), 230, np.uint8)], axis=2)
    Image.fromarray(sky).save(tmp_path / "sky.png")
    project.add_photo(str(tmp_path / "sky.png"), view="front", width=2000, height=2000)
    camera = {"position": (0, -250, 15), "look_at": (0, 0, 15), "up": (0, 0, 1)}
    project.render(tmp_path / "still.png", size=(200, 150), camera=camera)
    project.render_orbit(tmp_path / "turn.gif", camera=camera, fps=4, seconds=1, size=(200, 150), photos=True)
    still = np.asarray(Image.open(tmp_path / "still.png").convert("RGB")).astype(int)
    frame = frames_of(tmp_path / "turn.gif")[0]
    assert np.abs(frame - still)[red(still)].mean() < 6


def test_around_x_it_tumbles_and_stays_in_the_picture(tmp_path):
    project, _, _ = a_post_off_center()
    project.render_orbit(tmp_path / "turn.gif", axis="x", view="front", fps=8, seconds=1, size=(160, 120))
    frames = frames_of(tmp_path / "turn.gif")
    up = [np.nonzero(red(f))[0].mean() / 120 for f in frames]
    assert up[0] < .5 < up[4]  # the post points up, then down
    assert all((f[0] == 255).all() and (f[-1] == 255).all() for f in frames)


def test_it_can_play_once(tmp_path):
    from PIL import Image
    project, _, _ = a_post_off_center()
    project.render_orbit(tmp_path / "turn.gif", fps=4, seconds=1, size=(80, 60), loop=False)
    with Image.open(tmp_path / "turn.gif") as image:
        assert "loop" not in image.info
    frames = frames_of(tmp_path / "turn.gif")
    assert len(frames) == 5 and np.abs(frames[0] - frames[-1]).mean() < 2  # it ends where it began


def test_the_background_can_be_a_color_or_see_through(tmp_path):
    from PIL import Image, ImageSequence
    project, plate, _ = a_post_off_center()
    project.set_appearance(plate, color="white")
    project.render_orbit(tmp_path / "blue.gif", fps=4, seconds=1, size=(160, 120), background="#3050c0")
    assert all((f[0, 0] == (0x30, 0x50, 0xc0)).all() for f in frames_of(tmp_path / "blue.gif"))
    project.render_orbit(tmp_path / "clear.gif", fps=4, seconds=1, size=(160, 120), background=None, view="top")
    with Image.open(tmp_path / "clear.gif") as image:
        alphas = [np.asarray(f.convert("RGBA"))[:, :, 3] for f in ImageSequence.Iterator(image)]
    assert len(alphas) == 4
    for alpha in alphas:
        assert alpha[0, 0] == 0 and alpha[60, 80] == 255  # clear around the model; the white plate itself is not


def test_cancel_stops_it_and_writes_nothing(tmp_path):
    from meshmaster.render import Stopped, render_orbit
    project, _, _ = a_post_off_center()
    with pytest.raises(Stopped):
        render_orbit(project.models, tmp_path / "turn.gif", fps=4, seconds=1, size=(80, 60), progress=lambda done, total: done < 3)
    assert not (tmp_path / "turn.gif").exists()


# ---- The box -------------------------------------------------------------------------------------------

@pytest.fixture
def window(make_window):
    return make_window(a_post_off_center()[0])


def test_the_box_starts_with_one_rotation_in_five_seconds_from_the_view_on_screen(window):
    given = window.build_orbit_dialog().settings()
    assert {k: given[k] for k in ("axis", "degrees", "seconds", "back_and_forth", "loop", "clockwise", "background")} == {
        "axis": "z", "degrees": 360, "seconds": 5, "back_and_forth": False, "loop": True, "clockwise": True, "background": "#ffffff"}
    assert given["camera"]["position"] == pytest.approx(list(window.viewport.camera_view().position))


def test_the_box_says_how_long_and_how_large_and_refuses_too_much(window):
    box = window.build_orbit_dialog()
    box.measure()
    assert box.summary_label.text().startswith("5 seconds, 60 frames, roughly ")
    box.back_check.setChecked(True)
    box.degrees_spin.setValue(90)
    assert box.summary_label.text().startswith("2.5 seconds, 30 frames")
    box.back_check.setChecked(False)
    box.degrees_spin.setValue(360)
    box.seconds_spin.setValue(120)
    assert not box.save_button.isEnabled() and "different pictures" in box.summary_label.text()


def test_the_preview_plays_what_is_chosen(window, qapp):
    from PySide6.QtTest import QTest
    box = window.build_orbit_dialog()
    box.show()
    try:
        QTest.qWait(1500)
        assert len(box._pictures) >= 2  # it moves
        first = box._preview(0).toImage()
        assert max(first.width(), first.height()) == 360
        box.start_combo.setCurrentIndex(box.start_combo.findData("top"))
        assert box._preview(0).toImage() != first
        box.width_spin.setValue(300)
        box.height_spin.setValue(600)
        assert (box._preview(0).width(), box._preview(0).height()) == (180, 360)
        box._set_background(None)
        corner = box._preview(0).toImage()
        assert corner.pixelColor(0, 0) != corner.pixelColor(8, 0)  # the checkerboard of see-through
        box.centered_check.setChecked(True)
        box.degrees_spin.setValue(90)
        assert box.summary_label.text().startswith("45\N{DEGREE SIGN} to each side") and box._turns[0][0] == -45
        box.seconds_spin.setValue(120)
        box.fps_spin.setValue(50)
        box._play()  # answers that cannot be used stop it, without an error
    finally:
        box.reject()
    assert box._table is None and not box._timer.isActive()


def test_the_estimate_is_near_the_real_size(window, tmp_path):
    box = window.build_orbit_dialog()
    from meshmaster.render import estimate_orbit_bytes
    box.measure()
    guess = estimate_orbit_bytes(box._sample, (600, 450), 12)
    window.project.render_orbit(tmp_path / "turn.gif", seconds=1, size=(600, 450), camera=box.settings()["camera"])
    assert .4 < guess / (tmp_path / "turn.gif").stat().st_size < 2.5


def test_saving_from_the_menu_writes_the_gif_and_remembers_the_answers(window, monkeypatch, tmp_path):
    from PIL import Image
    from PySide6.QtWidgets import QFileDialog

    from meshmaster.orbit_dialog import OrbitDialog

    def answer(box):
        box.seconds_spin.setValue(1)
        box.fps_spin.setValue(4)
        box.width_spin.setValue(100)
        box.height_spin.setValue(80)
        box.start_combo.setCurrentIndex(box.start_combo.findData("front"))
        box._set_background("#123456")
        return True

    monkeypatch.setattr(OrbitDialog, "exec", answer)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(tmp_path / "turn"), "")))
    window.save_orbit_action.trigger()
    with Image.open(tmp_path / "turn.gif") as image:
        assert (image.size, image.n_frames) == ((100, 80), 4)
    assert (frames_of(tmp_path / "turn.gif")[0][0, 0] == (0x12, 0x34, 0x56)).all()
    again = window.build_orbit_dialog()
    assert (again.seconds_spin.value(), again.background, again.start_combo.currentData()) == (1, "#123456", "front")
    assert window.save_orbit_action in window.menuBar().actions()[0].menu().actions()


def test_the_file_menu_says_why_when_there_is_nothing_to_save(make_window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    window, said = make_window(Project.new()), []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a: said.append(a[-1])))
    window.save_orbit_action.trigger()
    assert len(said) == 1 and "nothing to draw" in said[0]
