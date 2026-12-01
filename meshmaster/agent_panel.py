"""The Assistant panel: type what you want changed and Claude Code changes the open project.

Each request starts the `claude` program (see agent.py), which works on this window through `meshmaster session`
commands. You watch the changes happen and see what it says and runs. "Undo that" takes back everything the last
request did, however many steps it took."""
import html
import os
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QProcess, QProcessEnvironment, Qt, QTimer, Signal
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QPushButton, QTextBrowser,
                               QVBoxLayout, QWidget)

from meshmaster import agent, settings

PLACEHOLDER = "Ask for a change, for example: add four wheels to the hollow box to make it a minecart"
NOT_INSTALLED = ("Claude Code was not found. Install it (https://claude.com/claude-code), sign in once, and "
                 "restart MeshMaster. Or set assistant_command in the settings file to the command that starts it.")
SIGN_IN = ("Claude Code needs you to sign in again. Open a terminal, run `claude`, type /login and follow the "
           "steps, then try again here.")
NOTICE = ("Each request is sent to Anthropic through your own Claude Code, along with descriptions and pictures "
          "of your model and the contents of your request. It can only run `meshmaster session` commands and "
          "read the pictures MeshMaster draws for it, and you can undo what it does with Ctrl+Z.\n\nContinue?")
SHOWN_COMMAND_LINES = 8


class _RequestBox(QPlainTextEdit):
    """Where the request is typed: Enter sends, Shift+Enter starts a new line."""

    submitted = Signal()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and not event.modifiers() & Qt.ShiftModifier:
            self.submitted.emit()
            return
        super().keyPressEvent(event)


class AgentPanel(QWidget):
    """The log, the box and the buttons. window supplies the project, the connection switch and refresh()."""

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.session_id = None
        self._steps_before = None
        self._buffer = ""
        self._last_said = ""
        self._process = None
        self._work = tempfile.TemporaryDirectory(prefix="meshmaster-assistant-")
        self._pictures = Path(self._work.name) / "pictures"  # the only place the assistant may read from
        self._pictures.mkdir()
        self._shims = agent.write_shims(Path(self._work.name) / "bin")  # a `meshmaster` command that always works
        self._brief = Path(self._work.name) / "brief.md"
        self._brief.write_text(agent.brief(self._pictures, launcher=self._shims / "meshmaster"), encoding="utf-8")
        self.log = QTextBrowser()
        self.log.setPlaceholderText("What you ask and what the assistant does appears here.")
        self.box = _RequestBox()
        self.box.setPlaceholderText(PLACEHOLDER)
        self.box.setFixedHeight(64)
        self.send_button = QPushButton("Send")
        self.undo_button = QPushButton("Undo that")
        self.new_button = QPushButton("New conversation")
        self.status = QLabel("")
        buttons = QHBoxLayout()
        for widget in (self.send_button, self.undo_button, self.new_button):
            buttons.addWidget(widget)
        buttons.addStretch(1)
        buttons.addWidget(self.status)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(self.log, 1)
        layout.addWidget(self.box)
        layout.addLayout(buttons)
        self.box.submitted.connect(self.send)
        self.send_button.clicked.connect(self._send_or_stop)
        self.undo_button.clicked.connect(self.undo_that)
        self.new_button.clicked.connect(self.new_conversation)
        self.undo_button.setEnabled(False)

    @property
    def running(self):
        return self._process is not None

    # ---- the log -----------------------------------------------------------------------

    def _add(self, text, style=""):
        self.log.append(f'<div style="white-space:pre-wrap; {style}">{html.escape(text)}</div>')

    def _say_you(self, request):
        self._add(f"You: {request}", "margin-top:8px; font-weight:bold")

    def show(self, event):
        """Put one event from the assistant in the log."""
        if event.kind == "say":
            self._last_said = event.text
            self._add(event.text)
        elif event.kind == "do":
            lines = event.text.splitlines() or [""]
            shown = lines[:SHOWN_COMMAND_LINES] + (["..."] if len(lines) > SHOWN_COMMAND_LINES else [])
            self._add("\n".join(shown), "font-family:monospace; color:gray; margin-left:12px")
        elif event.kind == "saw":
            self._add(event.text, "color:#b00020; margin-left:12px")
        elif event.kind == "failed":
            if event.text != self._last_said:  # the same words are often already shown as what it said
                self._add(f"It stopped: {event.text}", "color:#b00020")
            self._explain(event.text)
        elif event.kind == "done" and event.text != self._last_said:  # the end usually repeats the last words
            self._add(event.text)

    def _explain(self, text):
        """Say what to do about a failure we know the cure for."""
        lowered = text.lower()
        if any(word in lowered for word in ("authenticate", "oauth", "not logged in", "log in", "login", "api key")):
            self._add(SIGN_IN, "color:#b00020")

    # ---- one request ---------------------------------------------------------------------

    def _send_or_stop(self):
        self.stop() if self.running else self.send()

    def send(self):
        """Ask for what is in the box."""
        request = self.box.toPlainText().strip()
        if not request or self.running:
            return
        prefix = agent.command_prefix(settings.get().assistant_command)
        if prefix is None:
            self._add(NOT_INSTALLED, "color:#b00020")
            return
        if not settings.get().assistant_notice_accepted:
            if QMessageBox.question(self, "Ask an assistant", NOTICE) != QMessageBox.Yes:
                return
            settings.update(assistant_notice_accepted=True)
        self.window.assistant_action.setChecked(True)  # the request works through the session
        self.box.clear()
        self._say_you(request)
        config = settings.get()
        command = agent.build_command(prefix, self._brief, self._pictures,
                                      session_id=self.session_id, model=config.assistant_model,
                                      max_turns=config.assistant_max_turns, budget=config.assistant_budget_usd,
                                      launcher=self._shims / "meshmaster")
        self._steps_before = self.window.project.undo_steps
        self._buffer = ""
        process = QProcess(self)
        process.setProgram(command[0])
        process.setArguments(command[1:])
        folder = self.window.project.script_folder
        process.setWorkingDirectory(str(folder if folder else Path.home()))
        environment = QProcessEnvironment.systemEnvironment()
        here = str(Path(sys.executable).parent)
        environment.insert("PATH", os.pathsep.join([str(self._shims), here, environment.value("PATH")]))
        process.setProcessEnvironment(environment)
        process.readyReadStandardOutput.connect(self._read)
        process.started.connect(lambda text=self._with_selection(request): self._give(text))
        process.finished.connect(self._finished)
        process.errorOccurred.connect(self._errored)
        self._process = process
        self._show_running(True)
        process.start()

    def _give(self, request):
        """Send the request on standard input (a command line cannot hold a long one) and say it is complete."""
        self._process.write(request.encode("utf-8"))
        self._process.closeWriteChannel()

    def _with_selection(self, request):
        project = self.window.project
        picked = [m.name for m in project.selection if hasattr(m, "name")]
        return request + (f"\n\n(Selected in the window: {', '.join(picked)}.)" if picked else "")

    def _read(self):
        self._buffer += bytes(self._process.readAllStandardOutput()).decode("utf-8", "replace")
        *lines, self._buffer = self._buffer.split("\n")
        for line in lines:
            self._handle(line)

    def _handle(self, line):
        if line.strip() and not line.lstrip().startswith("{"):  # not the program's report: an error from the system
            self._add(line.strip()[-600:], "color:#b00020")
            self._explain(line)
        for event in agent.parse_line(line):
            if event.session_id:
                self.session_id = event.session_id
            self.show(event)
            if event.kind in ("done", "failed") and event.cost:
                self.status.setText(f"{event.kind}: ${event.cost:.2f}")

    def _finished(self, code, _status):
        if self._buffer.strip():
            self._handle(self._buffer)
        self._buffer = ""
        errors = bytes(self._process.readAllStandardError()).decode("utf-8", "replace").strip()
        if code != 0 and errors:
            self._add(errors[-600:], "color:#b00020")
        self._process.deleteLater()
        self._process = None
        self._show_running(False)
        self.undo_button.setEnabled(self.window.project.undo_steps > (self._steps_before or 0))
        self.window.refresh()

    def _errored(self, error):
        if error == QProcess.FailedToStart:
            self._add(NOT_INSTALLED, "color:#b00020")
            self._process.deleteLater()
            self._process = None
            self._show_running(False)

    def _show_running(self, running):
        self.send_button.setText("Stop" if running else "Send")
        self.box.setEnabled(not running)
        self.new_button.setEnabled(not running)
        if running:
            self.status.setText("Working...")
            self.undo_button.setEnabled(False)
        elif self.status.text() == "Working...":
            self.status.setText("")

    def stop(self):
        """End the request in progress. What it has already changed stays; Undo that takes it back."""
        if self._process is not None:
            self._process.terminate()
            QTimer.singleShot(3000, self, self._kill_if_still_running)
            self._add("Stopped.", "color:gray")

    def _kill_if_still_running(self):
        if self._process is not None and self._process.state() != QProcess.NotRunning:
            self._process.kill()

    # ---- after a request -------------------------------------------------------------------

    def undo_that(self):
        """Take back every step the last request made."""
        project = self.window.project
        count = max(0, project.undo_steps - (self._steps_before or 0))
        for _ in range(count):
            project.undo()
        self._steps_before = project.undo_steps
        self.undo_button.setEnabled(False)
        self._add(f"Undone ({count} step{'s' if count != 1 else ''}).", "color:gray")
        self.window.refresh()

    def new_conversation(self):
        """Forget the conversation, so the next request starts fresh."""
        self.session_id = None
        self._add("New conversation.", "color:gray; margin-top:8px")

    def close_session(self):
        """Stop anything running (the window is closing)."""
        if self._process is not None:
            self._process.kill()
            self._process.waitForFinished(2000)
        self._work.cleanup()
