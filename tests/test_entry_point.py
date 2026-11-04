import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.__main__ import demo_project


@pytest.fixture
def qapp():
    return QApplication.instance() or QApplication([])


def centre(model):
    pts = model.mesh.vertices
    return (pts.max(axis=0) + pts.min(axis=0)) / 2


def test_the_demo_project_has_a_box_a_sphere_and_a_teapot():
    project = demo_project()

    assert [m.name for m in project.models] == ["Box 1", "Sphere 1", "Teapot 1"]


def test_the_demo_shapes_sit_apart_from_each_other():
    project = demo_project()
    centres = [centre(m) for m in project.models]

    for i in range(len(centres)):
        for j in range(i + 1, len(centres)):
            assert np.linalg.norm(centres[i] - centres[j]) > 3


def test_the_command_is_registered_as_meshmaster():
    import tomllib
    from pathlib import Path

    data = tomllib.loads((Path(__file__).resolve().parents[1] / "pyproject.toml").read_text())

    assert data["project"]["scripts"]["meshmaster"] == "meshmaster.__main__:main"


def test_a_project_file_on_the_command_line_opens_at_start(tmp_path, qapp):
    from meshmaster.__main__ import create_window
    from meshmaster.project import Project

    project = Project.new()
    project.add_shape("box")
    path = tmp_path / "saved.meshmaster"
    project.save(str(path))

    window = create_window([str(path)])

    assert [m.name for m in window.project.models] == ["Box 1"]
    assert window.windowTitle() == "MeshMaster - saved.meshmaster"
    window.close()


def test_no_file_starts_an_empty_project(qapp):
    from meshmaster.__main__ import create_window

    window = create_window([])

    assert window.project.models == []
    window.close()


def test_the_demo_flag_starts_with_the_demo_shapes(qapp):
    from meshmaster.__main__ import create_window

    window = create_window(["--demo"])

    assert [m.name for m in window.project.models] == ["Box 1", "Sphere 1", "Teapot 1"]
    window.close()


def test_a_file_that_is_not_a_project_is_refused(qapp):
    from meshmaster.__main__ import create_window

    with pytest.raises(SystemExit):
        create_window(["picture.png"])
