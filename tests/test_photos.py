"""Photos on planes: a picture to model against."""
import numpy as np
import pytest
from PIL import Image

from meshmaster.project import Project


@pytest.fixture
def picture(tmp_path):
    """A picture 40 wide and 80 tall: red above, blue below."""
    image = Image.new("RGB", (40, 80), "red")
    image.paste("blue", (0, 40, 40, 80))
    path = tmp_path / "picture.png"
    image.save(path)
    return path


@pytest.fixture
def project():
    project = Project.new()
    project.add_shape("box", size=(2, 2, 4))
    return project


def test_a_photo_goes_behind_the_models_upright_and_as_tall_as_they_are(project, picture):
    plane = project.add_photo(picture)
    assert plane.photo.height == pytest.approx(4) and plane.photo.width == pytest.approx(2)
    assert plane.photo.up == pytest.approx((0, 0, 1)) and plane.photo.across == pytest.approx((1, 0, 0))
    assert plane.origin[1] > 1 and plane.origin[2] == pytest.approx(project.models[0].center[2])
    assert plane.name == "Front photo" and project.plane_selection == [plane]


@pytest.mark.parametrize("view", ["front", "back", "left", "right", "top", "bottom"])
def test_a_photo_reads_correctly_from_its_view(project, picture, tmp_path, view):
    project.add_photo(picture, view=view, height=20)
    project.render(tmp_path / "look.png", view=view, size=(200, 200), perspective=False)
    pixels = np.asarray(Image.open(tmp_path / "look.png").convert("RGB")).astype(int)
    red = np.argwhere((pixels[..., 0] > 200) & (pixels[..., 1] < 80) & (pixels[..., 2] < 80))
    blue = np.argwhere((pixels[..., 2] > 200) & (pixels[..., 1] < 80) & (pixels[..., 0] < 80))
    assert len(red) > 100 and len(blue) > 100
    assert red[:, 0].mean() < blue[:, 0].mean()  # red is above blue


def test_render_can_leave_photos_out(project, picture, tmp_path):
    project.add_photo(picture, height=20)
    project.render(tmp_path / "look.png", view="front", size=(100, 100), photos=False)
    pixels = np.asarray(Image.open(tmp_path / "look.png").convert("RGB")).astype(int)
    assert not ((pixels[..., 0] > 200) & (pixels[..., 1] < 80)).any()


def test_a_photo_goes_on_a_plane_that_is_there(project, picture):
    plane = project.add_plane("x", 5)
    assert project.add_photo(picture, view="right", plane=plane) is plane
    assert plane.origin[0] == pytest.approx(5) and len(project.planes) == 1
    with pytest.raises(ValueError, match="edge-on"):
        project.add_photo(picture, view="front", plane=plane)


def test_move_rotate_and_scale_act_on_the_photo(project, picture):
    plane = project.add_photo(picture, height=10)
    start = plane.origin.copy()
    project.translate(x=3, on=plane)
    assert plane.origin == pytest.approx(start + [3, 0, 0])
    project.scale(2, on=plane)
    assert plane.photo.height == pytest.approx(20) and plane.photo.width == pytest.approx(10)
    assert plane.origin == pytest.approx(start + [3, 0, 0])
    project.rotate("y", 90, on=plane)
    assert abs(plane.photo.up[0]) == pytest.approx(1)
    with pytest.raises(ValueError, match="proportions"):
        project.scale(x=2, on=plane)
    assert plane.photo.height == pytest.approx(20)


def test_a_plane_without_a_photo_still_cannot_be_scaled(project, picture):
    bare, photo = project.add_plane("z", 0), project.add_photo(picture)
    project.select([bare, photo])
    assert not project.can_scale()
    with pytest.raises(ValueError):
        project.scale(2)


def test_set_photo_changes_only_what_is_given_as_one_undo_step(project, picture):
    plane = project.add_photo(picture, height=10)
    project.set_photo(plane, width=8, turn=30, opacity=0.4)
    assert (plane.photo.height, plane.photo.turn, plane.photo.opacity) == pytest.approx((16, 30, 0.4))
    project.set_photo(plane, turn=0)
    assert plane.photo.up == pytest.approx((0, 0, 1)) and plane.photo.opacity == 0.4
    project.undo()
    project.undo()
    assert project.planes[0].photo.height == pytest.approx(10) and project.planes[0].photo.opacity == 1.0


@pytest.mark.parametrize("bad", [{}, {"width": 0}, {"width": 1, "height": 0}, {"opacity": 2}, {"turn": float("nan")}])
def test_settings_that_make_no_sense_are_refused(project, picture, bad):
    plane = project.add_photo(picture)
    before = plane.photo
    with pytest.raises(ValueError):
        project.set_photo(plane, **bad)
    assert plane.photo is before


def test_both_sizes_stretch_the_photo_and_that_is_saved(project, picture, tmp_path):
    plane = project.add_photo(picture, height=10)
    project.set_photo(plane, width=6, height=3)
    assert (plane.photo.width, plane.photo.height) == pytest.approx((6, 3))
    project.set_photo(plane, width=12)  # one size alone keeps the shape it has
    assert plane.photo.height == pytest.approx(6)
    project.save(tmp_path / "p.meshmaster")
    loaded = Project.open(tmp_path / "p.meshmaster").planes[0].photo
    assert (loaded.width, loaded.height) == pytest.approx((12, 6))


def test_an_offset_places_the_new_plane(project, picture):
    plane = project.add_photo(picture, view="left", offset=9)
    assert plane.axis == "x" and plane.origin[0] == pytest.approx(9)
    with pytest.raises(ValueError, match="new plane"):
        project.add_photo(picture, view="left", plane=plane, offset=3)


def test_a_locked_photo_stays_put_while_models_move(project, picture):
    plane, box = project.add_photo(picture, height=10), project.models[0]
    project.set_photo(plane, locked=True)
    origin, center = plane.origin.copy(), np.array(box.center)
    for change in (lambda: project.translate(x=1, on=plane), lambda: project.scale(2, on=plane),
                   lambda: project.set_photo(plane, height=5), lambda: project.resize_photo(plane, origin, origin + [0, 0, 1], 2)):
        with pytest.raises(ValueError, match="locked"):
            change()
    project.select([box, plane])
    project.translate(x=1)
    assert plane.origin == pytest.approx(origin) and np.array(box.center) == pytest.approx(center + [1, 0, 0])
    project.set_photo(plane, opacity=0.5)  # it can still be seen through
    project.set_photo(plane, locked=False)
    project.translate(x=1, on=plane)
    assert plane.origin == pytest.approx(origin + [1, 0, 0])


def test_two_points_set_the_size_and_the_first_stays_where_it_is(project, picture):
    plane = project.add_photo(picture, height=10)
    a = plane.origin + [-2, 0, -3]
    b = plane.origin + [-2, 0, 1]
    middle = plane.origin.copy()
    project.resize_photo(plane, a, b, 8)  # they were 4 apart
    assert plane.photo.height == pytest.approx(20)
    assert plane.origin == pytest.approx(a + 2 * (middle - a))
    with pytest.raises(ValueError, match="different"):
        project.resize_photo(plane, a, a, 8)
    with pytest.raises(ValueError, match="more than zero"):
        project.resize_photo(plane, a, b, 0)


def test_a_photo_is_saved_in_the_project_and_comes_back(project, picture, tmp_path):
    plane = project.add_photo(picture, view="right", height=10, opacity=0.3)
    project.set_photo(plane, turn=15, locked=True)
    data = plane.photo.data
    project.save(tmp_path / "p.meshmaster")
    picture.unlink()
    back = Project.open(tmp_path / "p.meshmaster").planes[0]
    assert back.photo.data == data and back.locked and back.origin == pytest.approx(plane.origin)
    assert (back.photo.height, back.photo.turn, back.photo.opacity) == pytest.approx((10, 15, 0.3))


def test_changing_the_unit_keeps_the_photo_with_its_models(project, picture):
    plane = project.add_photo(picture)
    project.set_unit("millimeter" if project.unit != "millimeter" else "centimeter")
    assert plane.photo.height == pytest.approx(project.models[0].size[2])


def test_removing_a_photo_leaves_the_plane(project, picture):
    plane = project.add_photo(picture)
    project.remove_photo(plane)
    assert plane.photo is None and project.planes == [plane]
    project.undo()
    assert project.planes[0].photo is not None
    project.remove_photo(project.planes[0])
    with pytest.raises(ValueError, match="no photo"):
        project.set_photo(project.planes[0], opacity=0.5)


def test_where_and_when_a_photo_was_taken_is_not_kept(project, tmp_path):
    image = Image.new("RGB", (30, 20), "green")
    exif = image.getexif()
    exif[0x010F] = "SecretCamera"
    exif[0x0112] = 6  # taken with the phone on its side
    exif.get_ifd(0x8825)[1] = "N"
    image.save(tmp_path / "phone.jpg", exif=exif)
    plane = project.add_photo(tmp_path / "phone.jpg")
    assert b"SecretCamera" not in plane.photo.data and b"Exif" not in plane.photo.data
    assert plane.photo.pixels == (20, 30)  # turned upright


def test_a_big_photo_is_made_smaller(project, tmp_path):
    Image.new("RGB", (5000, 2500), "green").save(tmp_path / "big.jpg")
    assert project.add_photo(tmp_path / "big.jpg").photo.pixels == (2048, 1024)


def test_a_file_that_is_no_picture_is_refused_and_changes_nothing(project, tmp_path):
    (tmp_path / "not.jpg").write_text("hello")
    with pytest.raises(ValueError):
        project.add_photo(tmp_path / "not.jpg")
    assert project.planes == []


def test_a_script_can_only_take_photos_from_its_own_folder(project, picture, tmp_path):
    folder = tmp_path / "mine"
    folder.mkdir()
    project.script_folder = str(folder)
    with pytest.raises(ValueError):
        project.run_source(f"project.add_photo({str(picture)!r})")
    (folder / "ok.png").write_bytes(picture.read_bytes())
    project.run_source("project.add_photo('ok.png')")
    assert project.planes[0].photo is not None


def test_a_copy_of_a_photo_plane_keeps_the_photo(project, picture):
    plane = project.add_photo(picture)
    project.set_photo(plane, locked=True)
    copy = plane.copy("Copy")
    assert copy.photo == plane.photo and not copy.locked


def test_describe_tells_about_the_photo(project, picture):
    project.add_plane("z", 0)
    project.add_photo(picture, height=10)
    planes = project.describe()["planes"]
    assert planes[0]["photo"] is None
    assert planes[1]["photo"] == {"width": 5.0, "height": 10.0, "turn": 0.0, "opacity": 1.0, "locked": False}
