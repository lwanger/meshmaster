import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest

from meshmaster.project import Project


def test_moving_a_selected_plane_moves_its_offset():
    project = Project.new()
    plane = project.add_plane("z", 0.0)
    project.select_planes([plane])

    project.translate(z=2.0)

    assert plane.axis == "z"
    assert plane.offset == pytest.approx(2.0)
    assert plane.name == "Plane 1 (XY at z = 2.00)"


def test_rotating_a_plane_tilts_it_and_it_is_named_transformed():
    project = Project.new()
    plane = project.add_plane("y", 10.0)  # XZ plane
    project.select_planes([plane])

    project.rotate("z", 45.0)

    assert plane.axis is None
    assert np.allclose(plane.normal, [-np.sqrt(0.5), np.sqrt(0.5), 0.0])
    assert plane.name == "Plane 1 (transformed)"


def test_rotating_two_planes_turns_them_about_their_common_center():
    project = Project.new()
    first = project.add_plane("x", 2.0)   # origin (2, 0, 0)
    second = project.add_plane("x", -2.0)  # origin (-2, 0, 0)
    project.select_planes([first, second])

    project.rotate("z", 90.0)

    assert np.allclose(first.origin, [0.0, 2.0, 0.0], atol=1e-9)
    assert np.allclose(second.origin, [0.0, -2.0, 0.0], atol=1e-9)
    assert np.allclose(first.normal, [0.0, 1.0, 0.0], atol=1e-9)


def test_scaling_is_refused_when_only_planes_are_selected():
    project = Project.new()
    plane = project.add_plane("z", 1.0)
    project.select_planes([plane])

    with pytest.raises(ValueError, match="moved or rotated"):
        project.scale(factor=2.0)
    assert plane.offset == pytest.approx(1.0)


def test_undoing_a_plane_transform_restores_its_position_and_name():
    project = Project.new()
    plane = project.add_plane("z", 0.0)
    project.select_planes([plane])
    project.rotate("x", 30.0)

    project.undo()

    assert plane.axis == "z"
    assert plane.name == "Plane 1 (XY at z = 0.00)"


def test_the_transform_panel_moves_selected_planes_and_offers_no_scale():
    from PySide6.QtWidgets import QApplication
    from meshmaster.app import MainWindow
    QApplication.instance() or QApplication([])
    project = Project.new()
    plane = project.add_plane("z", 0.0)
    window = MainWindow(project)
    try:
        project.select_planes([plane])
        window.refresh()
        panel = window.transform_panel

        assert panel.apply_button.isEnabled()
        assert not panel._radios["scale"].isEnabled()

        panel.set_mode("move")
        panel.move_fields[2].setText("3")
        panel.apply()

        assert plane.offset == pytest.approx(3.0)
    finally:
        window.close()


def test_the_split_panel_cuts_the_selected_model_with_the_chosen_plane():
    from PySide6.QtWidgets import QApplication
    from meshmaster.app import MainWindow
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box", size=(2.0, 2.0, 2.0))
    box = project.models[0]
    plane = project.add_plane("x", 0.0)
    project.select_items(models=[box], planes=[plane])
    window = MainWindow(project)
    try:
        window.refresh()
        panel = window.split_panel
        assert panel.button.isEnabled()

        panel.apply()

        assert len(project.models) == 2
        assert [m.name for m in project.selection] == [f"{box.name} low", f"{box.name} high"]
    finally:
        window.close()


def test_undoing_a_delete_of_a_model_and_a_plane_restores_both_in_one_step():
    project = Project.new()
    box = project.add_shape("box")
    plane = project.add_plane("z", 1.0)
    project.select_items(models=[box], planes=[plane])

    project.delete_selection()
    assert project.models == [] and project.planes == []

    project.undo()

    assert project.models == [box]
    assert project.planes == [plane]
