"""Letting an assistant connect to the project open in the window.

Off until the person turns it on (Tools > Let an assistant connect). Then the window listens on this computer
only (see session.py) and an assistant running `meshmaster session ...` can change the project you are looking
at. Each request runs on the interface thread, so it never collides with what the person is doing, a `run` is
one undo step, and the window redraws after it."""
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QLabel

from meshmaster import batch, session

CONNECTED_SECONDS = 20  # how long after a request the status bar says an assistant is connected


class _Job:
    """A function to run on the interface thread, and the place its result is left."""

    def __init__(self, function):
        self.function, self.done, self.result, self.error = function, threading.Event(), None, None

    def run(self):
        try:
            self.result = self.function()
        except BaseException as error:  # handed back to the thread that asked
            self.error = error
        finally:
            self.done.set()


class WindowHost:
    """The project in a window, in the form a session wants it."""

    kind = "window"

    def __init__(self, window):
        self.window = window

    @property
    def project(self):
        return self.window.project

    def replace(self, project, path=None):
        window = self.window
        window._replace_project(project)
        window._path = path
        window._set_title()
        if project.camera is not None:
            window.viewport.apply_camera_view(project.camera)

    def save(self, path):
        if str(path).lower().endswith(".meshmaster"):
            self.window.save_project_to(str(path))
        else:
            batch.save(self.project, path)

    def after_change(self):
        self.window.refresh()

    def marks(self, folder):
        return self.window.viewport.marks.report(folder, self.project)

    def file_name(self):
        return Path(self.window._path).name if self.window._path else None


class Assistant(QObject):
    """The window's side of a session: the switch, the status bar label and the hand-off to the interface thread."""

    _call_requested = Signal(object)
    _activity = Signal(str)

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.host = WindowHost(window)
        self.server = None
        self.label = QLabel()
        self.label.hide()
        window.statusBar().addPermanentWidget(self.label)
        self._call_requested.connect(self._run_job)
        self._activity.connect(self._show_connected)
        self._quiet = QTimer(self)
        self._quiet.setSingleShot(True)
        self._quiet.timeout.connect(self._show_ready)

    @property
    def enabled(self):
        return self.server is not None

    def set_enabled(self, enabled):
        if enabled and self.server is None:
            self.server = session.SessionServer(self.host, call=self._call, on_activity=self._activity.emit).start()
            self._show_ready()
            self.label.show()
            self.window.statusBar().showMessage(
                "An assistant can now connect to this window (it runs `meshmaster session ...`).", 8000)
        elif not enabled and self.server is not None:
            self.server.stop()
            self.server = None
            self._quiet.stop()
            self.label.hide()

    def _run_job(self, job):
        job.run()

    def _call(self, function):
        """Run function on the interface thread and wait for its result (called from the server's threads)."""
        job = _Job(function)
        self._call_requested.emit(job)
        if not job.done.wait(session.REQUEST_TIMEOUT):
            raise TimeoutError("the window did not answer in time")
        if job.error is not None:
            raise job.error
        return job.result

    def _show_ready(self):
        self.label.setText("Assistant ready")
        self.label.setToolTip("An assistant can connect to this window. Turn this off in Tools > Let an "
                              "assistant connect.")

    def _show_connected(self, _op):
        self.label.setText("Assistant connected")
        self._quiet.start(CONNECTED_SECONDS * 1000)
