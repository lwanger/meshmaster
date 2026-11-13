import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest

from meshmaster.project import Project


def test_a_click_replaces_the_selection_and_ctrl_click_adds_to_it():
    project = Project.new()
    box = project.add_shape("box")
    sphere = project.add_shape("sphere")
    plane = project.add_plane("z", 2.0)

    project.pick(box)
    project.pick(plane, add=True)
    assert project.selection == [box]
    assert project.plane_selection == [plane]

    project.pick(sphere, add=True)
    assert project.selection == [box, sphere]

    project.pick(sphere, add=True)  # ctrl-click on a selected item removes it
    assert project.selection == [box]

    project.pick(plane)  # a plain click replaces everything
    assert project.selection == []
    assert project.plane_selection == [plane]


def test_rotating_a_selection_of_models_and_a_plane_turns_both():
    project = Project.new()
    box = project.add_shape("box")
    plane = project.add_plane("y", 0.0)  # XZ plane through the origin
    project.select_items(models=[box], planes=[plane])
    before = np.asarray(box.mesh.vertices).copy()

    project.rotate("z", 90.0)

    assert not np.allclose(box.mesh.vertices, before)
    assert plane.axis == "x"  # the XZ plane turned to face along x, so it is a YZ plane now
    assert np.allclose(plane.normal, [-1.0, 0.0, 0.0], atol=1e-9)
