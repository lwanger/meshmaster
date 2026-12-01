"""A live session: a project kept open that an assistant drives over a local socket."""
import json
import os
import stat
import sys
import threading

import pytest

from meshmaster import session, session_cli
from meshmaster.project import Project


@pytest.fixture
def server():
    host = session.HeadlessHost(Project.new())
    running = session.SessionServer(host).start()
    yield running
    running.stop()


def ask(running, op, **fields):
    return session.request(running.info, op, **fields)


def test_ping(server):
    reply = ask(server, "ping")
    assert reply["ok"] and reply["kind"] == "headless"


def test_a_wrong_token_is_refused(server):
    reply = session.request({**server.info, "token": "nope"}, "describe")
    assert not reply["ok"] and "token" in reply["error"]
    assert server.host.project.models == []


def test_run_makes_a_model_and_one_undo_takes_it_back(server):
    reply = ask(server, "run", code='project.add_shape("box", name="b")\nproject.add_shape("sphere", name="s")')
    assert reply["ok"]
    assert [m.name for m in server.host.project.models] == ["b", "s"]
    assert ask(server, "undo")["ok"]
    assert server.host.project.models == []
    assert ask(server, "redo")["ok"]
    assert len(server.host.project.models) == 2


def test_run_gives_back_what_the_script_printed(server):
    reply = ask(server, "run", code='project.add_shape("box")\nprint(len(project.models), "model")')
    assert reply["output"] == "1 model\n"


def test_a_failing_run_changes_nothing_and_names_the_line(server):
    reply = ask(server, "run", code='project.add_shape("box")\nproject.add_shape("blob")')
    assert not reply["ok"]
    assert reply["line"] == 2 and "line 2" in reply["error"]
    assert server.host.project.models == []


def test_a_script_the_sandbox_refuses_is_refused_with_its_line(server):
    reply = ask(server, "run", code="x = 1\nimport os")
    assert not reply["ok"] and reply["line"] == 2
    assert "import" in reply["error"]


def test_eval_gives_the_value_as_text_and_keeps_variables(server):
    assert ask(server, "eval", code="count = 2 + 3")["value"] is None
    assert ask(server, "eval", code="count * 2")["value"] == "10"


def test_describe_is_plain_data(server):
    ask(server, "run", code='project.add_shape("box", name="b")')
    info = ask(server, "describe")["describe"]
    assert [m["name"] for m in info["models"]] == ["b"]
    json.dumps(info)


def test_render_writes_a_picture(server, tmp_path):
    ask(server, "run", code='project.add_shape("box")')
    target = tmp_path / "look.png"
    reply = ask(server, "render", path=str(target), view="front", size=[200, 150])
    assert reply["ok"], reply
    assert target.read_bytes()[:4] == b"\x89PNG"


def test_a_render_with_nothing_to_draw_says_so(server, tmp_path):
    reply = ask(server, "render", path=str(tmp_path / "x.png"))
    assert not reply["ok"] and reply["error"]


def test_save_then_open(server, tmp_path):
    ask(server, "run", code='project.add_shape("box", name="keep")')
    target = str(tmp_path / "kept.meshmaster")
    assert ask(server, "save", path=target)["ok"]
    assert ask(server, "new")["ok"]  # saved, so nothing is lost
    assert server.host.project.models == []
    assert ask(server, "open", path=target)["ok"]
    assert [m.name for m in server.host.project.models] == ["keep"]


def test_save_writes_an_stl_too(server, tmp_path):
    ask(server, "run", code='project.add_shape("box")')
    target = tmp_path / "out.stl"
    assert ask(server, "save", path=str(target))["ok"] and target.stat().st_size > 84


def test_new_and_open_refuse_to_throw_away_unsaved_work(server, tmp_path):
    ask(server, "run", code='project.add_shape("box", name="keep")')
    target = str(tmp_path / "kept.meshmaster")
    for op, fields in (("new", {}), ("open", {"path": target})):
        reply = ask(server, op, **fields)
        assert not reply["ok"] and "unsaved" in reply["error"]
    assert [m.name for m in server.host.project.models] == ["keep"]
    assert ask(server, "new", force=True)["ok"]
    assert server.host.project.models == []


def test_open_a_saved_project(server, tmp_path):
    other = Project.new()
    other.add_shape("cone", name="cone")
    target = tmp_path / "other.meshmaster"
    other.save(target)
    assert ask(server, "open", path=str(target))["ok"]
    assert [m.name for m in server.host.project.models] == ["cone"]
    assert server.host.project.script_folder == tmp_path


def test_open_a_missing_file_says_why(server, tmp_path):
    reply = ask(server, "open", path=str(tmp_path / "missing.meshmaster"))
    assert not reply["ok"] and reply["error"]


def test_an_unknown_op_is_an_error_not_a_crash(server):
    assert not ask(server, "dance")["ok"]
    assert ask(server, "ping")["ok"]


def test_garbage_does_not_stop_the_server(server):
    import socket
    with socket.create_connection(("127.0.0.1", server.info["port"]), timeout=5) as sock:
        sock.sendall(b"this is not json\n")
        assert json.loads(sock.makefile().readline())["ok"] is False
    assert ask(server, "ping")["ok"]


def test_activity_is_reported(server):
    seen = []
    server.on_activity = seen.append
    ask(server, "describe")
    assert seen == ["describe"]


def test_the_session_file_is_written_private_and_removed(tmp_path):
    host = session.HeadlessHost(Project.new())
    running = session.SessionServer(host).start()
    path = session.sessions_folder() / f"{os.getpid()}-{running.info['port']}.json"
    assert path.exists()
    assert json.loads(path.read_text())["port"] == running.info["port"]
    if sys.platform != "win32":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    running.stop()
    assert not path.exists()


def test_find_session_with_none_running():
    with pytest.raises(session.SessionError, match="no MeshMaster session"):
        session.find_session()


def test_find_session_finds_the_one_running(server):
    assert session.find_session()["port"] == server.info["port"]


def test_a_stale_session_file_is_ignored_and_cleaned_up(server):
    stale = session.sessions_folder() / "99999999.json"
    stale.write_text(json.dumps({"pid": 99999999, "port": 1, "token": "x", "kind": "headless", "file": None}))
    assert session.find_session()["port"] == server.info["port"]
    assert not stale.exists()


def test_two_sessions_need_choosing(server):
    other = session.SessionServer(session.HeadlessHost(Project.new()), name="second").start()
    try:
        with pytest.raises(session.SessionError, match="more than one"):
            session.find_session()
        assert session.find_session("second")["port"] == other.info["port"]
    finally:
        other.stop()


# ---- the command line: meshmaster session ... -------------------------------------------

def run_cli(capsys, *args):
    code = session_cli.main(list(args))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_cli_run_code_and_a_file(server, capsys, tmp_path):
    code, out, _ = run_cli(capsys, "run", "-c", 'project.add_shape("box")\nprint("made")')
    assert code == 0 and out == "made\n"
    script = tmp_path / "more.py"
    script.write_text('project.add_shape("sphere")')
    assert run_cli(capsys, "run", str(script))[0] == 0
    assert len(server.host.project.models) == 2


def test_cli_run_failure_is_exit_1_with_the_reason_on_stderr(server, capsys):
    code, out, err = run_cli(capsys, "run", "-c", 'project.add_shape("blob")')
    assert code == 1 and "line 1" in err and out == ""


def test_cli_eval_describe_undo(server, capsys):
    run_cli(capsys, "run", "-c", 'project.add_shape("box", name="b")')
    assert run_cli(capsys, "eval", "len(project.models)")[1] == "1\n"
    code, out, _ = run_cli(capsys, "describe")
    assert code == 0 and json.loads(out)["models"][0]["name"] == "b"
    assert run_cli(capsys, "undo")[0] == 0
    assert server.host.project.models == []


def test_cli_render(server, capsys, tmp_path):
    run_cli(capsys, "run", "-c", 'project.add_shape("box")')
    target = tmp_path / "pic.png"
    code, out, _ = run_cli(capsys, "render", str(target), "--view", "top", "--size", "160x120")
    assert code == 0 and target.exists() and str(target) in out


def test_cli_list(server, capsys):
    code, out, _ = run_cli(capsys, "list")
    assert code == 0 and str(os.getpid()) in out and "headless" in out


def test_cli_with_no_session_says_how_to_start_one(capsys):
    code, _, err = run_cli(capsys, "describe")
    assert code == 1 and "meshmaster session serve" in err


def test_cli_serve_runs_until_stopped(capsys, tmp_path):
    result = []
    thread = threading.Thread(target=lambda: result.append(session_cli.main(["serve"])))
    thread.start()
    for _ in range(100):
        try:
            session.find_session()
            break
        except session.SessionError:
            threading.Event().wait(0.1)
    assert run_cli(capsys, "run", "-c", 'project.add_shape("box")')[0] == 0
    assert run_cli(capsys, "stop")[0] == 0
    thread.join(10)
    assert not thread.is_alive() and result == [0]


def test_cli_help_lists_the_script_calls_and_searches_them(capsys):
    code, out, _ = run_cli(capsys, "help")
    assert code == 0 and "project.add_shape" in out
    code, out, _ = run_cli(capsys, "help", "fillet")
    assert code == 0 and "Args" in out
