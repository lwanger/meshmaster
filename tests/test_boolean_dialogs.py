import time

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

import meshmaster.project as project_module
from meshmaster import settings
from meshmaster.app import MainWindow
from meshmaster.project import Project


@pytest.fixture
def window():
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box")
    project.add_shape("sphere")
    project.select([])
    win = MainWindow(project)
    yield win
    win._cancel_boolean()
    win.close()


def wait(window, seconds=60):
    deadline = time.time() + seconds
    while window._boolean is not None and time.time() < deadline:
        QApplication.processEvents()
        time.sleep(0.02)


def test_a_large_boolean_asks_first_and_does_nothing_when_declined(window, monkeypatch):
    settings.set_current(settings.Settings(default_unit="centimeter", boolean_warning_triangles=10))
    asked = []
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *args, **kwargs: asked.append(args[2]) or QMessageBox.No)
    window.project.select_all()
    window.refresh()
    count = len(window.project.models)

    window.boolean_panel.apply()

    assert len(asked) == 1
    assert "may take a long time" in asked[0]
    assert window._boolean is None
    assert len(window.project.models) == count


def test_a_small_boolean_runs_in_the_background_and_replaces_the_models(window):
    window.project.select_all()
    window.refresh()

    window.boolean_panel.apply()
    assert window._boolean is not None  # running now, not finished yet
    wait(window)

    assert len(window.project.models) == 1
    assert window.project.models[0].name.startswith("Union")


def test_canceling_a_boolean_leaves_the_models_and_undo_alone(window):
    window.project.select_all()
    window.refresh()
    before = [m for m in window.project.models]
    dirty_before = window.project.dirty
    window.boolean_panel.apply()

    window._cancel_boolean()

    assert window._boolean is None
    time.sleep(0.3)
    QApplication.processEvents()
    assert window.project.models == before
    assert window.project.dirty == dirty_before
