"""Bugs found in the November review. Each test names the behavior that was wrong."""
import json
import os
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from meshmaster.app import MainWindow
from meshmaster.project import Project, ProjectFileError


@pytest.fixture
def window():
    QApplication.instance() or QApplication([])
    win = MainWindow(Project.new())
    yield win
    win.project.dirty = False  # nothing to ask about when the window closes
    win.close()


# B1: changing the project unit left planes where they were.

def test_changing_the_unit_rescales_planes_with_the_models():
    project = Project.new()
    box = project.add_shape("box", size=(2, 2, 2))  # 2 cm tall
    plane = project.add_plane("z", 1.0)  # through the middle of the box

    project.set_unit("millimeter")

    assert box.mesh.vertices[:, 2].max() == pytest.approx(20.0)
    assert plane.offset == pytest.approx(10.0)  # still through the middle
    project.undo()
    assert plane.offset == pytest.approx(1.0)


# B3: a damaged or unknown project file raised KeyError, which File > Open did not catch.

def write_manifest_only(path, data):
    """A project zip holding only project.json."""
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("project.json", json.dumps(data))


def test_a_file_missing_its_models_is_refused_with_a_clear_message(tmp_path):
    path = tmp_path / "bad.meshmaster"
    write_manifest_only(path, {"format": 2, "unit": "centimeter"})
    with pytest.raises(ProjectFileError, match="not a complete MeshMaster project"):
        Project.open(path)


def test_a_file_that_is_not_json_is_refused_with_a_clear_message(tmp_path):
    path = tmp_path / "bad.meshmaster"
    path.write_text("solid part\nfacet normal 0 0 1\n")
    with pytest.raises(ProjectFileError, match="not a MeshMaster project"):
        Project.open(path)


def test_a_saved_file_records_its_format_and_a_newer_format_is_refused(tmp_path):
    project = Project.new()
    project.add_shape("box")
    path = tmp_path / "box.meshmaster"
    project.save(path)
    with zipfile.ZipFile(path) as archive:
        data = json.loads(archive.read("project.json"))
    assert data["format"] == 2

    data["format"] = 99
    write_manifest_only(path, data)
    with pytest.raises(ProjectFileError, match="newer version of MeshMaster"):
        Project.open(path)


def test_opening_a_damaged_file_from_the_window_shows_a_message_and_keeps_the_project(window, tmp_path, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: shown.append(args[2]))
    box = window.project.add_shape("box")
    path = tmp_path / "bad.meshmaster"
    write_manifest_only(path, {"format": 2, "unit": "centimeter"})

    window._run_file_action(lambda: window.open_project_from(str(path)))

    assert len(shown) == 1 and "not a complete MeshMaster project" in shown[0]
    assert window.project.models == [box]


# B4: Select all and Invert left the old plane and face selection behind.

def test_select_all_and_invert_drop_the_plane_and_face_selection():
    project = Project.new()
    box = project.add_shape("box")
    other = project.add_shape("sphere")
    plane = project.add_plane("z", 0)
    project.select([*[box], *[plane]])
    project.select_face(box, 0)

    project.select_all()
    assert project.selection == [box, other]
    assert project.plane_selection == [] and project.face_selection == []

    project.select([*[box], *[plane]])
    project.select_face(box, 0)
    project.invert_selection()
    assert project.selection == [other]
    assert project.plane_selection == [] and project.face_selection == []


# B5: hiding a plane was an undo step, but hiding a model or changing wireframe was not.
# The rule now: how things are displayed is never an undo step.

def test_display_changes_are_never_undo_steps():
    project = Project.new()
    box = project.add_shape("box")
    plane = project.add_plane("z", 0)
    steps = len(project._undo)

    project.set_appearance(box, visible=False)
    project.set_appearance(box, wireframe=True)
    project.set_appearance([plane], visible=False)

    assert len(project._undo) == steps
    assert project.dirty
    project.undo()  # undoes adding the plane, not the display changes
    assert box.hidden and box.wireframe


# B6: array copies lost their display state and their group, and the panel always said "cm".

def test_array_copies_keep_wireframe_and_are_ungrouped_without_the_option():
    project = Project.new()
    box = project.add_shape("box")
    project.set_appearance(box, wireframe=True)
    group = project.group([box])
    project.select([box])

    project.array(count=(3, 1, 1))

    copies = project.models[1:]
    assert len(copies) == 2
    assert all(copy.wireframe for copy in copies)
    assert all(project.group_of(copy) is None for copy in copies)
    assert project.group_of(box) is group


def test_the_array_gap_label_follows_the_project_unit(window):
    assert window.array_panel.gap_label.text() == "Gap (cm)"
    window.project.set_unit("millimeter")
    window.refresh()
    assert window.array_panel.gap_label.text() == "Gap (mm)"


# B12: renaming to the same name made an empty undo step, and undoing back to the saved state stayed "changed".

def test_renaming_to_the_same_name_is_not_an_undo_step():
    project = Project.new()
    box = project.add_shape("box")
    group = project.group([box])
    steps = len(project._undo)

    project.rename(box, box.name)
    project.rename(group, f"  {group.name} ")

    assert len(project._undo) == steps


def test_undoing_back_to_the_saved_state_is_not_a_change(tmp_path):
    project = Project.new()
    box = project.add_shape("box")
    project.save(tmp_path / "a.meshmaster")
    assert not project.dirty

    project.select([box])
    project.translate(x=1)
    assert project.dirty
    project.undo()
    assert not project.dirty
    project.redo()
    assert project.dirty


def test_a_different_change_after_undo_is_still_a_change(tmp_path):
    project = Project.new()
    box = project.add_shape("box")
    project.select([box])
    project.translate(x=1)
    project.save(tmp_path / "a.meshmaster")

    project.undo()
    project.translate(x=5)  # same depth of history as when saved, but not the saved state
    assert project.dirty
    project.undo()
    assert project.dirty
