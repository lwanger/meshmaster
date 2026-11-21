"""Ticket 39: text as a stand-alone shape (flat), made from bundled fonts or a font file."""
import numpy as np
import pytest

from meshmaster import faces, fonts
from meshmaster.project import Project


def extent(model):
    points = np.asarray(model.mesh.vertices, dtype=float)
    return points.min(axis=0), points.max(axis=0)


def test_text_is_a_closed_model_selected_and_named():
    project = Project.new()
    model = project.add_text("Hello", size=10, thickness=2)
    assert faces.is_closed(model.mesh)
    assert project.selection == [model]
    assert model.name == "Text 1"
    assert project.add_text("Again", name="Label").name == "Label"


def test_capital_letters_are_size_tall_and_thickness_thick_on_the_ground():
    project = Project.new()
    low, high = extent(project.add_text("H", size=10, thickness=3))
    assert high[1] - low[1] == pytest.approx(10, abs=0.01)
    assert low[2] == pytest.approx(0)
    assert high[2] == pytest.approx(3)


def test_text_is_centered_on_x_and_y():
    project = Project.new()
    low, high = extent(project.add_text("HEH", size=10, thickness=1))
    assert (low[0] + high[0]) / 2 == pytest.approx(0, abs=0.01)
    assert (low[1] + high[1]) / 2 == pytest.approx(0, abs=0.01)


def test_longer_text_is_wider_and_a_bigger_size_scales_it():
    project = Project.new()
    one = extent(project.add_text("H", size=10, thickness=1))
    two = extent(project.add_text("HH", size=10, thickness=1))
    big = extent(project.add_text("H", size=20, thickness=1))
    assert (two[1][0] - two[0][0]) > 1.8 * (one[1][0] - one[0][0])
    assert (big[1][1] - big[0][1]) == pytest.approx(2 * (one[1][1] - one[0][1]), rel=0.01)


def test_letters_with_holes_and_separate_pieces_stay_closed():
    project = Project.new()
    model = project.add_text("Oi ab:", size=10, thickness=2)
    assert faces.is_closed(model.mesh)
    solid_o = project.add_text("O", size=10, thickness=2)
    solid_i = project.add_text("I", size=10, thickness=2)
    assert solid_o.volume > 0 and solid_i.volume > 0


def test_every_bundled_font_makes_text():
    project = Project.new()
    assert len(fonts.names()) >= 6
    for name in fonts.names():
        # every letter, digit and mark: some fonts have outlines the geometry kernel cannot mesh (not bundled)
        every = "ABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijklmnopqrstuvwxyz 0123456789 !?&@#$%()+-=.,:;/"
        if name == "Nothing You Could Do":
            every = every.replace("%", "")  # its percent sign has overlapping strokes (see the next test)
        assert faces.is_closed(project.add_text(every, font=name, size=8, thickness=1).mesh), name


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
    with pytest.raises(ValueError, match="thickness"):
        project.add_text("A", thickness=-1)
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
    with pytest.raises(ValueError):
        project.add_text("A\U0001F600", font="Lora Regular")


def test_a_glyph_the_kernel_cannot_build_is_a_clear_error_and_changes_nothing():
    project = Project.new()
    with pytest.raises(ValueError, match="could not be made"):
        project.add_text("50%", font="Nothing You Could Do")
    assert project.models == []
