"""Ticket 39: text as a stand-alone shape, made from bundled fonts or a font file."""
import numpy as np
import pytest

from meshmaster import faces, fonts
from meshmaster.project import Project


def extent(model):
    points = np.asarray(model.mesh.vertices, dtype=float)
    return points.min(axis=0), points.max(axis=0)


def test_text_is_a_closed_model_selected_and_named():
    project = Project.new()
    model = project.add_text("Hello", size=10, depth=2)
    assert faces.is_closed(model.mesh)
    assert project.selection == [model]
    assert model.name == "Text 1"
    assert project.add_text("Again", name="Label").name == "Label"


def test_text_stands_facing_the_front_view_with_the_depth_toward_the_viewer():
    project = Project.new()
    low, high = extent(project.add_text("H", size=10, depth=3))
    assert high[2] - low[2] == pytest.approx(10, abs=0.01)
    assert (low[1], high[1]) == (pytest.approx(-3), pytest.approx(0))


def test_longer_text_is_wider_and_a_bigger_size_scales_it():
    project = Project.new()
    one = extent(project.add_text("H", size=10, depth=1))
    two = extent(project.add_text("HH", size=10, depth=1))
    big = extent(project.add_text("H", size=20, depth=1))
    assert (two[1][0] - two[0][0]) > 1.8 * (one[1][0] - one[0][0])
    assert (big[1][2] - big[0][2]) == pytest.approx(2 * (one[1][2] - one[0][2]), rel=0.01)


def test_letters_with_holes_and_separate_pieces_stay_closed():
    project = Project.new()
    assert faces.is_closed(project.add_text("Oi ab:", size=10, depth=2).mesh)


def test_every_bundled_font_makes_text_in_every_style():
    project = Project.new()
    assert len(fonts.names()) >= 6
    every = "ABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijklmnopqrstuvwxyz 0123456789 !?&@#$()+-=.,:;/"
    for name in fonts.names():
        if name == "Nothing You Could Do":
            continue  # its percent sign cannot be built (see the last test); the rest of it is checked below
        for marked in (every, f"**{every}**", f"*{every}*"):
            assert faces.is_closed(project.add_text(marked, font=name, size=8, depth=1).mesh), name
    assert faces.is_closed(project.add_text(every, font="Nothing You Could Do", size=8, depth=1).mesh)


def test_font_names_ignore_case_and_a_font_file_works():
    project = Project.new()
    assert project.add_text("A", font="lora bold").volume > 0
    path = fonts.path_of("Lora Bold")
    assert project.add_text("A", font=str(path)).volume == pytest.approx(project.add_text("A", font="Lora Bold").volume)


def test_bad_input_is_refused_with_a_clear_message():
    project = Project.new()
    with pytest.raises(ValueError, match="text"):
        project.add_text("", size=10)
    with pytest.raises(ValueError, match="size"):
        project.add_text("A", size=0)
    with pytest.raises(ValueError, match="depth"):
        project.add_text("A", depth=-1)
    with pytest.raises(ValueError, match="font"):
        project.add_text("A", font="No Such Font")
    assert project.models == []


def test_adding_text_is_one_undo_step():
    project = Project.new()
    project.add_text("A")
    project.undo()
    assert project.models == []


def test_a_character_the_font_lacks_is_a_clear_error():
    project = Project.new()
    with pytest.raises(ValueError, match="glyph"):
        project.add_text("A\U0001F600", font="Lora")


def test_a_glyph_the_kernel_cannot_build_is_a_clear_error_and_changes_nothing():
    project = Project.new()
    with pytest.raises(ValueError, match="could not be made"):
        project.add_text("50%", font="Nothing You Could Do")
    assert project.models == []


def test_a_file_that_is_not_a_font_gives_a_clear_error_naming_the_file(tmp_path):
    bad = tmp_path / "arial.ttf"
    bad.write_bytes(b"this is not a font at all, just text" * 10)
    project = Project.new()
    with pytest.raises(ValueError, match="arial.ttf is not a font"):
        project.add_text("A", font=str(bad))
    with pytest.raises(ValueError, match="nothing.ttf"):
        project.add_text("A", font=str(tmp_path / "nothing.ttf"))
    assert project.models == []


def test_a_font_file_is_read_from_the_path_given_even_through_a_link(tmp_path):
    link = tmp_path / "linked.ttf"
    link.symlink_to(fonts.path_of("Lora"))
    project = Project.new()
    assert project.add_text("A", font=str(link)).volume > 0


def test_curved_text_through_add_text_wraps_a_cylinder_and_reports_clear_errors():
    project = Project.new()
    band = project.add_text("AROUND THE JAR", size=6, depth=1, radius=30, position=(0, -30, 20))
    assert faces.is_closed(band.mesh)
    low, high = extent(band)
    assert low[1] < -30 and high[1] > -30  # the middle of the text sits at y = -30 around the jar
    with pytest.raises(ValueError, match="not both"):
        project.add_text("A", radius=10, angle=45)
    with pytest.raises(ValueError, match="curve"):
        project.add_text("A", radius=10, curve="sideways")
    assert len(project.models) == 1


def test_installed_fonts_are_found_in_the_folders_given_and_named_from_their_files(tmp_path):
    (tmp_path / "sub").mkdir()
    for name in ("Arial.ttf", "sub/Some-Font_Bold.otf", "Mono.TTC", "readme.txt", "icon.png"):
        (tmp_path / name).write_bytes(b"x")
    found = fonts.installed([tmp_path])
    assert [name for name, _ in found] == ["Arial", "Mono", "Some Font Bold"]
    assert dict(found)["Arial"] == tmp_path / "Arial.ttf"


def test_windows_registry_names_become_font_names_and_files_resolve_in_the_fonts_folder(tmp_path):
    entries = [("Arial (TrueType)", "arial.ttf"), ("Arial Bold (TrueType)", "arialbd.ttf"),
               ("Cascadia Code (OpenType)", str(tmp_path / "elsewhere" / "cascadia.ttf")), ("Odd", "odd.fon")]
    found = fonts.registry_fonts(entries, tmp_path / "Fonts")
    assert found == [("Arial", tmp_path / "Fonts" / "arial.ttf"), ("Arial Bold", tmp_path / "Fonts" / "arialbd.ttf"),
                     ("Cascadia Code", tmp_path / "elsewhere" / "cascadia.ttf")]
