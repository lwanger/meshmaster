import os
import tomllib
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


def test_the_about_text_shows_name_version_and_license():
    QApplication.instance() or QApplication([])
    pyproject = tomllib.loads(Path("pyproject.toml").read_text())
    window = MainWindow(Project.new())
    try:
        text = window.about_text()
    finally:
        window.close()

    assert text.startswith(f"MeshMaster {pyproject['project']['version']}")
    assert "MIT License" in text
