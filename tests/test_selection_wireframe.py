import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


@pytest.fixture
def window():
    QApplication.instance() or QApplication([])
    project = Project.new()
    first = project.add_shape("box")
    second = project.add_shape("sphere")
    project.select([])
    win = MainWindow(project)
    yield win
    win.close()


def test_the_selection_toggle_changes_only_the_selected_models(window):
    first, second = window.project.models
    window.project.select([first])

    window.wire_selection_action.trigger()

    assert first.wireframe is True
    assert second.wireframe is False


def test_the_selection_toggle_turns_wireframe_back_off_when_all_are_wireframe(window):
    first, second = window.project.models
    window.project.select([first, second])
    window.wire_selection_action.trigger()

    window.wire_selection_action.trigger()

    assert first.wireframe is False
    assert second.wireframe is False


def test_the_selection_toggle_does_nothing_with_nothing_selected(window):
    first, second = window.project.models

    window.wire_selection_action.trigger()

    assert first.wireframe is False
    assert second.wireframe is False
