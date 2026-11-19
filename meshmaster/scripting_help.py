"""The scripting guide: docs/scripting.md shown as a formatted page, from the Help menu."""
from pathlib import Path

from PySide6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout

DOCS = Path(__file__).resolve().parent.parent / "docs"


def guide_text():
    try:
        return (DOCS / "scripting.md").read_text(encoding="utf-8")
    except OSError:
        return "# Scripting\n\nThe scripting guide could not be read."


class ScriptingHelp(QDialog):
    """The guide in a window of its own that stays open while you work. Pictures go in docs/images and are
    shown with ![](images/name.png)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Scripting")
        self.resize(760, 680)
        self.setModal(False)
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(True)
        self.browser.setSearchPaths([str(DOCS), str(DOCS / "images")])
        self.browser.setMarkdown(guide_text())
        layout = QVBoxLayout(self)
        layout.addWidget(self.browser)
