"""Window fixes from the November review."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


@pytest.fixture
def window():
    QApplication.instance() or QApplication([])
    win = MainWindow(Project.new())
    win.resize(1280, 800)
    yield win
    win.project.dirty = False
    win.close()


# B7: the key hint beside Move / Rotate / Scale was cut off by the right panel.

def test_the_key_hint_fits_inside_the_view(window):
    window.show()
    QApplication.processEvents()
    bar = window.viewport._mode_bar
    assert bar.geometry().right() <= window.viewport.width()
    assert window.viewport.mode_hint.wordWrap()


# B10: collapsed groups were remembered by name.

def test_a_collapsed_group_stays_collapsed_when_renamed_and_does_not_fold_its_namesake(window):
    project = window.project
    first = project.group([project.add_shape("box")])
    second = project.group([project.add_shape("sphere")])
    project.rename_group(second, first.name)  # two groups with the same name
    window.refresh()

    window.model_list.toggle_group(first)
    assert window.row_kinds() == ["group", "group", "model"]  # only the first is folded

    project.rename_group(first, "Renamed")
    window.refresh()
    assert window.row_kinds() == ["group", "group", "model"]  # and it stays folded under its new name


# B11: closing the window stopped a running boolean before asking about unsaved changes.

def test_canceling_the_close_leaves_a_running_boolean_alone(window, monkeypatch):
    window.project.add_shape("box")  # an unsaved change
    canceled = []
    monkeypatch.setattr(window, "_cancel_boolean", lambda: canceled.append(1))
    monkeypatch.setattr(window, "_choose_unsaved", lambda: "cancel")

    window.show()
    window.close()

    assert window.isVisible()
    assert canceled == []

    monkeypatch.setattr(window, "_choose_unsaved", lambda: "discard")
    window.close()
    assert canceled == [1]
