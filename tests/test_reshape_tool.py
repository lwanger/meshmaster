"""The Reshape tool in the window: its page, the handles on the ends of the box, and the preview."""
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.project import Project


class Straight:
    """Looks along +y (the front view): (x, z) shows at screen (100 + 10x, 300 - 10z)."""

    def to_display(self, point):
        return 100 + 10 * point[0], 300 - 10 * point[2]

    def ray(self, x, y):
        return np.array([(x - 100) / 10, -100.0, (300 - y) / 10]), np.array([0.0, 1.0, 0.0])

    def view_direction(self):
        return np.array([0.0, 1.0, 0.0])


@pytest.fixture
def window(make_window):
    project = Project.new()
    project.add_shape("box", size=(2, 2, 20))
    window = make_window(project)
    window.show()
    window.choose_tool("reshape")
    window.reshape_handles.view = Straight()
    QApplication.processEvents()
    return window


def handle(window, name):
    return next(h for h in window.reshape_handles.handles() if h.name == name)


def drag(window, name, dx, dz, at=0.8, release=True, snap=False):
    """Drag a handle by (dx, dz) in the project's unit, from a place along it."""
    handles, line = window.reshape_handles, handle(window, name).polyline
    x, y = Straight().to_display(line[0] + at * (line[-1] - line[0]) if len(line) == 2 else line[0])
    assert handles.begin(x, y) and handles._grip.name == name
    for part in (0.5, 1.0):
        handles.move(x + 10 * dx * part, y - 10 * dz * part, snap=snap)
    if release:
        handles.end()


def kind(window, name):
    window.reshape_panel.kinds[name].click()


def height(window):
    return float(np.ptp(window.project.models[0].mesh.vertices[:, 2]))


def test_the_tool_shows_a_box_and_arrows_at_both_ends(window):
    names = [h.name for h in window.reshape_handles.handles()]
    assert {"low X", "low Y", "high X", "high Y", "box"} == set(names)
    assert window.viewport.gizmo is window.reshape_handles
    window.project.select([])
    window.refresh()
    assert window.reshape_handles.handles() == [] and not window.reshape_panel.button.isEnabled()
    window.choose_tool("move")
    assert window.viewport.gizmo is window.gizmo and window.gizmo.available() is False


def test_dragging_the_top_bends_it_that_way_and_the_bottom_stays(window):
    project = window.project
    drag(window, "high X", 20, -20 + 1e-6)  # the top goes out to the side, level with the bottom: half a circle
    v = project.models[0].mesh.vertices
    assert v[:, 0].max() > 10 and np.abs(v[np.isclose(v[:, 2], 0)][:, 0]).min() <= 1.01
    project.undo()
    assert len(project.models[0].mesh.triangles) == 12  # one step


def test_the_end_follows_the_pointer(window):
    drag(window, "high X", 20, -20, release=False)
    now = window.reshape_settings
    assert now.toward == "right" and now.hold == "start" and now.amount == pytest.approx(180, abs=2)
    window.reshape_handles.cancel()
    assert now.is_neutral() and height(window) == pytest.approx(20)
    drag(window, "low X", -8, 0, release=False)
    assert now.toward == "left" and now.hold == "end"
    window.reshape_handles.cancel()


def test_nothing_changes_until_the_drag_is_let_go_but_the_preview_shows(window):
    drag(window, "high X", 5, 0, release=False)
    assert len(window.project.models[0].mesh.triangles) == 12
    (model, mesh), = window.reshape_handles.preview()
    assert model is window.project.models[0] and len(mesh.triangles) > 12
    window.viewport._show_drag()
    assert window.viewport.array_preview_count() > 0
    text, _ = window.reshape_handles.readout()
    assert text.startswith("Bend") and text.endswith("right")
    assert float(window.reshape_panel.amount.text()) > 0
    window.reshape_handles.end()
    window.viewport._end_drag()
    assert window.viewport.array_preview_count() == 0
    assert np.allclose(window.project.models[0].mesh.vertices, mesh.vertices)


def test_a_bend_by_dragging_stops_where_it_would_fold(window):
    window.project.scale(x=8)
    window.refresh()
    drag(window, "high X", 40, -39, release=False)
    assert 0 < window.reshape_settings.amount < 180
    assert window.reshape_handles.preview() is not None
    window.reshape_handles.cancel()


def test_dragging_a_side_of_an_end_tapers_it(window):
    kind(window, "taper")
    drag(window, "high X", -0.5, 0, at=0.9)
    v = window.project.models[0].mesh.vertices
    assert np.abs(v[np.isclose(v[:, 2], 20)][:, 0]).max() == pytest.approx(0.5)
    assert np.abs(v[np.isclose(v[:, 2], 0)][:, 0]).max() == pytest.approx(1)


def test_the_ring_twists_and_follows_more_than_one_turn(window):
    kind(window, "twist")
    handles = window.reshape_handles

    class FromAbove(Straight):
        def to_display(self, point):
            return 100 + 10 * point[0], 100 - 10 * point[1]

        def ray(self, x, y):
            return np.array([(x - 100) / 10, (100 - y) / 10, 100.0]), np.array([0.0, 0.0, -1.0])

    handles.view = FromAbove()
    radius = np.linalg.norm(handle(window, "high").polyline[0][:2])
    handles.begin(100 + 10 * radius, 100)
    end = handles._grip.constraint[1]
    for degrees in range(0, 451, 15):
        a = np.radians(degrees)
        handles.move(100 + 10 * radius * np.cos(a), 100 - 10 * radius * np.sin(a))
    assert window.reshape_settings.amount == pytest.approx(450)
    assert window.reshape_settings.hold == ("start" if end == "high" else "end")
    handles.end()
    assert len(window.project.models[0].mesh.triangles) > 500


def test_typing_an_angle_previews_it_and_apply_does_it_once(window):
    panel, project = window.reshape_panel, window.project
    panel.amount.setText("90")
    panel.amount.textEdited.emit("90")
    assert window.viewport.array_preview_count() > 0 and len(project.models[0].mesh.triangles) == 12
    assert "after" in panel.count.text()
    panel.button.click()
    assert height(window) < 16 and window.reshape_settings.is_neutral()
    assert window.viewport.array_preview_count() == 0
    assert not panel.button.isEnabled()


def test_triangles_can_be_left_out_and_the_count_shows_both(window):
    panel = window.reshape_panel
    panel.amount.setText("90")
    panel.amount.textEdited.emit("90")
    more = panel.count.text()
    panel.add_triangles.click()
    assert panel.count.text() == "Triangles: 12 now, 12 after" != more
    panel.button.click()
    assert len(window.project.models[0].mesh.triangles) == 12


def test_a_value_that_cannot_be_done_says_why(window):
    panel = window.reshape_panel
    panel.amount.setText("500")
    panel.amount.textEdited.emit("500")
    assert "360" in panel.status.text() and not panel.button.isEnabled()


def test_just_part_of_it_shows_two_markers_that_slide(window):
    panel = window.reshape_panel
    assert not panel.part_box.isVisible()
    panel.only_part.click()
    assert panel.part_box.isVisible()
    steps = len(window.project._undo)
    drag(window, "from", 0, 5)
    assert window.reshape_settings.part == pytest.approx([0.5, 0.75])
    drag(window, "to", 0, -20)
    assert window.reshape_settings.part[1] > window.reshape_settings.part[0]
    assert len(window.project._undo) == steps
    assert panel.part_fields[0].text() == "50"


def test_the_middle_can_be_held(window):
    panel = window.reshape_panel
    panel.hold.setCurrentIndex(panel.hold.findData("middle"))
    panel.hold.activated.emit(panel.hold.currentIndex())
    drag(window, "high X", 5, 0)
    assert window.reshape_settings.hold == "middle"
    v = window.project.models[0].mesh.vertices
    ends = v[(v[:, 2] < 3)][:, 0].max(), v[(v[:, 2] > 17)][:, 0].max()
    assert ends[0] == pytest.approx(ends[1], abs=0.2) and ends[0] > 1.5


def test_the_ends_are_named_for_the_way_the_selection_is_long(window):
    assert window.reshape_panel.hold.itemText(0) == "Bottom end"
    window.project.rotate("y", 90)
    window.refresh()
    assert window.reshape_panel.hold.itemText(0) == "Left end"


def test_ctrl_gives_steps(window):
    drag(window, "high X", 5.3, 0, release=False, snap=True)
    from meshmaster import settings
    assert window.reshape_settings.amount % settings.get().snap_degrees == pytest.approx(0)
    window.reshape_handles.cancel()


def test_a_bend_names_the_axis_it_goes_around_and_shows_it(window):
    panel = window.reshape_panel
    assert panel.axis.itemText(0) == "Longest way: Z"
    assert "Right, around Y" in [panel.toward.itemText(i) for i in range(panel.toward.count())]

    def hinge():
        return next(h.polyline for h in window.reshape_handles.handles() if h.name == "box" and len(h.polyline) == 2)

    for side, across in (("right", 1), ("back", 0)):
        panel._set(toward=side)
        ends = hinge()
        assert np.flatnonzero(np.abs(ends[1] - ends[0]) > 1e-9).tolist() == [across] and ends[0][2] == pytest.approx(0)


def test_a_taper_with_the_middle_still_says_both_ends(window):
    kind(window, "taper")
    panel = window.reshape_panel
    panel._set(hold="middle")
    assert panel.amount_label.text() == "Both ends" and "middle stays still" in panel.hint.text()
    drag(window, "high X", -0.5, 0, at=0.9)
    v = window.project.models[0].mesh.vertices
    for z in (0, 20):
        assert np.abs(v[np.isclose(v[:, 2], z)][:, 0]).max() == pytest.approx(0.5)


def test_the_sides_can_be_chosen_and_a_part_is_smooth_unless_told_otherwise(window):
    panel = window.reshape_panel
    assert not panel.curve.isVisible()
    kind(window, "taper")
    assert panel.curve.isVisible() and panel.curve.currentData() == "straight" and panel.curve.count() == 4
    panel._set(only_part=True)
    assert panel.curve.currentData() == "smooth" and window.reshape_settings.plan().curve == "smooth"
    panel._set(only_part=False, curve="bulge")
    assert window.reshape_settings.plan().curve == "bulge"
    kind(window, "twist")
    assert panel.curve.count() == 2 and window.reshape_settings.plan().curve == "straight"
    kind(window, "bend")
    assert window.reshape_settings.plan().curve == "straight"


def test_the_preview_of_several_models_has_one_color(window):
    """All but the first were once drawn in the dark color of the edge lines."""
    other = window.project.add_shape("box", size=(2, 2, 20))
    window.project.select([window.project.models[0], other])
    window.refresh()
    window.reshape_panel._set(kind="bend", amount=30.0)
    surfaces = [a.GetProperty() for a in window.viewport._array_actors if a.GetProperty().GetRepresentation() == 2]
    assert len(surfaces) == 2
    assert len({p.GetColor() for p in surfaces}) == 1
