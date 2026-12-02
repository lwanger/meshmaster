"""Ticket 38 foundation: an assistant can read the project as plain data and see it as a picture, with no window."""
import json
import struct

import pytest

from meshmaster.project import Project


def two_models():
    project = Project.new()
    project.set_unit("millimeter")
    box = project.add_shape("box", size=(40, 20, 20), name="Base")
    ball = project.add_shape("sphere", name="Ball")
    project.select([ball])
    project.translate(x=40)  # beside the box, so it shows
    project.select([])
    return project, box


def test_describe_gives_plain_data_for_every_model():
    project, _ = two_models()

    info = project.describe()

    assert info["unit"] == "millimeter"
    base = next(m for m in info["models"] if m["name"] == "Base")
    assert base["size"] == pytest.approx([40, 20, 20])
    assert base["volume"] == pytest.approx(16000, rel=1e-3)
    assert base["closed"] is True
    assert base["triangles"] == 12
    assert base["visible"] is True and base["group"] is None
    assert len(base["min"]) == 3 and len(base["max"]) == 3
    json.dumps(info)  # nothing but numbers, text, lists and dicts


def test_describe_names_groups_planes_scripts_and_the_selection():
    project, box = two_models()
    project.group([box, "Ball"], name="Pair")
    project.add_plane("z", 5)
    project.add_script("make", "pass")
    project.select([box])

    info = project.describe()

    assert [g["name"] for g in info["groups"]] == ["Pair"]
    assert info["groups"][0]["members"] == ["Base", "Ball"]
    assert next(m for m in info["models"] if m["name"] == "Base")["group"] == "Pair"
    assert len(info["planes"]) == 1
    assert info["scripts"] == ["make"]
    assert info["selected"] == ["Base"]


def png_size(path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


@pytest.mark.parametrize("view", ["iso", "front", "top", "right"])
def test_render_writes_a_png_of_the_requested_size(tmp_path, view):
    project, _ = two_models()
    out = tmp_path / "view.png"

    project.render(out, view=view, size=(320, 200))

    assert png_size(out) == (320, 200)


def test_render_rejects_an_unknown_view_and_an_empty_project(tmp_path):
    project, _ = two_models()
    with pytest.raises(ValueError, match="view"):
        project.render(tmp_path / "a.png", view="sideways")
    with pytest.raises(ValueError, match="nothing"):
        Project.new().render(tmp_path / "b.png")


def test_render_shows_the_picture_not_a_blank_frame(tmp_path):
    from PIL import Image
    project, _ = two_models()
    out = tmp_path / "view.png"
    project.render(out, size=(200, 200))

    colors = Image.open(out).convert("RGB").getcolors(maxcolors=100000)
    assert len(colors) > 5


def test_render_can_limit_itself_to_named_models(tmp_path):
    from PIL import Image
    project, _ = two_models()
    all_, one = tmp_path / "all.png", tmp_path / "one.png"
    project.render(all_, size=(200, 200))
    project.render(one, size=(200, 200), models=["Base"])

    assert Image.open(all_).tobytes() != Image.open(one).tobytes()


def test_a_contact_sheet_shows_four_views_in_one_picture(tmp_path):
    from PIL import Image
    project, _ = two_models()
    sheet, single = tmp_path / "sheet.png", tmp_path / "single.png"
    project.render(sheet, view="sheet", size=(400, 300))
    project.render(single, view="iso", size=(400, 300))
    assert png_size(sheet) == (400, 300)
    assert Image.open(sheet).tobytes() != Image.open(single).tobytes()
    colors = Image.open(sheet).convert("RGB").getcolors(maxcolors=100000)
    assert len(colors) > 5
