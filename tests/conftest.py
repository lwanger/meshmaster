"""Shared test setup."""
import gc

import pytest

from meshmaster.app import MainWindow


@pytest.fixture(autouse=True)
def discard_unsaved_changes_without_asking(monkeypatch):
    """Tests never answer the unsaved-changes prompt; they accept losing the test project."""
    monkeypatch.setattr(MainWindow, "_choose_unsaved", lambda self: "discard")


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
