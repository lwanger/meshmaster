"""The Assistant panel: type what you want changed and Claude Code changes the open project.

Each request starts the `claude` program (see agent.py), which works on this window through `meshmaster session`
commands. You watch the changes happen and see what it says and runs. "Undo that" takes back everything the last
request did, however many steps it took."""
import html
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

from PySide6.QtCore import QProcess, QProcessEnvironment, Qt, QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QMenu, QMessageBox,
                               QPlainTextEdit, QProgressBar, QPushButton, QTextBrowser, QVBoxLayout, QWidget)

from meshmaster import agent, agent_api, attachments, keystore, marks, session, settings, theme
from meshmaster.attachment_strip import AttachmentStrip, files_in, has_files, picture_in

PLACEHOLDER = "Ask for a change, for example: add four wheels to the hollow box to make it a minecart"
NOT_INSTALLED = ("Claude Code was not found. Install it (https://claude.com/claude-code), sign in once, and "
                 "restart MeshMaster. Or set assistant_command in the settings file to the command that starts it.")
SIGN_IN = ("Claude Code needs you to sign in again. Open a terminal, run `claude`, type /login and follow the "
           "steps, then try again here.")
NOTICE = ("Each request is sent to Anthropic through your own Claude Code, along with descriptions and pictures "
          "of your model, the contents of your request and any files you attach. It can only run `meshmaster "
          "session` commands and read those files and the pictures MeshMaster draws for it, and you can undo what it does with Ctrl+Z.\n\nContinue?")
NOTICE_API = ("Each request is sent to Anthropic using your own API key (billed to you), along with descriptions "
              "and pictures of your model, the contents of your request and any files you attach. It can only run "
              "MeshMaster scripts and look at those files and the pictures MeshMaster draws, and you can undo what it does with Ctrl+Z.\n\nContinue?")
NEEDS_KEY = ("The assistant is set to use an Anthropic API key, and there is none. Add it in Edit > Preferences > "
             "Assistant, or set the ANTHROPIC_API_KEY environment variable. Or switch to Claude Code there.")
NEEDS_SDK = ("The `anthropic` package is not installed, so an API key cannot be used. Install it with "
             "`uv sync --extra api` (or `pip install \"meshmaster[api]\"`), or switch to Claude Code in Preferences.")
ANSWERING = ("Answer the questions above, by number (1. 8 mm  2. the top) or in your own words, and press Enter. "
             "Or press Use suggestions.")
USE_SUGGESTIONS = "Use your suggestions."
ONLY_MARKS = "Do what my marks on the view ask for."  # sent when there are marks and no words
ONLY_FILES = "Make a model of what the attached files show."  # sent when there are files and nothing else
PHOTO_NOTICE = ("A photo is showing in the view, so it will be in the picture that is sent to Anthropic with your marks. "
                "To leave it out, hide its plane first.\n\nSend it?")
SHOWN_COMMAND_LINES = 8


def default_client(key):
    # By name, so a folder left behind by an uninstall (importable, but empty) counts as not installed too.
    from anthropic import Anthropic
    return Anthropic(api_key=key)
WAITING = "You can type the next request now; it is sent when this one is done."
MODELS = (("Haiku (fastest)", "haiku"), ("Sonnet", "sonnet"), ("Opus (slowest)", "opus"), ("Claude Code's choice", ""))


class _RequestBox(QPlainTextEdit):
    """Where the request is typed: Enter sends, Shift+Enter starts a new line."""

    submitted = Signal()
    files_given = Signal(list)  # files dropped or pasted here, to attach
    picture_given = Signal(object)  # a picture pasted here (a QImage)

    def canInsertFromMimeData(self, mime):
        if files_in(mime) or picture_in(mime) is not None:
            return True
        # A model dropped here goes to the window, which imports it.
        return super().canInsertFromMimeData(mime) and not has_files(mime)

    def insertFromMimeData(self, mime):
        files, picture = files_in(mime), picture_in(mime)
        if files:
            self.files_given.emit(files)
        elif picture is not None:
            self.picture_given.emit(picture)
        else:
            super().insertFromMimeData(mime)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and not event.modifiers() & Qt.ShiftModifier:
            self.submitted.emit()
            return
        super().keyPressEvent(event)


class AgentPanel(QWidget):
    """The log, the box and the buttons. window supplies the project, the connection switch and refresh()."""

    _api_event = Signal(object)  # from the API thread to the interface thread
    _api_finished = Signal()

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.client_factory = default_client  # makes the API client from the key (replaced in tests)
        self._api_agent = None
        self._api_thread = None
        self._cancel = False
        self.session_id = None
        self._steps_before = None
        self._buffer = ""
        self._last_said = ""
        self._last_words = ""  # the last thing it said in this request, to tell whether it ended on questions
        self.awaiting_answers = False
        self._process = None
        self._entries = []  # everything in the log: (text, style, is_detail, full text, kind)
        self._runs = []  # the scripts it ran: {"request", "code", "failed", "undone"}
        self._request_number = 0
        self._request = ""
        self._started = 0.0
        self._work = tempfile.TemporaryDirectory(prefix="meshmaster-assistant-")
        self._pictures = Path(self._work.name) / "pictures"  # the only place the assistant may read from
        self._pictures.mkdir()
        self._scripts = Path(self._work.name) / "scripts"  # the only place the assistant may write to
        self._scripts.mkdir()
        self._files = {}  # scripts it wrote, by file name
        self._shims = agent.write_shims(Path(self._work.name) / "bin")  # a `meshmaster` command that always works
        self._brief = Path(self._work.name) / "brief.md"
        self._brief.write_text(agent.brief(self._pictures, launcher=self._shims / "meshmaster", scripts=self._scripts), encoding="utf-8")
        self.log = QTextBrowser()
        self.log.setPlaceholderText("What you ask and what the assistant does appears here.")
        self.box = _RequestBox()
        self.box.setPlaceholderText(PLACEHOLDER)
        self.box.setFixedHeight(64)
        self.strip = AttachmentStrip(self._pictures / attachments.FOLDER_NAME)
        self.attach_button = QPushButton("Attach...")
        self.attach_button.setToolTip("Send photos, a PDF or a text file with the request, for example photos of what "
                                      "to model. You can also drop files on this panel or paste a picture.")
        self._files_sent = []  # the files that went with the last request
        self.setAcceptDrops(True)
        self.send_button = QPushButton("Send")
        self.suggestions_button = QPushButton("Use suggestions")  # shown while it waits for answers
        self.suggestions_button.setToolTip("Answer every question with the assistant's own recommendation.")
        self.suggestions_button.hide()
        self.undo_button = QPushButton("Undo that")
        self.new_button = QPushButton("New conversation")
        self.export_button = QPushButton("Export")
        menu = QMenu(self.export_button)
        menu.addAction("Conversation...", self._choose_conversation_file)
        menu.addAction("Script...", self._choose_script_file)
        menu.addSeparator()
        self.include_details_action = menu.addAction("Include commands and details in the conversation")
        self.include_details_action.setCheckable(True)
        self.export_button.setMenu(menu)
        self.details_box = QCheckBox("Show details")
        self.details_box.setToolTip("Also show the commands it runs and what they print.")
        self.model_box = QComboBox()
        self.model_box.setToolTip("Which Claude model does the work. Smaller ones answer faster and cost less.")
        self._fill_models()
        self.busy = QProgressBar()  # a bar that moves back and forth while it works
        self.busy.setRange(0, 0)
        self.busy.setTextVisible(False)
        self.busy.setFixedSize(90, 12)
        self.busy.hide()
        self.status = QLabel("")
        self.totals = QLabel("")  # what the whole conversation has cost so far
        self._total_cost = self._total_tokens = self._total_steps = self._total_seconds = 0
        self._working = False
        self.markup_button = QPushButton("Mark up")
        self.markup_button.setCheckable(True)
        self.markup_button.setToolTip("Draw on the 3D view to show what you mean: circle a part, point an arrow at it. "
                                      "Press again, or Esc, to stop drawing.")
        self.marks_box = QCheckBox("")  # "Send my 2 marks", while there are marks it has not been sent
        self.marks_box.setToolTip("Send what you drew on the view with the request. You can send marks with no words.")
        self.marks_box.setChecked(True)
        self.marks_box.hide()
        self._marks_sent = []  # the marks that went with the last request
        buttons = QHBoxLayout()
        for widget in (self.send_button, self.suggestions_button, self.undo_button, self.new_button,
                       self.export_button):
            buttons.addWidget(widget)
        buttons.addStretch(1)
        buttons.addWidget(self.busy)
        buttons.addWidget(self.status)
        options = QHBoxLayout()
        options.addWidget(self.details_box)
        options.addWidget(self.model_box)
        options.addWidget(self.attach_button)
        options.addWidget(self.markup_button)
        options.addWidget(self.marks_box)
        options.addStretch(1)
        options.addWidget(self.totals)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(self.log, 1)
        layout.addWidget(self.strip)
        layout.addWidget(self.box)
        layout.addLayout(buttons)
        layout.addLayout(options)
        self._clock = QTimer(self)
        self._clock.setInterval(1000)
        self._clock.timeout.connect(self._tick)
        self.details_box.toggled.connect(self._render)
        self.model_box.currentIndexChanged.connect(self._model_chosen)
        self._api_event.connect(self._deliver)
        self._api_finished.connect(self._api_done)
        self.box.submitted.connect(self.send)
        self.box.files_given.connect(self.strip.add)
        self.box.picture_given.connect(self.strip.add_picture)
        self.strip.failed.connect(lambda why: self._add(why, f"color:{theme.current.error_text}"))
        self.attach_button.clicked.connect(self._choose_files)
        self.send_button.clicked.connect(self._send_or_stop)
        self.suggestions_button.clicked.connect(self.use_suggestions)
        self.undo_button.clicked.connect(self.undo_that)
        self.new_button.clicked.connect(self.new_conversation)
        self.undo_button.setEnabled(False)
        self._layer = window.viewport.marks
        self._layer.changed.connect(self._show_marks)
        self.markup_button.clicked.connect(lambda checked=False: self._layer.set_on(checked))
        self._show_marks()

    def _show_marks(self):
        """Bring the Mark up button and "Send my 2 marks" up to date with what is drawn."""
        waiting = len(self._layer.unsent())
        self.markup_button.setChecked(self._layer.on)
        self.markup_button.setEnabled(self._layer.available)
        self.markup_button.setVisible(self._layer.enabled)
        if waiting and self.marks_box.isHidden():
            self.marks_box.setChecked(True)  # new marks are sent unless the person says not to
        self.marks_box.setText(f"Send my {marks.count(waiting)}")
        self.marks_box.setVisible(waiting > 0)

    # ---- files to send -----------------------------------------------------------------

    def _choose_files(self):
        pictures = " ".join(f"*{suffix}" for suffix in attachments.PICTURES)
        paths, _ = QFileDialog.getOpenFileNames(self, "Attach to the request", "",
                                                f"Photos, PDF and text ({pictures} *.pdf *.txt *.md *.csv);;"
                                                "All files (*)")
        self.strip.add(paths)
        self.box.setFocus()

    def dragEnterEvent(self, event):
        if files_in(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()  # a model goes to the window, which imports it

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, event):
        self.dragEnterEvent(event)
        self.strip.add(files_in(event.mimeData()))

    @property
    def running(self):
        return self._process is not None or self._api_thread is not None

    # ---- the log -----------------------------------------------------------------------

    def _add(self, text, style="", detail=False, full=None, kind="say"):
        """Put a paragraph in the log. detail ones (commands, what they printed) show only when Show details is on.
        kind is "you", "say", "command" or "error" (for the exports)."""
        self._entries.append((text, style, detail, text if full is None else full, kind))
        if not detail or self.details_box.isChecked():
            self._paint(text, style)

    def _paint(self, text, style):
        self.log.append(f'<div style="white-space:pre-wrap; {style}">{html.escape(text)}</div>')

    def _render(self, *_):
        self.log.clear()
        for text, style, detail, _full, _kind in self._entries:
            if not detail or self.details_box.isChecked():
                self._paint(text, style)

    def _say_you(self, request):
        self._add(f"You: {request}", "margin-top:8px; font-weight:bold", kind="you")

    def show(self, event):
        """Put one event from the assistant in the log."""
        if event.kind in ("say", "done") and event.text:
            self._last_words = event.text
        if event.kind == "say":
            self._last_said = event.text
            self._add(event.text)
        elif event.kind == "do":
            lines = event.text.splitlines() or [""]
            shown = lines[:SHOWN_COMMAND_LINES] + (["..."] if len(lines) > SHOWN_COMMAND_LINES else [])
            self._add("\n".join(shown), "font-family:monospace; color:gray; margin-left:12px", True, event.text, "command")
            code = agent.script_code(event.text, self._files)
            if code is not None:
                self._runs.append({"request": self._request_number, "code": code, "failed": False, "undone": False,
                                   "ref": event.ref})
        elif event.kind == "write":
            self._files[Path(event.text.replace("\\", "/")).name] = event.content
            self._add(f"Wrote {Path(event.text.replace(chr(92), '/')).name}:\n{event.content}",
                      "font-family:monospace; color:gray; margin-left:12px", True, kind="command")
        elif event.kind == "saw":
            self._add(event.text, f"color:{theme.current.error_text}; margin-left:12px", True, kind="error")
            mine = [run for run in self._runs if event.ref and run["ref"] == event.ref] or self._runs[-1:]
            for run in mine:
                run["failed"] = True
        elif event.kind == "failed":
            if event.text != self._last_said:  # the same words are often already shown as what it said
                self._add(f"It stopped: {event.text}", f"color:{theme.current.error_text}")
            self._explain(event.text)
        elif event.kind == "done" and event.text != self._last_said:  # the end usually repeats the last words
            self._add(event.text)

    def _explain(self, text):
        """Say what to do about a failure we know the cure for."""
        lowered = text.lower()
        if any(word in lowered for word in ("authenticate", "oauth", "not logged in", "log in", "login", "api key")):
            self._add(SIGN_IN, f"color:{theme.current.error_text}")

    # ---- one request ---------------------------------------------------------------------

    def _send_or_stop(self):
        self.stop() if self.running else self.send()

    def send(self):
        """Ask for what is in the box, with the marks drawn on the view and the attached files."""
        request = self.box.toPlainText().strip()
        self._layer.finish_note()
        drawn = self._layer.unsent() if self.marks_box.isChecked() else []
        if not (request or drawn or self.strip.files) or self.running:  # one at a time: what is typed waits in the box
            return
        config = settings.get()
        using_api = config.assistant_backend == "api"
        prefix = key = client = None
        if using_api:
            key = keystore.get_api_key()
            if not key:
                self._add(NEEDS_KEY, f"color:{theme.current.error_text}")
                return
            try:
                client = self.client_factory(key)
            except ImportError:
                self._add(NEEDS_SDK, f"color:{theme.current.error_text}")
                return
        else:
            prefix = agent.command_prefix(config.assistant_command)
            if prefix is None:
                self._add(NOT_INSTALLED, f"color:{theme.current.error_text}")
                return
        if not config.assistant_notice_accepted:
            if QMessageBox.question(self, "Ask an assistant", NOTICE_API if using_api else NOTICE) != QMessageBox.Yes:
                return
            settings.update(assistant_notice_accepted=True)
        if drawn and self._layer.photo_shown() and not config.assistant_photo_accepted:
            if QMessageBox.question(self, "Ask an assistant", PHOTO_NOTICE) != QMessageBox.Yes:
                return
            settings.update(assistant_photo_accepted=True)
        report = None
        if drawn:
            try:
                report = self._layer.report(self._pictures, self.window.project, drawn,
                                            prefix=f"marks{self._request_number + 1}")
            except (OSError, ValueError) as error:
                self._add(f"Your marks could not be read, so nothing was sent: {error}",
                          f"color:{theme.current.error_text}")
                return
        self.box.clear()
        self._last_words = ""
        self._set_awaiting(False)
        self._request_number += 1
        self._request = request
        attached = self._files_sent = self.strip.take()
        said = [request] if request else []
        said += [f"(with {marks.count(len(drawn))})"] if drawn else []
        said += [f"(attached: {attachments.names(attached)})"] if attached else []
        self._say_you(" ".join(said))
        self._marks_sent = drawn
        if drawn:
            request = request or ONLY_MARKS
            self._layer.set_on(False)
            self._layer.set_sent(drawn)
        elif attached:
            request = request or ONLY_FILES
        self.window.project.attached_folder = self.strip.folder  # scripts may put these photos on a plane
        words = self._with_marks(self._with_selection(request), report, files=not using_api)
        if attached:
            words += "\n\n" + attachments.explain(attached, files=not using_api)
        self._steps_before = self.window.project.undo_steps
        self._started = time.monotonic()
        if using_api:
            self._start_api(client, words, config, marks.picture_files(report) if report else (), attached)
        else:
            self._start_claude_code(prefix, words, config)

    def _start_claude_code(self, prefix, request, config):
        self.window.assistant_action.setChecked(True)  # the request works through the session
        command = agent.build_command(prefix, self._brief, self._pictures,
                                      session_id=self.session_id, model=config.assistant_model,
                                      max_turns=config.assistant_max_turns, budget=config.assistant_budget_usd,
                                      launcher=self._shims / "meshmaster", scripts=self._scripts)
        self._buffer = ""
        process = QProcess(self)
        process.setProgram(command[0])
        process.setArguments(command[1:])
        process.setWorkingDirectory(self._work.name)  # edits are accepted only here and in the scripts folder
        environment = QProcessEnvironment.systemEnvironment()
        here = str(Path(sys.executable).parent)
        environment.insert("PATH", os.pathsep.join([str(self._shims), here, environment.value("PATH")]))
        process.setProcessEnvironment(environment)
        process.readyReadStandardOutput.connect(self._read)
        process.started.connect(lambda: self._give(request))
        process.finished.connect(self._finished)
        process.errorOccurred.connect(self._errored)
        self._process = process
        self._show_running(True)
        process.start()

    def _start_api(self, client, request, config, pictures=(), attached=()):
        if self._api_agent is None:
            self._api_agent = agent_api.ApiAgent(client, config.assistant_model, self._execute, self._pictures)
        self._api_agent.model = agent_api.model_id(config.assistant_model)  # settings may have changed
        self._api_agent.max_steps, self._api_agent.max_tokens = config.assistant_max_turns, config.assistant_max_tokens
        self._cancel = False
        self._api_thread = threading.Thread(target=self._api_work, args=(request, pictures, attached), daemon=True)
        self._show_running(True)
        self._api_thread.start()

    def _api_work(self, request, pictures, attached):
        try:
            self._api_agent.ask(request, self._api_event.emit, cancelled=lambda: self._cancel,
                                pictures=pictures, attached=attached)
        except Exception as error:  # a bug here must not leave the panel stuck on "Working"
            self._api_event.emit(agent.Event("failed", f"{type(error).__name__}: {error}"))
        finally:
            self._api_finished.emit()

    def _execute(self, op, **fields):
        """One session operation for the API thread, run where the project may be touched (the interface thread)."""
        assistant = self.window.assistant
        return assistant._call(lambda: session.handle(assistant.host, {"op": op, **fields}))

    def _api_done(self):
        thread, self._api_thread = self._api_thread, None
        if thread is not None:
            thread.join(2)
        self._show_running(False)
        self._after_request()

    def _after_request(self):
        """The request has ended: offer the undo, and when it ended on questions and changed nothing, show that
        the next thing typed is the answer."""
        changed = self.window.project.undo_steps > (self._steps_before or 0)
        self.undo_button.setEnabled(changed)
        self._set_awaiting(not changed and agent.asks_questions(self._last_words))
        self.window.refresh()

    def _set_awaiting(self, awaiting):
        self.awaiting_answers = awaiting
        self.suggestions_button.setVisible(awaiting)
        if not self.running:
            self.box.setPlaceholderText(ANSWERING if awaiting else PLACEHOLDER)
        if awaiting:
            self.status.setText("Waiting for your answers")
            self.box.setFocus()
        elif self.status.text() == "Waiting for your answers":
            self.status.setText("")

    def use_suggestions(self):
        """Answer the questions with the assistant's own recommendations."""
        if self.awaiting_answers and not self.running:
            self.box.setPlainText(USE_SUGGESTIONS)
            self.send()

    def _give(self, request):
        """Send the request on standard input (a command line cannot hold a long one) and say it is complete."""
        self._process.write(request.encode("utf-8"))
        self._process.closeWriteChannel()

    def _with_selection(self, request):
        project = self.window.project
        picked = [m.name for m in project.selection if hasattr(m, "name")]
        return request + (f"\n\n(Selected in the window: {', '.join(picked)}.)" if picked else "")

    @staticmethod
    def _with_marks(request, report, files=True):
        return f"{request}\n\n{marks.explain(report, files)}" if report else request

    def _marks_not_done(self):
        """The request failed or was stopped: its marks can be sent again."""
        still_there = [mark for mark in self._marks_sent if mark in self._layer.marks]
        self._marks_sent = []
        if still_there:
            self._layer.set_sent(still_there, False)

    def _files_not_seen(self):
        """The request failed or was stopped and the conversation does not hold it: its files wait to go again."""
        sent, self._files_sent = self._files_sent, []
        if sent:
            self.strip.put_back(sent)

    def _read(self):
        self._buffer += bytes(self._process.readAllStandardOutput()).decode("utf-8", "replace")
        *lines, self._buffer = self._buffer.split("\n")
        for line in lines:
            self._handle(line)

    def _handle(self, line):
        if line.strip() and not line.lstrip().startswith("{"):  # not the program's report: an error from the system
            self._add(line.strip()[-600:], f"color:{theme.current.error_text}")
            self._explain(line)
        for event in agent.parse_line(line):
            self._deliver(event)

    def _deliver(self, event):
        """Show one event from either backend, and keep the status line and totals."""
        if event.session_id:
            self.session_id = event.session_id
        self.show(event)
        if event.kind == "failed":
            self._marks_not_done()
            if not event.kept:
                self._files_not_seen()
        if event.kind in ("done", "failed"):
            self._files_sent = []
            self._working = False  # the clock must not overwrite the result
            if event.cost or event.tokens:
                used = f"${event.cost:.2f}" if event.cost else f"{event.tokens:,} tokens"
                took = f", {event.turns} steps, {event.seconds:.0f} s" if event.turns else ""
                self.status.setText(f"{event.kind}: {used}{took}")
                self._total_cost += event.cost
                self._total_tokens += event.tokens
                self._total_steps += event.turns
                self._total_seconds += event.seconds
                spent = [f"${self._total_cost:.2f}"] if self._total_cost else []
                spent += [f"{self._total_tokens:,} tokens"] if self._total_tokens else []
                self.totals.setText(f"Total: {', '.join(spent)}, {self._total_steps} steps, "
                                    f"{self._total_seconds:.0f} s")

    def _finished(self, code, _status):
        if self._buffer.strip():
            self._handle(self._buffer)
        self._buffer = ""
        errors = bytes(self._process.readAllStandardError()).decode("utf-8", "replace").strip()
        if code != 0 and errors:
            self._add(errors[-600:], f"color:{theme.current.error_text}")
        if code != 0:  # it also ends this way when it is stopped
            self._marks_not_done()
            self._files_not_seen()
        self._process.deleteLater()
        self._process = None
        self._show_running(False)
        self._after_request()

    def _errored(self, error):
        if error == QProcess.FailedToStart:
            self._add(NOT_INSTALLED, f"color:{theme.current.error_text}")
            self._marks_not_done()
            self._files_not_seen()
            self._process.deleteLater()
            self._process = None
            self._show_running(False)

    def _show_running(self, running):
        self.send_button.setText("Stop" if running else "Send")
        self.box.setPlaceholderText(WAITING if running else PLACEHOLDER)
        self.new_button.setEnabled(not running)
        self.model_box.setEnabled(not running)
        self.busy.setVisible(running)
        self._working = running
        if running:
            self._clock.start()
            self._tick()
            self.undo_button.setEnabled(False)
        else:
            self._clock.stop()
            if self.status.text().startswith("Working"):
                self.status.setText("")

    def _tick(self):
        if self._working:
            self.status.setText(f"Working... {time.monotonic() - self._started:.0f} s")

    def stop(self):
        """End the request in progress. What it has already changed stays; Undo that takes it back."""
        if self._process is not None:
            self._process.terminate()
            QTimer.singleShot(3000, self, self._kill_if_still_running)
            self._add("Stopped.", "color:gray")
        elif self._api_thread is not None:
            self._cancel = True  # it stops before its next step
            self._add("Stopping...", "color:gray")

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
        for run in self._runs:
            if run["request"] == self._request_number:
                run["undone"] = True
        self.undo_button.setEnabled(False)
        self._add(f"Undone ({count} step{'s' if count != 1 else ''}).", "color:gray")
        self.window.refresh()

    def new_conversation(self):
        """Forget the conversation, so the next request starts fresh."""
        self.session_id = None
        self._api_agent = None
        self._total_cost = self._total_tokens = self._total_steps = self._total_seconds = 0
        self.totals.setText("")
        self._set_awaiting(False)
        self._add("New conversation.", "color:gray; margin-top:8px")

    # ---- the model and the exports ---------------------------------------------------------

    def _fill_models(self):
        chosen = settings.get().assistant_model
        self.model_box.blockSignals(True)
        self.model_box.clear()
        for label, value in MODELS:
            self.model_box.addItem(label, value)
        if chosen and self.model_box.findData(chosen) < 0:
            self.model_box.addItem(chosen, chosen)  # one named in the settings file
        self.model_box.setCurrentIndex(self.model_box.findData(chosen))
        self.model_box.blockSignals(False)

    def refresh_settings(self):
        """The settings were changed elsewhere (Preferences): show the model now chosen."""
        self._fill_models()

    def _model_chosen(self, _index):
        settings.update(assistant_model=self.model_box.currentData() or "")

    def _choose_conversation_file(self):
        name, _ = QFileDialog.getSaveFileName(self, "Export conversation", "conversation.md",
                                              "Markdown (*.md);;HTML (*.html);;Text (*.txt)")
        if name:
            self.export_conversation(name)

    def _choose_script_file(self):
        name, _ = QFileDialog.getSaveFileName(self, "Export script", "assistant_steps.py", "Python (*.py)")
        if name:
            self.export_script(name)

    def export_conversation(self, path):
        """Write the conversation as Markdown (.md), HTML (.html) or plain text. The commands it ran and what they
        printed are included when the export menu's details box is checked."""
        path = Path(path)
        details = self.include_details_action.isChecked()
        entries = [e for e in self._entries if details or not e[2]]
        kind = path.suffix.lower()
        if kind in (".html", ".htm"):
            body = "\n".join(f'<div style="white-space:pre-wrap; {style}">{html.escape(text)}</div>'
                             for text, style, _detail, _full, _kind in entries)
            text = ("<!DOCTYPE html>\n<html><head><meta charset=\"utf-8\"><title>MeshMaster assistant conversation"
                    "</title></head>\n<body style=\"font-family:sans-serif; max-width:50em; margin:2em auto\">\n"
                    f"{body}\n</body></html>\n")
        elif kind == ".md":
            parts = []
            for _text, _style, _detail, full, entry in entries:
                if entry == "you":
                    parts.append(f"**You:** {full[5:]}")
                elif entry in ("command", "error"):
                    parts.append(f"```\n{full}\n```")
                else:
                    parts.append(full)
            text = "\n\n".join(parts) + "\n"
        else:
            text = "\n\n".join(full for _t, _s, _d, full, _k in entries) + "\n"
        path.write_text(text, encoding="utf-8")

    def export_script(self, path):
        """Write the steps that changed the project as one script: failed steps (which changed nothing) and steps
        taken back with Undo that are left out."""
        lines = ["# Steps the MeshMaster assistant ran, in order. Each block was one undo step.",
                 "# Each starts from the project as the one before left it.", ""]
        last = None
        requests = {}
        number = 0
        for text, _style, _detail, _full, _kind in self._entries:
            if text.startswith("You: "):
                number += 1
                requests[number] = text[5:]
        for run in self._runs:
            if run["failed"] or run["undone"]:
                continue
            if run["request"] != last:
                last = run["request"]
                asked = requests.get(last, "").replace("\n", " ")
                lines += [f"# Request: {asked}", ""]
            lines += [agent.tidy_script(run["code"]).rstrip(), ""]
        Path(path).write_text("\n".join(lines), encoding="utf-8")

    def close_session(self):
        """Stop anything running (the window is closing)."""
        self._cancel = True
        if self._process is not None:
            self._process.kill()
            self._process.waitForFinished(2000)
        if self._api_thread is not None:
            self._api_thread.join(2)
        self._work.cleanup()
