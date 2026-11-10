import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


@pytest.fixture
def window():
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box")
    win = MainWindow(project)
    win.resize(1200, 800)
    win.show()
    QApplication.processEvents()
    yield win
    win.close()


def camera(window):
    cam = window.viewport.renderer.GetActiveCamera()
    return np.array(cam.GetPosition(), dtype=float), np.array(cam.GetFocalPoint(), dtype=float)


def test_an_arrow_key_turns_the_view(window):
    before_direction = window.viewport.view_direction()

    QTest.keyClick(window.viewport, Qt.Key_Left)

    assert not np.allclose(window.viewport.view_direction(), before_direction, atol=1e-6)


def test_shift_with_an_arrow_key_pans_without_turning(window):
    window.viewport.standard_view("front")
    before_position, before_focus = camera(window)
    before_direction = window.viewport.view_direction()

    QTest.keyClick(window.viewport, Qt.Key_Right, Qt.ShiftModifier)

    position, focus = camera(window)
    assert not np.allclose(focus, before_focus)
    assert np.allclose(window.viewport.view_direction(), before_direction, atol=1e-6)


def test_plus_zooms_in_and_minus_zooms_out(window):
    position, focus = camera(window)
    distance = np.linalg.norm(position - focus)

    QTest.keyClick(window.viewport, Qt.Key_Plus)
    closer = np.linalg.norm(camera(window)[0] - focus)
    QTest.keyClick(window.viewport, Qt.Key_Minus)
    QTest.keyClick(window.viewport, Qt.Key_Minus)
    farther = np.linalg.norm(camera(window)[0] - focus)

    assert closer < distance
    assert farther > closer
