import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


@pytest.fixture
def window():
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box")
    sphere = project.add_shape("sphere")
    project.select([sphere])
    project.translate(x=8)
    project.select([])
    win = MainWindow(project)
    win.resize(1280, 800)
    win.show()
    QApplication.processEvents()
    yield win
    win.close()


def assert_every_model_between_the_planes(window):
    """Each visible model's points must lie between the near and far clipping planes, or part of it is cut away."""
    camera = window.viewport.renderer.GetActiveCamera()
    position = np.array(camera.GetPosition(), dtype=float)
    direction = np.array(camera.GetFocalPoint(), dtype=float) - position
    direction /= np.linalg.norm(direction)
    near, far = camera.GetClippingRange()
    for model in window.project.models:
        depths = (model.mesh.vertices - position) @ direction
        assert depths.min() >= near, f"{model.name} is nearer than the near plane"
        assert depths.max() <= far, f"{model.name} is beyond the far plane"


def wheel(window, steps):
    for _ in range(abs(steps)):
        window.viewport.zoom_by(0.9 if steps > 0 else 1 / 0.9)


def test_zooming_in_keeps_every_model_between_the_planes(window):
    wheel(window, 12)

    assert_every_model_between_the_planes(window)


def test_zooming_out_keeps_every_model_between_the_planes(window):
    wheel(window, -40)

    assert_every_model_between_the_planes(window)


def test_panning_keeps_every_model_between_the_planes(window):
    wheel(window, 6)
    window.viewport.pan_by(250, -120)

    assert_every_model_between_the_planes(window)


def test_a_standard_view_keeps_every_model_between_the_planes(window):
    wheel(window, -10)
    window.viewport.standard_view("front")

    assert_every_model_between_the_planes(window)


def test_zooming_in_then_out_brings_back_the_whole_model_list_view(window):
    wheel(window, 12)
    wheel(window, -12)

    assert_every_model_between_the_planes(window)
