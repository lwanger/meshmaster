import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project
from meshmaster.viewport import PLANE_COLOR, PLANE_SELECTED_COLOR


@pytest.fixture
def window():
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box")
    project.add_plane("z", 0.0)
    project.add_plane("x", 2.0)
    win = MainWindow(project)
    yield win
    win.close()


def index_of(window, text):
    return window.model_rows().index(text)


def test_the_planes_are_listed_in_a_planes_group(window):
    assert window.model_rows()[-3:] == ["Planes", "Plane 1 (XY at z = 0.00)", "Plane 2 (YZ at x = 2.00)"]


def test_collapsing_the_planes_group_hides_its_planes_from_the_list(window):
    window.toggle_planes_collapsed()

    assert window.model_rows()[-1] == "Planes"


def test_ctrl_clicking_a_plane_row_adds_that_plane_and_keeps_the_models_selected(window):
    window.project.select_all()
    window.refresh()
    models_before = list(window.project.selection)
    window.click_row(index_of(window, "Plane 2 (YZ at x = 2.00)"), Qt.ControlModifier)

    assert [p.name for p in window.project.plane_selection] == ["Plane 2 (YZ at x = 2.00)"]
    assert window.project.selection == models_before


def test_clicking_the_planes_row_selects_every_plane(window):
    window.click_row(index_of(window, "Planes"))

    assert [p.name for p in window.project.plane_selection] == ["Plane 1 (XY at z = 0.00)", "Plane 2 (YZ at x = 2.00)"]


def test_the_eye_on_a_plane_row_hides_only_that_plane(window):
    window.row_eye(index_of(window, "Plane 1 (XY at z = 0.00)")).click()

    hidden = {p.name: p.hidden for p in window.project.planes}
    assert hidden == {"Plane 1 (XY at z = 0.00)": True, "Plane 2 (YZ at x = 2.00)": False}
    assert window.viewport.drawn_plane_count() == 1


def test_the_eye_on_the_planes_group_hides_every_plane(window):
    window.row_eye(index_of(window, "Planes")).click()

    assert all(p.hidden for p in window.project.planes)
    assert window.viewport.drawn_plane_count() == 0


def test_a_selected_plane_is_drawn_in_the_selection_color(window):
    plane = window.project.planes[0]
    window.project.select_planes([plane])
    window.refresh()

    assert window.viewport.plane_color_of(plane) == PLANE_SELECTED_COLOR
    assert window.viewport.plane_color_of(window.project.planes[1]) == PLANE_COLOR


def test_clicking_a_model_clears_the_plane_selection(window):
    window.project.select_planes(list(window.project.planes))

    window.project.select([window.project.models[0]])
    window._on_viewport_pick(window.project.models[0], False)

    assert window.project.plane_selection == []


def test_clicking_a_plane_in_the_viewport_selects_it_and_clears_the_models(window):
    plane = window.project.planes[1]
    window.project.select([window.project.models[0]])

    window._on_viewport_plane_pick(plane, False)

    assert window.project.plane_selection == [plane]
    assert window.project.selection == []


def test_a_hidden_plane_stays_hidden_after_saving_and_opening(window, tmp_path):
    window.project.planes[0].hidden = True
    path = tmp_path / "hidden.meshmaster"
    window.project.save(path)

    reopened = Project.open(path)

    assert [p.hidden for p in reopened.planes] == [True, False]
