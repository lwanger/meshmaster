import pytest

from meshmaster.app import MainWindow


@pytest.fixture(autouse=True)
def discard_unsaved_changes_without_asking(monkeypatch):
    """Tests never answer the unsaved-changes prompt; they accept losing the test project."""
    monkeypatch.setattr(MainWindow, "_choose_unsaved", lambda self: "discard")
