"""The view on screen when a project is saved comes back when it is opened."""
import json
import zipfile

import numpy as np
from PySide6.QtWidgets import QApplication

from meshmaster.project import Project


def camera(window):
    view = window.viewport.camera_view()
    return np.array([*view.position, *view.focal_point, *view.view_up])


def shown_window(make_window, project):
    window = make_window(project)
    window.resize(1200, 800)
    window.show()
    QApplication.processEvents()
    return window


def test_the_view_on_screen_is_saved_and_comes_back_on_open(make_window, tmp_path):
    project = Project.new()
    project.add_shape("box")
    window = shown_window(make_window, project)
    window.viewport.standard_view("top")
    window.viewport.turn_by(30, 20)
    looked = camera(window)
    path = str(tmp_path / "kept.meshmaster")
    window.save_project_to(path)

    other = shown_window(make_window, Project.new())
    other.open_project_from(path)
    assert np.allclose(camera(other), looked)


def test_the_view_is_stored_under_its_own_key_and_is_not_a_saved_view(make_window, tmp_path):
    window = shown_window(make_window, Project.new())
    path = str(tmp_path / "kept.meshmaster")
    window.save_project_to(path)
    data = json.loads(zipfile.ZipFile(path).read("project.json"))
    assert set(data["camera"]) >= {"position", "focal_point", "view_up"}
    assert data["views"] == []


def test_a_file_without_a_view_opens_fitted_as_before(make_window, tmp_path):
    project = Project.new()
    project.add_shape("box")
    path = str(tmp_path / "plain.meshmaster")
    project.save(path)  # saved without a window: no view in it
    window = shown_window(make_window, Project.new())
    fitted = shown_window(make_window, Project.open(path))
    window.open_project_from(path)
    assert np.allclose(camera(window), camera(fitted))


def test_turning_the_view_does_not_count_as_an_unsaved_change(make_window):
    project = Project.new()
    project.add_shape("box")
    project.dirty = False
    window = shown_window(make_window, project)
    window.viewport.turn_by(45, 10)
    assert not window.project.dirty


def test_a_project_given_at_start_up_opens_with_its_view(make_window, tmp_path):
    import meshmaster.__main__ as entry

    project = Project.new()
    project.add_shape("box")
    window = shown_window(make_window, project)
    window.viewport.standard_view("right")
    window.viewport.turn_by(-25, 15)
    looked = camera(window)
    path = str(tmp_path / "start.meshmaster")
    window.save_project_to(path)

    _, started, _ = entry.start(["meshmaster", path])
    try:
        QApplication.processEvents()
        assert np.allclose(camera(started), looked)
    finally:
        started.project.dirty = False
        started.close()
