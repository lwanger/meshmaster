import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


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


def test_duplicating_a_plane_copies_its_axis_and_offset_under_a_new_name(window):
    original = window.project.planes[1]
    window.project.select([original])

    window.project.duplicate()

    copy = window.project.planes[-1]
    assert (copy.axis, copy.offset, copy.name) == ("x", 2.0, "Plane 3 (YZ at x = 2.00)")
    assert copy is not original


def test_undoing_a_plane_duplicate_removes_the_copy(window):
    window.project.select([window.project.planes[0]])
    window.project.duplicate()

    window.project.undo()

    assert [p.name for p in window.project.planes] == ["Plane 1 (XY at z = 0.00)", "Plane 2 (YZ at x = 2.00)"]


def test_deleting_selected_planes_removes_them_and_undo_brings_them_back(window):
    doomed = window.project.planes[0]
    window.project.select([doomed])

    window.project.delete()

    assert [p.name for p in window.project.planes] == ["Plane 2 (YZ at x = 2.00)"]
    assert window.project.plane_selection == []
    window.project.undo()
    assert window.project.planes[0] is doomed


def test_hiding_a_plane_is_not_an_undo_step(window):
    plane = window.project.planes[0]
    steps = len(window.project._undo)

    window.project.set_appearance(plane, visible=False)

    assert plane.hidden is True
    assert len(window.project._undo) == steps  # display changes are never undo steps


def test_the_edit_menu_delete_removes_selected_planes_and_leaves_models(window):
    window.project.select([window.project.planes[1]])

    window.delete_action.trigger()

    assert [p.name for p in window.project.planes] == ["Plane 1 (XY at z = 0.00)"]
    assert len(window.project.models) == 1


def test_the_edit_menu_duplicate_copies_selected_planes(window):
    window.project.select([window.project.planes[0]])

    window.duplicate_action.trigger()

    assert [p.name for p in window.project.planes] == ["Plane 1 (XY at z = 0.00)", "Plane 2 (YZ at x = 2.00)", "Plane 3 (XY at z = 0.00)"]
