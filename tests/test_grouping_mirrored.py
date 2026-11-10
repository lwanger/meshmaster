import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


@pytest.fixture
def mirrored():
    """Group G1 holds a box and a sphere; the box's mirrored copy joins G1 too."""
    QApplication.instance() or QApplication([])
    project = Project.new()
    box = project.add_shape("box")
    sphere = project.add_shape("sphere")
    project.group([box, sphere], name="G1")
    project.select([box])
    copy = project.mirror(axis="x")[0]
    win = MainWindow(project)
    win.refresh()
    yield win, box, sphere, copy
    win.close()


def test_ungroup_takes_selected_mirrored_copies_out_of_their_group(mirrored):
    window, box, sphere, copy = mirrored
    window.project.select([copy])

    window.ungroup_action.trigger()

    assert window.project.group_of(copy) is None
    assert window.project.group_of(box).name == "G1"
    assert [m.name for m in window.project.groups[0].members] == [box.name, sphere.name]


def test_group_moves_selected_copies_to_a_new_group_and_leaves_the_others(mirrored):
    window, box, sphere, copy = mirrored
    window.project.select([copy])

    window.group_action.trigger()

    assert window.project.group_of(copy).name == "Group 1"
    assert [m.name for m in window.project.group_of(box).members] == [box.name, sphere.name]
