"""Shared test setup."""
import gc
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from meshmaster import settings
from meshmaster.app import MainWindow


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def make_window(qapp):
    """Build a main window for a project; every window built this way is closed after the test."""
    windows = []

    def make(project):
        window = MainWindow(project)
        windows.append(window)
        return window

    yield make
    for window in windows:
        window.project.dirty = False
        window.close()


@pytest.fixture(autouse=True)
def discard_unsaved_changes_without_asking(monkeypatch):
    """Tests never answer the unsaved-changes prompt; they accept losing the test project."""
    monkeypatch.setattr(MainWindow, "_choose_unsaved", lambda self: "discard")


@pytest.fixture(autouse=True)
def private_settings_file(tmp_path, monkeypatch):
    """Tests never read or write the real user settings. Each gets its own file in tmp_path."""
    monkeypatch.setenv("MESHMASTER_SETTINGS", str(tmp_path / "settings.json"))
    settings.reset()
    # The existing tests were written when new projects were in centimeters, so they keep getting them.
    settings.set_current(settings.Settings(default_unit="centimeter"))
    yield
    settings.reset()


def pytest_sessionfinish(session, exitstatus):
    """Close and delete every window before Python shuts down.

    Without this, windows that tests left open are destroyed by Qt while the interpreter is already
    tearing itself down, which now and then crashes the process after every test has passed."""
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        return
    for widget in QApplication.topLevelWidgets():
        project = getattr(widget, "project", None)
        if project is not None:
            project.dirty = False  # so closing does not ask about unsaved changes
        widget.close()
        widget.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()
    gc.collect()
