"""Ticket 60: Decrease fills the creases where shapes meet: the script call, the tool and its preview."""
import time

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from smlibpy import Mesh

from meshmaster import background, sandbox
from meshmaster.project import Project


def two_balls():
    """Balls of radius 10 and 7 whose middles are 13 apart, so they overlap with a crease between them."""
    project = Project.new()
    big = project.add_shape("sphere", diameter=20, segments=48, name="Big")
    small = project.add_shape("sphere", diameter=14, segments=48, name="Small")
    project.move_to(x=13, y=0, z=10)
    return project, big, small


def volume(project, model):
    return next(m["volume"] for m in project.describe()["models"] if m["name"] == model.name)


def test_several_models_become_one_closed_model_and_undo_brings_them_back():
    project, big, small = two_balls()
    project.set_appearance(big, color="#8e1b3a")
    made = project.decrease(blend=1, on=[big, small], detail=.5)
    assert [m.name for m in project.models] == ["Big"] and project.selection == [made]
    assert made.color == (0x8e, 0x1b, 0x3a) and project.is_watertight(made)
    project.undo()
    assert [m.name for m in project.models] == ["Big", "Small"]
    assert len(project.models[0].mesh.triangles) == len(project.models[1].mesh.triangles)


def test_the_crease_is_filled_and_the_rest_stays_in_place():
    project, big, small = two_balls()
    made = project.decrease(blend=1.5, on=[big, small], detail=.4)
    v = np.asarray(made.mesh.vertices)
    from_big = np.linalg.norm(v - [0, 0, 10], axis=1) - 10
    from_small = np.linalg.norm(v - [13, 0, 10], axis=1) - 7
    outside = np.minimum(from_big, from_small)
    crease = (100 - 49 + 169) / 26      # x where the balls meet
    near = abs(v[:, 0] - crease) < .3
    assert outside[near].min() > .15 and outside[near].mean() > .3      # a ball of 1.5 leaves .26 to .4 here
    away = abs(v[:, 0] - crease) > 4
    assert abs(outside[away]).max() < .15


def test_a_larger_blend_fills_more():
    volumes = []
    for blend in (.5, 1.5, 3):
        project, big, small = two_balls()
        volumes.append(volume(project, project.decrease(blend=blend, on=[big, small], detail=.5)))
    assert volumes == sorted(volumes) and volumes[2] > volumes[0] * 1.005


def test_one_model_gets_its_own_creases_filled():
    project, big, small = two_balls()
    joined = project.boolean("union", on=[big, small])
    before = volume(project, joined)
    assert volume(project, project.decrease(blend=2, on=joined, detail=.5)) > before * 1.002


def test_buried_shapes_leave_nothing_behind():
    project = Project.new()
    project.add_shape("sphere", diameter=20, segments=48, name="Outer")
    project.add_shape("sphere", diameter=8, name="Hidden")
    project.move_to(x=0, y=0, z=10)
    made = project.decrease(blend=1, on=["Outer", "Hidden"], detail=.5)
    assert np.linalg.norm(np.asarray(made.mesh.vertices) - [0, 0, 10], axis=1).min() > 9.7


@pytest.mark.parametrize("blend, detail", [(1, .5), (3, .5), (1, .25)])
def test_a_ball_comes_back_round_with_no_dents(blend, detail):
    """The grid is searched from coarse to fine; a point near the surface that the search passed over is a dent."""
    project = Project.new()
    project.add_shape("sphere", diameter=20, segments=48)
    made = project.decrease(blend=blend, detail=detail)
    out = np.linalg.norm(np.asarray(made.mesh.vertices) - [0, 0, 10], axis=1)
    assert out.min() > 9.9 and out.max() < 10.05


@pytest.mark.parametrize("values, message", [
    ({"blend": 0}, "blend must be more than 0"), ({"blend": -1}, "blend must be more than 0"),
    ({"blend": 1, "detail": 0}, "detail must be more than 0"), ({"blend": 1, "detail": .001}, "too fine")])
def test_values_that_cannot_work_are_refused_and_change_nothing(values, message):
    project, big, small = two_balls()
    with pytest.raises(ValueError, match=message):
        project.decrease(on=[big, small], **values)
    assert project.models == [big, small]


def test_an_open_model_and_no_selection_are_refused():
    project, big, small = two_balls()
    big.mesh = Mesh(np.asarray(big.mesh.vertices), np.asarray(big.mesh.triangles)[:-9])
    with pytest.raises(ValueError, match="not closed"):
        project.decrease(blend=1, on=big)
    project.select([])
    with pytest.raises(ValueError, match="nothing selected"):
        project.decrease(blend=1)


def test_stop_ends_the_work_and_changes_nothing():
    project, big, small = two_balls()
    with sandbox.stoppable():
        sandbox.stop.set()
        with pytest.raises(sandbox.ScriptCancelled):
            project.decrease(blend=1, on=[big, small])
    sandbox.stop.clear()
    assert project.models == [big, small] and not sandbox.running()


def test_enter_and_space_do_not_press_stop(qapp):
    box = background._Box(None, "Working")
    box.show()
    sandbox.stop.clear()
    for key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
        QTest.keyClick(box, key)
    assert not sandbox.stop.is_set()
    QTest.mouseClick(box.stop_button, Qt.LeftButton)
    assert sandbox.stop.is_set()
    sandbox.stop.clear()
    box.hide()
    box.deleteLater()


# ---- the tool ----------------------------------------------------------

def wait(until, seconds=30):
    end = time.monotonic() + seconds
    while not until() and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(.01)
    assert until()


@pytest.fixture
def decrease_window(make_window):
    project, big, small = two_balls()
    project.select([big, small])
    window = make_window(project)
    window.decrease_panel.PREVIEW_STEPS = 25
    window.choose_tool("decrease")
    yield window, project
    window.decrease_panel.stop_preview()
    wait(lambda: window.decrease_panel._work is None)


def test_the_preview_shows_when_it_is_ready_and_goes_when_the_tool_does(decrease_window):
    window, project = decrease_window
    assert "Working out" in window.decrease_panel.info.text()
    wait(lambda: window.viewport.array_preview_count() > 0)
    assert window.decrease_panel.info.text() == ""
    window.choose_tool("select")
    assert window.viewport.array_preview_count() == 0
    assert len(project.models) == 2


def test_the_slider_sets_the_blend_and_a_typed_blend_stays(decrease_window):
    window, project = decrease_window
    panel = window.decrease_panel
    panel.slider.setValue(0)
    least = float(panel.blend.text())
    panel.slider.setValue(100)
    assert float(panel.blend.text()) > 10 * least
    panel.blend.setText("1.25")
    panel.blend.textEdited.emit("1.25")
    window.refresh()
    assert panel.blend.text() == "1.25"


def test_a_preview_no_longer_wanted_gives_way_to_the_next(decrease_window):
    window, project = decrease_window
    panel = window.decrease_panel
    for place in (10, 50, 90):
        panel.slider.setValue(place)
        panel._changed()
    wait(lambda: panel._work is None)
    assert panel._ready[0][1] == float(panel.blend.text())


def test_apply_makes_one_model_and_clears_the_preview(decrease_window):
    window, project = decrease_window
    panel = window.decrease_panel
    panel.detail.setText("0.8")
    panel.apply_button.click()
    assert len(project.models) == 1 and panel.status.text() == ""
    assert window.viewport.array_preview_count() == 0


def test_a_problem_is_shown_in_the_panel(decrease_window):
    window, project = decrease_window
    panel = window.decrease_panel
    panel.blend.setText("0")
    panel.apply()
    assert "more than 0" in panel.status.text() and len(project.models) == 2
