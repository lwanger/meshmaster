"""The row of files waiting to go with the next request to the assistant, above the box where it is typed."""
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QImage
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QScrollArea, QWidget

from meshmaster import attachments

SHOWN_NAME = 24  # letters of a long name


def has_files(mime):
    return mime.hasUrls() and any(url.isLocalFile() for url in mime.urls())


def files_in(mime):
    """The files in something dropped or pasted, or [] when there are none to attach. Models are left for the
    window, which imports them."""
    paths = [url.toLocalFile() for url in mime.urls() if url.isLocalFile()] if mime.hasUrls() else []
    return [path for path in paths if Path(path).suffix.lower() not in (".stl", ".meshmaster")]


def picture_in(mime):
    """A copied picture (a screenshot, say) as a QImage, or None. Copied cells or words often carry a picture of
    themselves too: those are text."""
    if mime.hasText() or not mime.hasImage():
        return None
    image = QImage(mime.imageData())
    return None if image.isNull() else image


class AttachmentStrip(QScrollArea):
    """One button for each file, with a small picture of it; a click takes the file off again."""

    failed = Signal(str)  # why a file could not be attached

    def __init__(self, folder, parent=None):
        super().__init__(parent)
        self.folder = Path(folder)
        self.files = []
        inside = QWidget()
        self._row = QHBoxLayout(inside)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.addStretch(1)
        self.setWidget(inside)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.buttons = []
        self._show()

    def add(self, paths):
        """Attach the files at these paths; says which could not be."""
        for path in paths:
            try:
                self.files.append(attachments.attach(path, self.folder, len(self.files)))
            except (OSError, ValueError) as error:
                self.failed.emit(str(error))
        self._show()

    def add_picture(self, image):
        """Attach a pasted picture (a QImage)."""
        self.folder.mkdir(parents=True, exist_ok=True)
        pasted = self.folder.parent / "pasted.png"
        if not image.save(str(pasted), "PNG"):
            self.failed.emit("The pasted picture could not be attached.")
            return
        self.add([pasted])
        pasted.unlink()

    def take(self):
        """The files, which are no longer waiting."""
        taken, self.files = self.files, []
        self._show()
        return taken

    def put_back(self, files):
        self.files = list(files) + self.files
        self._show()

    def remove(self, attached):
        self.files.remove(attached)
        attached.path.unlink(missing_ok=True)
        self._show()

    def _show(self):
        for button in self.buttons:
            self._row.removeWidget(button)
            button.hide()
            button.deleteLater()  # later: it may be the one being clicked
        self.buttons = []
        for attached in self.files:
            name = attached.name
            short = name if len(name) <= SHOWN_NAME else name[:SHOWN_NAME - 8] + "…" + name[-7:]
            button = QPushButton(f"{short}  ✕")
            button.setToolTip(f"{name} goes to the assistant with your next request. Click to take it off.")
            if attached.kind == "picture":
                button.setIcon(QIcon(str(attached.path)))
                button.setIconSize(QSize(24, 24))
            button.clicked.connect(lambda checked=False, a=attached: self.remove(a))
            self._row.insertWidget(len(self.buttons), button, alignment=Qt.AlignTop)
            button.show()  # one added to a window already open starts hidden, and would not be measured
            self.buttons.append(button)
        self.setVisible(bool(self.files))
        self._fit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def _fit(self):
        """As tall as the buttons, and the scroll bar under them when they do not all fit."""
        needed = self._row.sizeHint()
        bar = self.horizontalScrollBar().sizeHint().height() if needed.width() > self.width() else 0
        self.setFixedHeight(max(needed.height(), 24) + bar)
