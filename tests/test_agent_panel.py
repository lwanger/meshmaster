"""The Assistant panel, with a stand-in for Claude Code that really drives the window through `meshmaster session`."""
import json
import subprocess
import sys
import textwrap
import time

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from meshmaster import agent, settings
from meshmaster.project import Project

FAKE = textwrap.dedent('''
    import json, subprocess, sys, time
    args = sys.argv[1:]
    request = sys.stdin.read()
    resumed = args[args.index("--resume") + 1] if "--resume" in args else None

    def emit(**data):
        print(json.dumps(data), flush=True)

    def command(code):
        import shlex
        return "meshmaster session --session window run -c " + shlex.quote(code)

    def session(code):
        run = subprocess.run([sys.executable, "-m", "meshmaster", "session", "--session", "window", "run", "-c", code],
                             capture_output=True, text=True)
        return run.stdout + run.stderr

    if "slow" in request:
        emit(type="assistant", message={"content": [{"type": "text", "text": "Thinking."}]})
        time.sleep(60)
    if "expired" in request:
        emit(type="assistant", message={"content": [{"type": "text", "text": "Failed to authenticate: OAuth session expired"}]})
        emit(type="result", subtype="success", is_error=True, result="Failed to authenticate: OAuth session expired")
        sys.exit(1)
    if "plain" in request:
        print("The command line is too long.")
        sys.exit(1)
    if "crash" in request:
        print("claude: not signed in", file=sys.stderr)
        sys.exit(1)
    emit(type="system", subtype="init")
    emit(type="assistant", message={"content": [{"type": "text", "text": "ASKED: " + request.replace("\\n", " | ")}]})
    if resumed:
        emit(type="assistant", message={"content": [{"type": "text", "text": "RESUMED " + resumed}]})
    if "vague" in request:
        questions = "A hole in the box. Before I start:\\n1. How big? 8 mm (recommended) or 22 mm.\\n2. Which face?"
        emit(type="assistant", message={"content": [{"type": "text", "text": questions}]})
        emit(type="result", subtype="success", is_error=False, result=questions, session_id="fake-1", total_cost_usd=0.01)
        sys.exit(0)
    if "bigscript" in request:
        import tempfile
        path = tempfile.mkdtemp() + "/step.py"
        code = 'project.add_shape("box", name="long")\\nproject.add_shape("cylinder", name="longer")\\n'
        emit(type="assistant", message={"content": [{"type": "tool_use", "id": "w", "name": "Write",
                                                     "input": {"file_path": path, "content": code}}]})
        open(path, "w").write(code)
        emit(type="assistant", message={"content": [{"type": "tool_use", "id": "r", "name": "Bash", "input": {
            "command": "meshmaster session --session window run " + path}}]})
        subprocess.run([sys.executable, "-m", "meshmaster", "session", "--session", "window", "run", path])
    if "minecart" in request:
        for code in ('project.add_shape("box", name="cart")', 'project.add_shape("cylinder", name="wheel")'):
            emit(type="assistant", message={"content": [{"type": "tool_use", "name": "Bash", "input": {"command": command(code)}}]})
            session(code)
        emit(type="user", message={"content": [{"type": "tool_result", "content": "line 1: boom", "is_error": True}]})
    emit(type="result", subtype="success", is_error=False, result="Made a minecart.", session_id="fake-1",
         total_cost_usd=0.05)
''')


@pytest.fixture
def panel(make_window, qapp, tmp_path, monkeypatch):
    fake = tmp_path / "fake_claude.py"
    fake.write_text(FAKE)
    settings.update(assistant_command=f'"{sys.executable}" "{fake}"', assistant_notice_accepted=True)
    window = make_window(Project.new())
    return window.agent_panel


def wait_until_done(qapp, panel, seconds=90):
    deadline = time.time() + seconds
    while panel.running and time.time() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    assert not panel.running, "the request did not finish"


def ask(qapp, panel, text):
    panel.box.setPlainText(text)
    panel.send()
    wait_until_done(qapp, panel)


def test_the_panel_is_hidden_until_asked_for(make_window):
    window = make_window(Project.new())
    assert window.agent_dock.isHidden()
    window.ask_assistant_action.trigger()
    assert not window.agent_dock.isHidden()


def test_a_request_changes_the_window_project_and_one_undo_takes_all_of_it_back(panel, qapp):
    panel.details_box.setChecked(True)
    ask(qapp, panel, "make this into a minecart")
    names = [m.name for m in panel.window.project.models]
    assert names == ["cart", "wheel"]
    text = panel.log.toPlainText()
    assert "You: make this into a minecart" in text and "Made a minecart." in text
    assert "project.add_shape" in text and "line 1: boom" in text  # the commands it ran and what failed
    assert "$0.05" in panel.status.text()
    assert panel.window.assistant_action.isChecked()  # it turned the connection on itself
    assert panel.undo_button.isEnabled()
    panel.undo_that()
    assert panel.window.project.models == []
    assert not panel.undo_button.isEnabled()


def test_the_closing_words_are_not_shown_twice(panel):
    panel.show(agent.Event("say", "All done."))
    panel.show(agent.Event("done", "All done."))
    assert panel.log.toPlainText().count("All done.") == 1


def test_a_follow_up_continues_the_conversation_and_a_new_one_starts_fresh(panel, qapp):
    ask(qapp, panel, "minecart please")
    assert panel.session_id == "fake-1"
    ask(qapp, panel, "now bigger")
    assert "RESUMED fake-1" in panel.log.toPlainText()
    panel.new_conversation()
    assert panel.session_id is None
    ask(qapp, panel, "again")
    assert panel.log.toPlainText().count("RESUMED") == 1


def test_a_very_long_request_goes_through(panel, qapp):
    long_request = "make a minecart. " + "Please keep the wheels round. " * 1500  # about 45,000 characters
    ask(qapp, panel, long_request)
    assert [m.name for m in panel.window.project.models] == ["cart", "wheel"]
    assert "Made a minecart." in panel.log.toPlainText()


def test_the_assistants_path_starts_with_a_working_meshmaster_command(panel, qapp):
    import os
    assert os.access(panel._shims / "meshmaster", os.X_OK) or sys.platform == "win32"
    assert (panel._shims / "meshmaster.cmd").exists()


def test_the_request_names_what_is_selected(panel, qapp):
    project = panel.window.project
    project.add_shape("box", name="hollow box")
    project.select(project.models)
    panel.window.refresh()
    ask(qapp, panel, "wheels")
    assert "Selected in the window: hollow box" in panel.log.toPlainText()


def test_enter_sends_and_shift_enter_does_not(panel, qapp):
    panel.box.setPlainText("hello")
    QTest.keyClick(panel.box, Qt.Key_Return, Qt.ShiftModifier)
    assert not panel.running and "\n" in panel.box.toPlainText()
    panel.box.setPlainText("hello")
    QTest.keyClick(panel.box, Qt.Key_Return)
    assert panel.running
    wait_until_done(qapp, panel)


def test_stop_ends_a_slow_request(panel, qapp):
    panel.box.setPlainText("slow one")
    panel.send()
    deadline = time.time() + 30
    while "Thinking." not in panel.log.toPlainText() and time.time() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    assert panel.send_button.text() == "Stop"
    panel._send_or_stop()
    wait_until_done(qapp, panel, 20)
    assert "Stopped." in panel.log.toPlainText() and panel.send_button.text() == "Send"


def test_a_program_that_fails_shows_why(panel, qapp):
    ask(qapp, panel, "crash")
    assert "not signed in" in panel.log.toPlainText()
    assert panel.send_button.isEnabled() and not panel.running


def test_an_expired_sign_in_is_said_once_with_what_to_do(panel, qapp):
    ask(qapp, panel, "expired")
    text = panel.log.toPlainText()
    assert text.count("Failed to authenticate") == 1
    assert "run `claude`, type /login" in text


def test_text_that_is_not_a_report_is_shown_not_dropped(panel, qapp):
    ask(qapp, panel, "plain")
    assert "The command line is too long." in panel.log.toPlainText()


def test_without_claude_code_it_says_how_to_get_it(make_window, monkeypatch):
    settings.update(assistant_command="")
    monkeypatch.setattr(agent.shutil, "which", lambda name: None)
    panel = make_window(Project.new()).agent_panel
    panel.box.setPlainText("hi")
    panel.send()
    assert "Claude Code was not found" in panel.log.toPlainText() and not panel.running


def test_the_first_request_asks_before_sending_anything(make_window, monkeypatch, tmp_path):
    settings.update(assistant_command=f"{sys.executable} -c pass", assistant_notice_accepted=False)
    panel = make_window(Project.new()).agent_panel
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.No)
    panel.box.setPlainText("hi")
    panel.send()
    assert not panel.running and not settings.get().assistant_notice_accepted
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    panel.send()
    assert settings.get().assistant_notice_accepted
    panel.close_session()


def test_the_box_takes_typing_while_it_works_but_will_not_send_until_it_is_done(panel, qapp):
    panel.box.setPlainText("slow one")
    panel.send()
    assert panel.box.isEnabled()
    panel.box.setPlainText("next thing")
    panel.send()  # refused: still working
    QTest.keyClick(panel.box, Qt.Key_Return)
    assert panel.box.toPlainText() == "next thing"
    assert panel.log.toPlainText().count("You:") == 1
    panel._send_or_stop()  # Stop
    wait_until_done(qapp, panel, 20)
    assert panel.box.toPlainText() == "next thing"
    panel.send()
    assert panel.running
    panel.stop()
    wait_until_done(qapp, panel, 20)


def test_something_shows_that_it_is_working(panel, qapp):
    assert panel.busy.isHidden()
    panel.box.setPlainText("slow one")
    panel.send()
    assert not panel.busy.isHidden()
    panel.stop()
    wait_until_done(qapp, panel, 20)
    assert panel.busy.isHidden()


def test_the_commands_are_shown_only_when_details_are_on(panel, qapp):
    ask(qapp, panel, "make this into a minecart")
    quiet = panel.log.toPlainText()
    assert "Made a minecart." in quiet and "project.add_shape" not in quiet and "boom" not in quiet
    panel.details_box.setChecked(True)
    loud = panel.log.toPlainText()
    assert "project.add_shape" in loud and "line 1: boom" in loud and "Made a minecart." in loud
    panel.details_box.setChecked(False)
    assert "project.add_shape" not in panel.log.toPlainText()


def test_the_conversation_can_be_saved_with_or_without_details_by_a_checkbox_of_its_own(panel, qapp, tmp_path):
    ask(qapp, panel, "make this into a minecart")
    target = tmp_path / "chat.txt"
    panel.export_conversation(target)
    text = target.read_text(encoding="utf-8")
    assert "You: make this into a minecart" in text and "Made a minecart." in text
    assert "project.add_shape" not in text and "boom" not in text
    panel.include_details_action.setChecked(True)
    panel.export_conversation(target)
    text = target.read_text(encoding="utf-8")
    assert 'project.add_shape("cylinder"' in text and "line 1: boom" in text


def test_the_conversation_can_be_saved_as_markdown_or_html(panel, qapp, tmp_path):
    ask(qapp, panel, "make this into a minecart")
    panel.include_details_action.setChecked(True)
    panel.export_conversation(tmp_path / "chat.md")
    md = (tmp_path / "chat.md").read_text(encoding="utf-8")
    assert "**You:** make this into a minecart" in md and "Made a minecart." in md
    assert "```" in md and "project.add_shape" in md
    panel.export_conversation(tmp_path / "chat.html")
    page = (tmp_path / "chat.html").read_text(encoding="utf-8")
    assert page.lstrip().lower().startswith("<!doctype html>") and "make this into a minecart" in page
    assert "&quot;cart&quot;" in page or "&#x27;cart&#x27;" in page or "cart" in page


def test_a_script_the_assistant_wrote_to_a_file_and_ran_is_in_the_script_export(panel, qapp, tmp_path):
    ask(qapp, panel, "bigscript")
    assert [m.name for m in panel.window.project.models] == ["long", "longer"]
    panel.export_script(tmp_path / "s.py")
    text = (tmp_path / "s.py").read_text(encoding="utf-8")
    assert 'name="long"' in text and 'name="longer"' in text


def test_an_error_marks_the_command_it_belongs_to(panel, tmp_path):
    panel.show(agent.Event("do", "meshmaster session --session window run -c 'a = 1'", ref="a"))
    panel.show(agent.Event("do", "meshmaster session --session window run -c 'b = 2'", ref="b"))
    panel.show(agent.Event("saw", "boom", ref="a"))
    panel.export_script(tmp_path / "s.py")
    text = (tmp_path / "s.py").read_text(encoding="utf-8")
    assert "b = 2" in text and "a = 1" not in text


def test_the_script_has_the_steps_that_worked_and_not_the_failed_or_undone_ones(panel, qapp, tmp_path):
    ask(qapp, panel, "make this into a minecart")
    target = tmp_path / "steps.py"
    panel.export_script(target)
    text = target.read_text(encoding="utf-8")
    assert 'name="cart"' in text and "make this into a minecart" in text
    assert 'name="wheel"' not in text  # the step that failed changed nothing
    panel.undo_that()
    panel.export_script(target)
    assert 'name="cart"' not in target.read_text(encoding="utf-8")


def test_the_model_can_be_chosen_in_the_panel(panel, qapp):
    assert panel.model_box.currentData() == "haiku"  # the fast one is the default
    index = panel.model_box.findData("sonnet")
    panel.model_box.setCurrentIndex(index)
    assert settings.get().assistant_model == "sonnet"
    settings.update(assistant_model="claude-sonnet-4-5")  # a model named in the settings file is kept
    window = panel.window
    other = type(panel)(window)
    assert other.model_box.currentData() == "claude-sonnet-4-5"
    other.close_session()


def test_the_end_shows_how_long_and_how_many_steps(panel):
    panel.show(agent.Event("done", "ok"))
    panel._handle('{"type": "result", "subtype": "success", "result": "x", "total_cost_usd": 0.05, '
                  '"duration_ms": 41500, "num_turns": 7}')
    assert "7 steps" in panel.status.text() and "42 s" in panel.status.text() and "$0.05" in panel.status.text()


def test_the_totals_stay_at_the_bottom_and_add_up_over_the_conversation(panel):
    result = ('{"type": "result", "subtype": "success", "result": "x", "total_cost_usd": 0.05, '
              '"duration_ms": 41500, "num_turns": 7}')
    panel._handle(result)
    panel._handle(result)
    assert "$0.10" in panel.totals.text() and "14 steps" in panel.totals.text()
    panel._show_running(False)
    assert "$0.10" in panel.totals.text()  # not cleared when it finishes
    panel.new_conversation()
    assert panel.totals.text() == ""


def test_the_clock_does_not_overwrite_the_result_once_it_is_in(panel):
    panel._started = 0.0
    panel._show_running(True)
    panel._handle('{"type": "result", "subtype": "success", "result": "x", "total_cost_usd": 0.05, '
                  '"duration_ms": 1000, "num_turns": 2}')
    panel._tick()
    assert "$0.05" in panel.status.text()
    panel._show_running(False)
    assert "$0.05" in panel.status.text()


def test_the_script_has_one_statement_to_a_line(panel, tmp_path):
    panel.show(agent.Event("do", "meshmaster session --session window run -c 'a = 1; b = 2'"))
    panel.export_script(tmp_path / "s.py")
    assert "a = 1\nb = 2\n" in (tmp_path / "s.py").read_text(encoding="utf-8")


# ---- the API backend ------------------------------------------------------------------------------

from types import SimpleNamespace as NS


class _FakeClient:
    def __init__(self, *replies):
        self.replies, self.asked = list(replies), []
        self.messages = self

    def create(self, **kwargs):
        kwargs["messages"] = list(kwargs["messages"])  # as it was when asked, not as it grows later
        self.asked.append(kwargs)
        return self.replies.pop(0)


def _reply(*blocks, stop="tool_use", tokens=(100, 20)):
    return NS(content=list(blocks), stop_reason=stop, usage=NS(input_tokens=tokens[0], output_tokens=tokens[1]))


def _text(words):
    return NS(type="text", text=words)


def _tool(name, id="t1", **given):
    return NS(type="tool_use", id=id, name=name, input=given)


@pytest.fixture
def api_panel(panel, monkeypatch):
    from meshmaster import keystore
    settings.update(assistant_backend="api", assistant_command="/nonexistent/claude", assistant_notice_accepted=True)
    monkeypatch.setattr(keystore, "get_api_key", lambda: "sk-test")
    return panel


def test_through_the_api_a_request_changes_the_window_and_one_undo_takes_it_back(api_panel, qapp):
    panel = api_panel
    client = _FakeClient(
        _reply(_text("Making a block."), _tool("run_script", code="project.add_shape('box', name='block')")),
        _reply(_text("Made a block."), stop="end_turn"))
    panel.client_factory = lambda key: client
    panel.details_box.setChecked(True)
    ask(qapp, panel, "make a block")
    assert [m.name for m in panel.window.project.models] == ["block"]
    text = panel.log.toPlainText()
    assert "You: make a block" in text and "Making a block." in text and "Made a block." in text
    assert "project.add_shape" in text
    assert "240 tokens" in panel.status.text() and "2 steps" in panel.status.text()
    assert "240 tokens" in panel.totals.text()
    assert not panel.window.assistant_action.isChecked()  # no connection to the outside was needed
    panel.undo_that()
    assert panel.window.project.models == []


def test_through_the_api_a_follow_up_continues_and_a_new_conversation_starts_fresh(api_panel, qapp):
    panel = api_panel
    client = _FakeClient(_reply(_text("one"), stop="end_turn"), _reply(_text("two"), stop="end_turn"),
                         _reply(_text("three"), stop="end_turn"))
    panel.client_factory = lambda key: client
    ask(qapp, panel, "first")
    ask(qapp, panel, "second")
    assert len(client.asked[1]["messages"]) == 3
    panel.new_conversation()
    ask(qapp, panel, "third")
    assert len(client.asked[2]["messages"]) == 1


def test_through_the_api_the_model_and_limits_come_from_the_settings(api_panel, qapp):
    panel = api_panel
    settings.update(assistant_model="sonnet", assistant_max_turns=2)
    client = _FakeClient(*[_reply(_tool("describe", id=f"t{i}")) for i in range(5)])
    panel.client_factory = lambda key: client
    ask(qapp, panel, "go")
    assert client.asked[0]["model"] == "claude-sonnet-5-6"
    assert len(client.asked) == 2 and "2 steps" in panel.log.toPlainText()


def test_through_the_api_without_a_key_it_says_what_to_do(api_panel, qapp, monkeypatch):
    from meshmaster import keystore
    monkeypatch.setattr(keystore, "get_api_key", lambda: "")
    api_panel.box.setPlainText("go")
    api_panel.send()
    assert not api_panel.running and "API key" in api_panel.log.toPlainText()
    assert api_panel.box.toPlainText() == "go"


def test_through_the_api_without_the_library_it_says_how_to_get_it(api_panel, qapp):
    def missing(key):
        raise ImportError("no anthropic")

    api_panel.client_factory = missing
    api_panel.box.setPlainText("go")
    api_panel.send()
    assert not api_panel.running and "uv sync --extra api" in api_panel.log.toPlainText()


def test_through_the_api_stop_ends_it_at_the_next_step(api_panel, qapp):
    panel = api_panel
    client = _FakeClient(*[_reply(_tool("describe", id=f"t{i}")) for i in range(50)])
    panel.client_factory = lambda key: client
    panel.box.setPlainText("go")
    panel.send()
    deadline = time.time() + 20
    while not client.asked and time.time() < deadline:
        qapp.processEvents()
        time.sleep(0.005)
    panel._send_or_stop()
    wait_until_done(qapp, panel, 20)
    assert "Stopped" in panel.log.toPlainText() and len(client.asked) < 50


def test_the_notice_for_the_api_says_the_key_is_used(api_panel, monkeypatch):
    settings.update(assistant_notice_accepted=False)
    asked = []
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: asked.append(a[2]) or QMessageBox.No))
    api_panel.client_factory = lambda key: object()  # the notice comes whether or not the `anthropic` package is here
    api_panel.box.setPlainText("go")
    api_panel.send()
    assert asked and "API key" in asked[0]


def test_questions_wait_for_an_answer_typed_in_the_same_box(panel, qapp):
    from meshmaster import agent_panel
    assert panel.suggestions_button.isHidden()
    ask(qapp, panel, "a vague hole")
    assert "1. How big?" in panel.log.toPlainText() and panel.window.project.models == []
    assert panel.awaiting_answers and not panel.suggestions_button.isHidden()
    assert panel.box.placeholderText() == agent_panel.ANSWERING and "answers" in panel.status.text()
    assert not panel.undo_button.isEnabled()
    ask(qapp, panel, "1. 8 mm 2. the top, make the minecart")
    text = panel.log.toPlainText()
    assert "You: 1. 8 mm 2. the top" in text and "RESUMED fake-1" in text  # the answer went to the same conversation
    assert not panel.awaiting_answers and panel.suggestions_button.isHidden()
    assert panel.box.placeholderText() == agent_panel.PLACEHOLDER


def test_use_suggestions_answers_the_questions_in_one_press(panel, qapp):
    ask(qapp, panel, "a vague hole")
    panel.suggestions_button.click()
    wait_until_done(qapp, panel)
    text = panel.log.toPlainText()
    assert "You: Use your suggestions." in text and "RESUMED fake-1" in text
    assert not panel.awaiting_answers


def test_a_new_conversation_stops_waiting_for_answers(panel, qapp):
    ask(qapp, panel, "a vague hole")
    panel.new_conversation()
    assert not panel.awaiting_answers and panel.suggestions_button.isHidden()
    panel.use_suggestions()  # nothing to answer: nothing is sent
    assert not panel.running and "Use your suggestions." not in panel.log.toPlainText()


def test_a_request_that_changed_the_model_is_not_taken_for_questions(panel, qapp):
    panel.window.project.add_shape("box", name="there")
    panel._steps_before = 0
    panel._last_words = "Made it.\n1. Want wheels too?"
    panel._after_request()
    assert not panel.awaiting_answers and panel.undo_button.isEnabled()


def test_through_the_api_questions_wait_for_an_answer_too(api_panel, qapp):
    panel = api_panel
    client = _FakeClient(_reply(_text("Before I start:\n1. How big? 8 mm or 22 mm."), stop="end_turn"),
                         _reply(_text("Made the hole."), stop="end_turn"))
    panel.client_factory = lambda key: client
    ask(qapp, panel, "a hole")
    assert panel.awaiting_answers and not panel.suggestions_button.isHidden()
    panel.use_suggestions()
    wait_until_done(qapp, panel)
    assert client.asked[1]["messages"][-1]["content"] == "Use your suggestions."
    assert not panel.awaiting_answers


def _shown(make_window, qapp, width=1700, height=900):
    window = make_window(Project.new())
    window.resize(width, height)
    window.show()
    qapp.processEvents()
    return window


def _close(window, qapp):
    window.project.dirty = False
    window.close()
    qapp.processEvents()


def test_the_panel_opens_where_it_was_when_the_window_closed(make_window, qapp):
    first = _shown(make_window, qapp)
    first.addDockWidget(Qt.RightDockWidgetArea, first.agent_dock)
    first.show_assistant()
    qapp.processEvents()
    first.resizeDocks([first.agent_dock], [500], Qt.Horizontal)
    qapp.processEvents()
    assert first.agent_dock.width() == 500
    _close(first, qapp)
    settings.reset()  # as a new start of MeshMaster: read from the file

    second = _shown(make_window, qapp)
    assert second.agent_dock.isHidden()  # still closed until asked for
    assert second.toolbar.isVisible()
    second.show_assistant()
    qapp.processEvents()
    assert second.dockWidgetArea(second.agent_dock) == Qt.RightDockWidgetArea
    assert abs(second.agent_dock.width() - 500) < 30


def test_the_place_is_kept_when_the_panel_was_closed_first(make_window, qapp):
    first = _shown(make_window, qapp)
    first.show_assistant()
    first.addDockWidget(Qt.RightDockWidgetArea, first.agent_dock)
    qapp.processEvents()
    first.agent_dock.close()
    _close(first, qapp)
    second = _shown(make_window, qapp)
    _close(second, qapp)  # a window that never opened the panel changes nothing
    third = _shown(make_window, qapp)
    third.show_assistant()
    assert third.dockWidgetArea(third.agent_dock) == Qt.RightDockWidgetArea


def test_a_panel_in_its_own_window_stays_in_its_own_window(make_window, qapp):
    first = _shown(make_window, qapp)
    first.show_assistant()
    first.agent_dock.setFloating(True)
    qapp.processEvents()
    _close(first, qapp)
    second = _shown(make_window, qapp)
    assert second.agent_dock.isHidden()
    second.show_assistant()
    assert second.agent_dock.isFloating()


@pytest.mark.parametrize("place", ["nonsense", "\u00e9\u00e9", "AAAA"])
def test_a_spoiled_place_puts_the_panel_at_the_bottom(make_window, qapp, place):
    settings.update(assistant_place=place)
    window = _shown(make_window, qapp)
    window.show_assistant()
    assert window.dockWidgetArea(window.agent_dock) == Qt.BottomDockWidgetArea
