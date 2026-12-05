import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from meshmaster import solids
from meshmaster.operation_panels import SplitPanel
from meshmaster.project import Project


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def panel(qapp):
    project = Project.new()
    box = project.add_shape("box", size=(2.0, 1.5, 1.0))
    plane = project.add_plane("x", 0.0)
    project.select([*[box], *[plane]])
    changes = []
    panel = SplitPanel(project, on_change=lambda: changes.append(1))
    panel.update_enabled()
    panel.show()
    panel.changes = changes
    yield panel
    panel.close()


def test_joint_fields_show_only_for_the_choice_and_only_when_keeping_both(panel):
    assert not panel.diameter.isVisible() and not panel.clearance.isVisible()
    panel.joints.setCurrentIndex(1)
    assert panel.diameter.isVisible() and panel.count.isVisible() and panel.clearance.isVisible()
    assert not panel.width.isVisible()
    panel.joints.setCurrentIndex(2)
    assert panel.width.isVisible() and panel.depth.isVisible() and not panel.diameter.isVisible()
    panel.keep.setCurrentIndex(1)
    assert not panel.joints.isVisible() and not panel.width.isVisible()
    assert panel.joints_choice() is None


def test_fields_show_the_project_unit(panel):
    panel.joints.setCurrentIndex(1)
    assert panel._joint_labels["Clearance"].text() == "Clearance (cm)"


def test_splitting_with_pegs_from_the_panel(panel):
    panel.joints.setCurrentIndex(1)
    panel.diameter.setText("0.2")
    panel.length.setText("0.2")
    panel.apply()
    assert len(panel.project.models) == 2 and panel.changes
    assert all(solids.known(m.mesh) is not None for m in panel.project.models)


def test_a_joint_that_does_not_fit_shows_a_message_and_changes_nothing(panel):
    panel.joints.setCurrentIndex(1)
    panel.diameter.setText("0.9")
    panel.apply()
    assert len(panel.project.models) == 1 and not panel.changes
    assert "too small" in panel.status.text()


def test_bad_numbers_are_reported(panel):
    panel.joints.setCurrentIndex(1)
    panel.count.setText("1.5")
    panel.apply()
    assert "whole number" in panel.status.text() and len(panel.project.models) == 1


def test_the_dovetail_count_shows_for_a_dovetail_and_defaults_to_one(panel):
    panel.joints.setCurrentIndex(1)
    assert not panel.dovetails.isVisible()
    panel.joints.setCurrentIndex(2)
    assert panel.dovetails.isVisible()
    assert panel.joints_choice()["count"] == 1
    panel.dovetails.setText("2")
    assert panel.joints_choice()["count"] == 2


def test_splitting_with_two_dovetails_from_the_panel(panel):
    panel.joints.setCurrentIndex(2)
    panel.dovetails.setText("2")
    panel.apply()
    assert len(panel.project.models) == 2 and panel.changes


def test_a_dovetail_count_that_is_not_a_whole_number_is_reported(panel):
    panel.joints.setCurrentIndex(2)
    panel.dovetails.setText("0")
    panel.apply()
    assert "whole number" in panel.status.text() and len(panel.project.models) == 1
