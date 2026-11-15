import json
import os
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QInputDialog

from meshmaster.app import MainWindow
from meshmaster.project import Project


def test_a_plane_not_aligned_to_an_axis_is_described_as_transformed():
    project = Project.new()
    tilted = project.add_plane_at([0, 0, 1], [1, 1, 0])

    assert tilted.describe() == "transformed"


def test_an_axis_aligned_plane_keeps_its_label_and_offset():
    project = Project.new()
    plane = project.add_plane("y", 10.0)

    assert plane.describe() == "XZ at y = 10.00"
    assert np.allclose(plane.normal, [0, 1, 0])
    assert plane.axis == "y" and plane.offset == pytest.approx(10.0)


def test_a_plane_with_a_point_and_normal_is_saved_and_opened_the_same_way(tmp_path):
    project = Project.new()
    project.add_plane_at([1, 2, 3], [0, 0, 1])
    path = tmp_path / "pn.meshmaster"
    project.save(path)

    reopened = Project.open(path)

    assert np.allclose(reopened.planes[0].origin, [1, 2, 3])
    assert np.allclose(reopened.planes[0].normal, [0, 0, 1])


def test_a_file_that_stores_axis_and_offset_still_opens(tmp_path):
    project = Project.new()
    project.add_plane("x", 2.0)
    path = tmp_path / "old.meshmaster"
    project.save(path)
    with zipfile.ZipFile(path) as archive:
        data = json.loads(archive.read("project.json"))
    data["planes"] = [{"axis": "x", "offset": 2.0, "name": "Plane 1", "hidden": False}]
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("project.json", json.dumps(data))

    reopened = Project.open(path)

    assert reopened.planes[0].describe() == "YZ at x = 2.00"


def test_renaming_a_plane_in_the_list_changes_its_name_and_can_be_undone(monkeypatch):
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box")
    project.add_plane("z", 0.0)
    win = MainWindow(project)
    try:
        monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Wall", True))

        win._rename_plane_dialog(project.planes[0])

        assert project.planes[0].name == "Wall"
        assert win.plane_list_texts() == ["Wall"]
        project.undo()
        assert project.planes[0].name == "Plane 1 (XY at z = 0.00)"
    finally:
        win.close()


def test_a_plane_cannot_be_renamed_to_an_empty_name():
    project = Project.new()
    plane = project.add_plane("z", 0.0)

    with pytest.raises(ValueError, match="name"):
        project.rename_plane(plane, "   ")


def test_the_add_shape_panel_adds_a_plane_at_the_chosen_kind_and_offset():
    QApplication.instance() or QApplication([])
    from meshmaster.operation_panels import ShapePanel
    project = Project.new()
    panel = ShapePanel(project, on_change=lambda: None)

    panel.kind.setCurrentText("Plane")
    panel.plane_kind.setCurrentText("XZ")
    panel.fields["offset"].setText("10")
    panel.add()

    assert [(p.axis, p.offset) for p in project.planes] == [("y", 10.0)]
    assert project.planes[0].name == "Plane 1 (XZ at y = 10.00)"


def test_an_unrenamed_plane_is_named_transformed_once_it_is_tilted():
    project = Project.new()
    plane = project.add_plane("z", 0.0)
    assert plane.name == "Plane 1 (XY at z = 0.00)"

    plane.normal = np.array([0.0, 1.0, 1.0]) / np.sqrt(2)  # what a rotation would do

    assert plane.name == "Plane 1 (transformed)"


def test_a_renamed_plane_keeps_its_name_when_it_is_tilted():
    project = Project.new()
    plane = project.add_plane("z", 0.0)
    project.rename_plane(plane, "Wall")

    plane.normal = np.array([0.0, 1.0, 1.0]) / np.sqrt(2)

    assert plane.name == "Wall"


def test_renaming_to_the_shown_name_does_not_make_the_plane_renamed():
    project = Project.new()
    plane = project.add_plane("z", 0.0)

    project.rename_plane(plane, "Plane 1 (XY at z = 0.00)")

    assert not plane.renamed
    assert plane.name == "Plane 1 (XY at z = 0.00)"


def test_a_plane_saved_with_its_label_in_the_name_opens_as_automatic(tmp_path):
    project = Project.new()
    project.add_plane("z", 1.0)
    path = tmp_path / "legacy.meshmaster"
    project.save(path)
    reopened = Project.open(path)
    assert not reopened.planes[0].renamed

    from meshmaster.project import _plane_from_file
    legacy = _plane_from_file({"axis": "z", "offset": 1.0, "name": "Plane 1 (XY at z = 1.00)"}, 0)
    assert legacy.name == "Plane 1 (XY at z = 1.00)"
    assert not legacy.renamed
