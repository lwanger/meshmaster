import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMessageBox

from meshmaster.app import MainWindow
from meshmaster.project import Project


@pytest.fixture
def window():
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box")
    win = MainWindow(project)
    project.select(project.models)
    yield win
    win.close()


def is_text_stl(path):
    return b"facet normal" in path.read_bytes()


def test_export_defaults_to_binary(window, tmp_path):
    path = tmp_path / "default.stl"

    window.export_selection_to(str(path))

    assert not is_text_stl(path)


def test_export_can_write_text(window, tmp_path):
    path = tmp_path / "text.stl"

    window.export_selection_to(str(path), binary=False)

    assert is_text_stl(path)





