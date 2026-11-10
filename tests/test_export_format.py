import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMessageBox

from meshmaster.app import MainWindow
from meshmaster.project import Project


@pytest.fixture
def window():
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box")
    win = MainWindow(project)
    project.select(project.models)
    yield win
    win.close()


def is_text_stl(path):
    return b"facet normal" in path.read_bytes()


def test_export_defaults_to_binary(window, tmp_path):
    path = tmp_path / "default.stl"

    window.export_selection_to(str(path))

    assert not is_text_stl(path)


def test_export_can_write_text(window, tmp_path):
    path = tmp_path / "text.stl"

    window.export_selection_to(str(path), binary=False)

    assert is_text_stl(path)


def test_the_export_save_dialog_offers_binary_and_text_and_writes_the_chosen_one(window, tmp_path, monkeypatch):
    monkeypatch.setattr(QInputDialog, "getItem", staticmethod(lambda *a, **k: ("millimeter", True)))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(
        lambda parent, caption, directory, filters: (str(tmp_path / "chosen.stl"), "Text STL (*.stl)")))

    window._export_selection_dialog()

    assert is_text_stl(tmp_path / "chosen.stl")


def test_the_export_save_dialog_lists_both_stl_types_with_binary_first(window, monkeypatch):
    monkeypatch.setattr(QInputDialog, "getItem", staticmethod(lambda *a, **k: ("millimeter", True)))
    seen = {}

    def fake_save(parent, caption, directory, filters):
        seen["filters"] = filters
        return "", ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(fake_save))

    window._export_selection_dialog()

    assert seen["filters"].split(";;") == ["Binary STL (*.stl)", "Text STL (*.stl)"]


def test_export_each_asks_for_binary_or_text_and_defaults_to_binary(window, tmp_path, monkeypatch):
    prompts = {}

    def fake_item(parent, title, label, items, current, editable):
        if label == "Format:":
            prompts["items"] = items
            prompts["current"] = current
            return "Text", True
        return "millimeter", True  # the unit prompt

    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(tmp_path)))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.No))
    monkeypatch.setattr(QInputDialog, "getItem", staticmethod(fake_item))

    window._export_each_dialog()

    assert prompts["items"] == ["Binary", "Text"]
    assert prompts["current"] == 0
    written = list(tmp_path.glob("*.stl"))
    assert written and all(is_text_stl(p) for p in written)
