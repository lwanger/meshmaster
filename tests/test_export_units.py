import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog
from smlibpy import import_stl

from meshmaster.app import MainWindow
from meshmaster.project import Project


def extent_of_file(path):
    v = import_stl(str(path)).vertices
    return float((v.max(axis=0) - v.min(axis=0)).max())


@pytest.fixture
def project():
    project = Project.new()  # centimeters
    project.add_shape("box", size=(1.0, 1.0, 1.0))
    project.select(project.models)
    return project


def test_exporting_in_millimeters_writes_the_numbers_in_millimeters(project, tmp_path):
    path = tmp_path / "mm.stl"

    project.export_stl(path, unit="millimeter")

    assert extent_of_file(path) == pytest.approx(10.0, rel=1e-4)


def test_exporting_without_a_unit_keeps_the_project_unit(project, tmp_path):
    path = tmp_path / "cm.stl"

    project.export_stl(path)

    assert extent_of_file(path) == pytest.approx(1.0, rel=1e-4)


def test_exporting_each_model_in_millimeters(project, tmp_path):
    paths = project.export_selection_separately(tmp_path, unit="millimeter", keep_groups=False)

    assert extent_of_file(paths[0]) == pytest.approx(10.0, rel=1e-4)


def test_the_project_unit_can_be_changed_from_the_tools_menu_and_undone(monkeypatch):
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box", size=(1.0, 1.0, 1.0))
    window = MainWindow(project)
    try:
        monkeypatch.setattr(QInputDialog, "getItem", staticmethod(lambda *a, **k: ("millimeter", True)))

        window._project_unit_dialog()

        assert project.unit == "millimeter"
        assert np.allclose(np.ptp(project.models[0].mesh.vertices, axis=0), 10.0, atol=1e-6)
        project.undo()
        assert project.unit == "centimeter"
        assert np.allclose(np.ptp(project.models[0].mesh.vertices, axis=0), 1.0, atol=1e-6)
    finally:
        window.close()


def test_the_export_dialog_asks_for_the_unit_and_writes_in_it(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box", size=(1.0, 1.0, 1.0))
    project.select(project.models)
    window = MainWindow(project)
    try:
        monkeypatch.setattr(QInputDialog, "getItem", staticmethod(lambda *a, **k: ("millimeter", True)))
        monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(
            lambda *a, **k: (str(tmp_path / "slicer.stl"), window.BINARY_STL_FILTER)))

        window._export_selection_dialog()

        assert extent_of_file(tmp_path / "slicer.stl") == pytest.approx(10.0, rel=1e-4)
    finally:
        window.close()
