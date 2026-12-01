"""The scripting guide and the tutorials: markdown pages from docs/, shown as formatted pages from the Help menu."""
from pathlib import Path

from PySide6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout

DOCS = Path(__file__).resolve().parent.parent / "docs"
TUTORIALS = DOCS / "tutorials"
TUTORIAL_FILES = ("1-basic-geometry.md", "2-combining-and-cutting.md", "3-scripting.md", "4-ask-an-assistant.md")


def page_text(path, fallback):
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError:
        return fallback


def guide_text():
    return page_text(DOCS / "scripting.md", "# Scripting\n\nThe scripting guide could not be read.")


def tutorial_title(path):
    """The first heading of a tutorial file, as its menu label."""
    for line in page_text(path, "").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return Path(path).stem


class GuideWindow(QDialog):
    """A markdown page in a window of its own that stays open while you work. Pictures go in docs/images and are
    shown with ![](images/name.png); links to other pages in docs/ are relative to the page."""

    def __init__(self, title, text, base, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(760, 680)
        self.setModal(False)
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(True)
        self.browser.setSearchPaths([str(base), str(DOCS), str(DOCS / "images")])
        self.browser.setMarkdown(text)
        layout = QVBoxLayout(self)
        layout.addWidget(self.browser)


class ScriptingHelp(GuideWindow):
    def __init__(self, parent=None):
        super().__init__("Scripting", guide_text(), DOCS, parent)


def tutorial_paths():
    return [TUTORIALS / name for name in TUTORIAL_FILES]
