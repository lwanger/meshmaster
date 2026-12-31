"""Run a script off the interface thread, with a Stop button.

While the script runs the window cannot be used (a small modal box shows, with Stop, once it has taken a moment),
so the script and the window never touch the project together. The window hears of the script's changes once,
on its own thread, when the script is done. Stop ends the script at its next line (see sandbox.time_limit)."""
import threading

from PySide6.QtCore import QEventLoop, QTimer, Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from meshmaster import sandbox

SHOW_AFTER_MS = 400  # a quick script never flashes the box


def stop():
    """End the running script at its next line (the Stop button calls this)."""
    sandbox.stop.set()


class _Box(QDialog):
    def __init__(self, parent, title):
        super().__init__(parent)
        self.setWindowTitle("MeshMaster")
        self.setModal(True)
        self.setWindowFlag(Qt.WindowCloseButtonHint, False)
        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(stop)
        # The box takes the keyboard when it opens, so Enter or Space meant for the window must not press Stop.
        self.stop_button.setAutoDefault(False)
        self.stop_button.setFocusPolicy(Qt.NoFocus)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"{title}..."))
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(self.stop_button)
        layout.addLayout(buttons)

    def reject(self):  # Esc stops the script too
        stop()


def run(parent, function, project=None, title="Running the script"):
    """The value of function(), run on another thread; an error in it is raised here. project, when given, has its
    change announcements held until the end. The window is blocked meanwhile, and a Stop box shows if it is slow."""
    outcome = {}

    def work():
        try:
            outcome["value"] = function()
        except BaseException as error:  # handed back to the caller's thread
            outcome["error"] = error

    box = _Box(parent, title)
    box.setWindowOpacity(0.0)  # in place at once (so input is blocked), seen only if the script is slow
    box.show()
    reveal = QTimer()
    reveal.setSingleShot(True)
    reveal.timeout.connect(lambda: box.setWindowOpacity(1.0))
    reveal.start(SHOW_AFTER_MS)
    loop = QEventLoop()
    thread = threading.Thread(target=work, daemon=True)
    poll = QTimer()
    poll.setInterval(20)
    poll.timeout.connect(lambda: None if thread.is_alive() else loop.quit())
    deferring = project.deferring() if project is not None else None
    if deferring is not None:
        deferring.__enter__()
    try:
        thread.start()
        poll.start()
        loop.exec()
        thread.join()
    finally:
        poll.stop()
        reveal.stop()
        box.hide()
        box.deleteLater()
        if deferring is not None:
            deferring.__exit__(None, None, None)
    if "error" in outcome:
        raise outcome["error"]
    return outcome.get("value")
