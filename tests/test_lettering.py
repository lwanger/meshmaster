"""Ticket 39: lettering with line breaks, alignment, **bold** and *italic*, and where it stands."""
import numpy as np
import pytest

from meshmaster import faces, fonts, lettering


def box(mesh):
    v = np.asarray(mesh.vertices, dtype=float)
    return v.min(axis=0), v.max(axis=0)


def test_markup_splits_runs_by_style():
    assert lettering.parse("a **b** *c* ***d***") == [[("a ", False, False), ("b", True, False), (" ", False, False),
                                                       ("c", False, True), (" ", False, False), ("d", True, True)]]


def test_markup_lines_and_escapes_and_unclosed_marks():
    assert lettering.parse("one\ntwo") == [[("one", False, False)], [("two", False, False)]]
    assert lettering.parse(r"a \*b\*") == [[("a *b*", False, False)]]
    assert lettering.parse("a **b") == [[("a **b", False, False)]]
    assert lettering.parse("2 * 3 * 4") == [[("2 * 3 * 4", False, False)]]


def test_the_default_stands_facing_the_front_view():
    mesh = lettering.make("HEH", size=10, depth=3)
    low, high = box(mesh)
    assert faces.is_closed(mesh)
    assert (high[2] - low[2]) == pytest.approx(10, abs=0.01)      # capitals are size tall, up is +Z
    assert (high[1] - low[1]) == pytest.approx(3)                  # depth runs toward the viewer, -Y
    assert high[1] == pytest.approx(0) and low[1] == pytest.approx(-3)
    assert (low[0] + high[0]) / 2 == pytest.approx(0, abs=0.01)    # centered on x ...
    assert (low[2] + high[2]) / 2 == pytest.approx(0, abs=0.01)    # ... and on z


def test_other_facings_stand_the_right_way():
    top = box(lettering.make("HH", size=10, depth=2, facing="top"))
    assert (top[1][1] - top[0][1]) == pytest.approx(10, abs=0.01) and top[0][2] == pytest.approx(0)
    right = box(lettering.make("HH", size=10, depth=2, facing="right"))
    assert (right[1][0] - right[0][0]) == pytest.approx(2) and right[0][0] == pytest.approx(0)
    back = box(lettering.make("HH", size=10, depth=2, facing="back"))
    assert back[0][1] == pytest.approx(0) and back[1][1] == pytest.approx(2)
    with pytest.raises(ValueError, match="facing"):
        lettering.make("H", facing="sideways")


def test_lines_stack_downward_and_a_block_is_centered():
    one = box(lettering.make("HH", size=10, depth=1))
    two = box(lettering.make("HH\nHH", size=10, depth=1, line_spacing=1.5))
    assert (two[1][2] - two[0][2]) == pytest.approx(25, abs=0.05)  # 10 + one line step of 15
    assert (two[0][2] + two[1][2]) / 2 == pytest.approx(0, abs=0.01)
    assert (one[1][0] - one[0][0]) == pytest.approx(two[1][0] - two[0][0], abs=0.01)


def test_alignment_left_center_right_of_lines():
    def spans(align):
        low, high = box(lettering.make("HHHHHH\nH", size=10, depth=1, align=align))
        return low[0], high[0]
    left, center, right = spans("left"), spans("center"), spans("right")
    assert left[0] == pytest.approx(0, abs=2.0) and left[1] > 10     # the block starts at the origin
    assert (center[0] + center[1]) / 2 == pytest.approx(0, abs=0.5)
    assert right[1] == pytest.approx(0, abs=2.0) and right[0] < -10  # the block ends at the origin


def test_the_short_line_follows_the_alignment():
    def lower_line_x(align):
        mesh = lettering.make("HHHHHH\nH", size=10, depth=1, align=align)
        v = np.asarray(mesh.vertices)
        low_row = v[v[:, 2] < v[:, 2].min() + 10.5]  # the vertices of the lower line
        return low_row[:, 0].min(), low_row[:, 0].max()
    l, c, r = lower_line_x("left"), lower_line_x("center"), lower_line_x("right")
    assert l[0] > c[0] > r[0]  # left-aligned lines start at the origin and run right; right-aligned end there


def test_bold_is_heavier_and_italic_leans_even_in_the_middle_of_a_line():
    plain = lettering.make("Hello", size=10, depth=2)
    bold = lettering.make("**Hello**", size=10, depth=2)
    italic = lettering.make("*Hello*", size=10, depth=2)
    assert bold.volume > plain.volume * 1.1
    assert box(italic)[1][0] != pytest.approx(box(plain)[1][0], abs=0.01)
    mixed = lettering.make("Hel**lo** *w*", size=10, depth=2)
    assert faces.is_closed(mixed)


def test_a_family_without_bold_shows_the_nearest_style():
    mark = lettering.make("**Hi**", font="Erica One", size=10, depth=2)
    assert mark.volume == pytest.approx(lettering.make("Hi", font="Erica One", size=10, depth=2).volume)


def test_a_font_name_with_a_style_word_sets_the_base_style():
    base = lettering.make("Hi", font="Lora Bold", size=10, depth=2)
    assert base.volume == pytest.approx(lettering.make("**Hi**", font="Lora", size=10, depth=2).volume)


def test_position_and_spin():
    low, high = box(lettering.make("HH", size=10, depth=2, position=(5, 7, 9)))
    assert (low[0] + high[0]) / 2 == pytest.approx(5, abs=0.01) and high[1] == pytest.approx(7)
    assert (low[2] + high[2]) / 2 == pytest.approx(9, abs=0.01)
    flat = box(lettering.make("HHHH", size=10, depth=2))
    turned = box(lettering.make("HHHH", size=10, depth=2, spin=90))
    assert (turned[1][2] - turned[0][2]) == pytest.approx(flat[1][0] - flat[0][0], abs=0.05)


def test_bad_input():
    for kwargs, word in (({"text": ""}, "text"), ({"text": "  \n "}, "text"), ({"text": "A", "size": 0}, "size"),
                         ({"text": "A", "depth": 0}, "depth"), ({"text": "A", "align": "justify"}, "align"),
                         ({"text": "A", "line_spacing": 0}, "line_spacing"), ({"text": "A", "font": "Nope"}, "font")):
        with pytest.raises(ValueError, match=word):
            lettering.make(**kwargs)


def _distances_from_axis(mesh, axis_y):
    v = np.asarray(mesh.vertices, dtype=float)
    return np.hypot(v[:, 0], v[:, 1] - axis_y)


def test_outward_curved_text_wraps_the_outside_of_a_cylinder_behind_it():
    radius, depth = 40.0, 2.0
    mesh = lettering.make("HELLO", size=10, depth=depth, radius=radius)  # facing front: the axis is behind, at +Y
    assert faces.is_closed(mesh)
    d = _distances_from_axis(mesh, radius)
    assert d.min() == pytest.approx(radius, abs=0.2) and d.max() == pytest.approx(radius + depth, abs=0.2)
    low, high = box(mesh)
    assert high[1] > 1.0 and low[1] == pytest.approx(-depth, abs=0.1)  # the ends curve away, the middle stays at y 0


def test_inward_curved_text_wraps_the_inside_of_a_cylinder_in_front_of_it():
    radius, depth = 40.0, 2.0
    mesh = lettering.make("HELLO", size=10, depth=depth, radius=radius, curve="inward")
    assert faces.is_closed(mesh)
    d = _distances_from_axis(mesh, -radius)  # the axis is in front, at -Y; the letters stand toward it
    assert d.min() == pytest.approx(radius - depth, abs=0.2) and d.max() == pytest.approx(radius, abs=0.2)
    assert box(mesh)[0][1] < -depth - 1.0  # the ends come toward the viewer


def test_an_angle_gives_the_radius_that_makes_the_text_cover_it():
    flat = box(lettering.make("HELLO", size=10, depth=2))
    length = flat[1][0] - flat[0][0]
    by_radius = lettering.make("HELLO", size=10, depth=2, radius=30)
    by_angle = lettering.make("HELLO", size=10, depth=2, angle=np.degrees(length / 30))
    # the ink width differs a little from the layout width the angle is measured over, so allow a small gap
    assert by_angle.volume == pytest.approx(by_radius.volume, rel=0.03)


def test_curved_text_is_centered_on_the_position_whatever_the_alignment():
    for align in ("left", "right"):
        low, high = box(lettering.make("HELLO", size=10, depth=2, radius=40, align=align))
        assert (low[0] + high[0]) / 2 == pytest.approx(0, abs=0.5)


def test_curve_errors():
    for kwargs, word in (({"radius": 0}, "radius"), ({"radius": 30, "angle": 90}, "not both"),
                         ({"angle": 400}, "angle"), ({"angle": 0}, "angle"),
                         ({"radius": 30, "curve": "up"}, "curve"), ({"radius": 1.5, "curve": "inward", "depth": 2},
                                                                    "radius"),
                         ({"radius": 5}, "would wrap")):  # a text that would wrap past a full circle
        with pytest.raises(ValueError, match=word):
            lettering.make("HELLO WORLD LONG TEXT", size=10, **{"depth": 2, **kwargs})
