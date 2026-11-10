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
    project.add_shape("sphere")
    win = MainWindow(project)
    yield win
    win.close()


def test_clicking_a_model_name_selects_only_that_model(window):
    first, second = window.project.models
    window.project.select([first, second])
    window.refresh()

    window._rows[window.model_rows().index(second.name)].label.clicked.emit()

    assert window.project.selection == [second]
    assert window.model_rows()  # the list is still there
