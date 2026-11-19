"""The project tells whoever listens what changed; the window listens and refreshes once."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


def heard(project):
    notes = []
    project.subscribe(lambda what: notes.append(set(what)))
    return notes


def test_each_kind_of_change_is_announced():
    project = Project.new()
    notes = heard(project)

    box = project.add_shape("box")
    assert {"content"} in notes
    project.select([])  # adding a shape selects it, so start from nothing selected
    notes.clear()

    project.select([box])
    assert notes == [{"selection"}]
    notes.clear()

    project.set_appearance(box, visible=False)
    assert notes == [{"display"}]
    notes.clear()

    project.translate(x=1)
    assert notes == [{"content"}]
    notes.clear()

    project.undo()
    assert {"content"} in notes


def test_saving_is_announced_so_the_title_can_drop_its_unsaved_mark(tmp_path):
    project = Project.new()
    project.add_shape("box")
    notes = heard(project)
    project.save(tmp_path / "a.meshmaster")
    assert notes == [{"saved"}]


def test_nothing_is_announced_when_nothing_changed():
    project = Project.new()
    box = project.add_shape("box")
    project.select([box])
    notes = heard(project)
    project.select([box])
    project.rename(box, box.name)
    assert notes == []


def test_a_listener_can_stop_listening():
    project = Project.new()
    notes = []
    stop = project.subscribe(lambda what: notes.append(what))
    stop()
    project.add_shape("box")
    assert notes == []


@pytest.fixture
def window():
    QApplication.instance() or QApplication([])
    win = MainWindow(Project.new())
    yield win
    win.project.dirty = False
    win.close()


def test_a_change_made_straight_on_the_project_reaches_the_window_once(window, monkeypatch):
    refreshes = []
    real = window.refresh
    monkeypatch.setattr(window, "refresh", lambda: (refreshes.append(1), real())[1])

    box = window.project.add_shape("box")  # as a script would: not through the window
    window.project.select([box])
    window.project.set_appearance(box, visible=False)
    assert refreshes == []  # nothing yet: the window waits until the change is over
    QApplication.processEvents()

    assert refreshes == [1]  # three changes, one refresh
    assert window.model_rows() == ["Box 1"]


def test_opening_a_project_hands_the_window_a_new_project(window, tmp_path):
    other = Project.new()
    other.add_shape("sphere")
    path = tmp_path / "other.meshmaster"
    other.save(path)
    old = window.project

    window.open_project_from(str(path))

    new = window.project
    assert new is not old
    assert [m.name for m in new.models] == ["Sphere 1"]
    for holder in (window.transform_panel, window.shape_panel, window.boolean_panel, window.split_panel,
                   window.mirror_panel, window.array_panel, window.gizmo):
        assert holder.project is new
    assert window.model_rows() == ["Sphere 1"]

    old.add_shape("box")  # the old project no longer reaches the window
    QApplication.processEvents()
    assert window.model_rows() == ["Sphere 1"]

    new.add_shape("cone")  # the new one does
    QApplication.processEvents()
    assert window.model_rows() == ["Sphere 1", "Cone 1"]


def test_a_new_project_is_a_new_object_too(window):
    window.project.add_shape("box")
    window.project.dirty = False
    old = window.project
    window.new_project()
    assert window.project is not old and window.project.models == []
