"""Letting an assistant connect to the project open in the window."""
import threading
import time

import pytest

from meshmaster import __main__ as entry
from meshmaster import session
from meshmaster.project import Project


@pytest.fixture
def window(make_window, qapp):
    window = make_window(Project.new())
    window.assistant_action.setChecked(True)  # the menu item: off until the person turns it on
    return window


def ask(qapp, window, op, **fields):
    """Send a request from another thread, as an assistant would, while the window keeps handling events."""
    info = window.assistant.server.info
    reply = []
    thread = threading.Thread(target=lambda: reply.append(session.request(info, op, **fields)))
    thread.start()
    deadline = time.time() + 60
    while thread.is_alive() and time.time() < deadline:
        qapp.processEvents()
        time.sleep(0.005)
    assert reply, "no reply"
    return reply[0]


def test_off_until_the_person_turns_it_on(make_window):
    window = make_window(Project.new())
    assert not window.assistant_action.isChecked()
    assert window.assistant.server is None
    assert window.assistant.label.isHidden()
    with pytest.raises(session.SessionError):
        session.find_session()


def test_turning_it_on_and_off(window):
    assert session.find_session("window")["kind"] == "window"
    assert not window.assistant.label.isHidden()
    assert "ready" in window.assistant.label.text()
    window.assistant_action.setChecked(False)
    assert window.assistant.server is None
    assert window.assistant.label.isHidden()
    with pytest.raises(session.SessionError):
        session.find_session()


def test_run_changes_the_project_in_the_window_and_one_undo_takes_it_back(window, qapp):
    reply = ask(qapp, window, "run", code='project.add_shape("box", name="b")\nproject.add_shape("cone")')
    assert reply["ok"], reply
    assert [m.name for m in window.project.models][0] == "b" and len(window.project.models) == 2
    assert window.empty_view.isHidden()  # the window drew it
    window.project.undo()
    assert window.project.models == []


def test_the_label_shows_when_an_assistant_is_connected(window, qapp):
    ask(qapp, window, "describe")
    qapp.processEvents()
    assert "connected" in window.assistant.label.text()


def test_render_describe_work_in_the_window_process(window, qapp, tmp_path):
    ask(qapp, window, "run", code='project.add_shape("box")')
    target = tmp_path / "look.png"
    assert ask(qapp, window, "render", path=str(target), size=[160, 120])["ok"]
    assert target.read_bytes()[:4] == b"\x89PNG"
    assert ask(qapp, window, "describe")["describe"]["models"]


def test_new_and_open_replace_the_window_project(window, qapp, tmp_path):
    other = Project.new()
    other.add_shape("cone", name="cone")
    target = tmp_path / "other.meshmaster"
    other.save(target)
    assert ask(qapp, window, "open", path=str(target))["ok"]
    assert [m.name for m in window.project.models] == ["cone"]
    assert window.assistant.host.project is window.project
    assert window.windowTitle().startswith("other") or "other" in window.windowTitle()
    ask(qapp, window, "run", code='project.add_shape("box")')
    assert not ask(qapp, window, "new")["ok"]  # unsaved changes are protected
    assert ask(qapp, window, "new", force=True)["ok"]
    assert window.project.models == []


def test_save_names_the_window_project(window, qapp, tmp_path):
    ask(qapp, window, "run", code='project.add_shape("box")')
    target = tmp_path / "saved.meshmaster"
    assert ask(qapp, window, "save", path=str(target))["ok"]
    assert window._path == str(target)
    assert not window.project.dirty


def test_stop_is_not_for_a_window(window, qapp):
    reply = ask(qapp, window, "stop")
    assert not reply["ok"] and "window" in reply["error"]
    assert window.assistant.server is not None


def test_closing_the_window_ends_the_session(make_window, qapp):
    window = make_window(Project.new())
    window.assistant_action.setChecked(True)
    window.close()
    with pytest.raises(session.SessionError):
        session.find_session()


def test_the_command_line_can_turn_it_on(qapp, monkeypatch):
    window = entry.create_window(["--assistant"])
    try:
        assert window.assistant_action.isChecked()
        assert session.find_session("window")
    finally:
        window.project.dirty = False
        window.close()
