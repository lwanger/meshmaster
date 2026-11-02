import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp):
    project = Project.new()
    project.add_shape("box")
    project.add_shape("sphere")
    project.add_shape("teapot")
    project.select([])
    win = MainWindow(project)
    yield win
    win.close()


def test_the_model_list_shows_every_model_by_name(window):
    assert window.model_rows() == ["Box 1", "Sphere 1", "Teapot 1"]


def test_checking_a_row_adds_that_model_to_the_selection(window):
    window.set_row_checked(1, True)

    assert [m.name for m in window.project.selection] == ["Sphere 1"]


def test_unchecking_a_row_removes_that_model_from_the_selection(window):
    window.set_row_checked(0, True)
    window.set_row_checked(1, True)

    window.set_row_checked(0, False)

    assert [m.name for m in window.project.selection] == ["Sphere 1"]


def test_select_all_checks_every_row_and_clicking_again_clears_them(window):
    window.select_all_box.click()

    assert window.project.selection == window.project.models
    assert window.row_checked_states() == [True, True, True]

    window.select_all_box.click()

    assert window.project.selection == []
    assert window.row_checked_states() == [False, False, False]


def test_the_list_follows_the_project_when_a_shape_is_added(window):
    window.project.add_shape("cone")
    window.refresh()

    assert window.model_rows() == ["Box 1", "Sphere 1", "Teapot 1", "Cone 1"]


def test_undo_from_the_edit_menu_reverts_the_last_change(window):
    window.project.add_shape("cone")
    window.refresh()

    window.undo_action.trigger()

    assert window.model_rows() == ["Box 1", "Sphere 1", "Teapot 1"]
