import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest

from meshmaster.project import Project


def centre_of(model):
    v = model.mesh.vertices
    return (v.max(axis=0) + v.min(axis=0)) / 2


def moved_box(project, x):
    box = project.add_shape("box")
    box.mesh = type(box.mesh)(box.mesh.vertices + [x, 0.0, 0.0], box.mesh.triangles)
    return box


def test_mirror_across_an_axis_through_the_selection_centre_puts_a_symmetric_copy_on_top():
    project = Project.new()
    box = moved_box(project, 5.0)
    project.select([box])

    project.mirror(axis="x")

    assert len(project.models) == 2
    assert centre_of(box)[0] == pytest.approx(5.0)  # the original stays put
    copy = project.selection[0]
    assert copy is not box
    assert centre_of(copy)[0] == pytest.approx(5.0)  # the box is symmetric about its own centre


def test_the_mirrored_copy_has_its_surface_pointing_outward():
    project = Project.new()
    box = moved_box(project, 5.0)
    project.select([box])

    project.mirror(axis="x")

    assert project.selection[0].mesh.volume > 0


def test_mirror_across_a_plane_in_the_project():
    project = Project.new()
    box = moved_box(project, 5.0)
    plane = project.add_plane("x", 1.0)
    project.select([box])

    project.mirror(plane=plane)

    copy = project.selection[0]
    assert centre_of(copy)[0] == pytest.approx(-3.0)  # reflected across x = 1


def test_undoing_a_mirror_removes_the_copies():
    project = Project.new()
    box = moved_box(project, 5.0)
    project.select([box])
    project.mirror(axis="x")

    project.undo()

    assert project.models == [box]
    assert project.selection == [box]


def test_mirror_needs_a_selection():
    project = Project.new()
    project.add_shape("box")
    project.select([])

    with pytest.raises(ValueError, match="nothing selected"):
        project.mirror(axis="y")


def test_the_mirror_panel_mirrors_the_selected_models_across_the_selected_plane():
    from PySide6.QtWidgets import QApplication
    from meshmaster.app import MainWindow
    QApplication.instance() or QApplication([])
    project = Project.new()
    box = moved_box(project, 5.0)
    plane = project.add_plane("x", 1.0)
    project.select_items(models=[box], planes=[plane])
    window = MainWindow(project)
    try:
        window.refresh()
        panel = window.mirror_panel
        assert panel.button.isEnabled()

        panel.apply()

        assert len(project.models) == 2
        assert centre_of(project.selection[0])[0] == pytest.approx(-3.0)  # reflected across x = 1
    finally:
        window.close()


def test_the_mirror_panel_needs_one_plane_and_a_model():
    from PySide6.QtWidgets import QApplication
    from meshmaster.app import MainWindow
    QApplication.instance() or QApplication([])
    project = Project.new()
    box = moved_box(project, 5.0)
    project.add_plane("x", 1.0)
    project.select_items(models=[box], planes=[])
    window = MainWindow(project)
    try:
        window.refresh()
        assert not window.mirror_panel.button.isEnabled()
    finally:
        window.close()
