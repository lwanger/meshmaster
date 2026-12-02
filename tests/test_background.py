"""A script runs off the interface thread, so a Stop button can end it (ticket 48)."""
import threading

import pytest
from PySide6.QtCore import QTimer

from meshmaster import background, sandbox
from meshmaster.project import Project


def test_a_function_runs_on_another_thread_and_its_value_comes_back(qapp):
    seen = []
    value = background.run(None, lambda: seen.append(threading.get_ident()) or 42)
    assert value == 42 and seen[0] != threading.get_ident()


def test_an_error_in_the_function_is_raised_here(qapp):
    def fail():
        raise KeyError("nope")

    with pytest.raises(KeyError):
        background.run(None, fail)


def test_stop_ends_a_script_that_never_ends_and_changes_nothing(qapp):
    project = Project.new()
    project.add_shape("box", name="before")
    QTimer.singleShot(300, background.stop)
    with pytest.raises(sandbox.ScriptCancelled, match="stopped"):
        background.run(None, lambda: project.run_source("project.add_shape('sphere')\nwhile True:\n    pass\n"))
    assert [m.name for m in project.models] == ["before"]
    project.run_source("project.add_shape('cone')")  # the next run is not affected
    assert len(project.models) == 2


def test_stop_cannot_be_swallowed_by_the_script(qapp):
    project = Project.new()
    QTimer.singleShot(300, background.stop)
    source = "while True:\n    try:\n        pass\n    except:\n        pass\n"
    with pytest.raises(sandbox.ScriptCancelled):
        background.run(None, lambda: project.run_source(source))


def test_the_window_hears_of_the_changes_on_its_own_thread_once_the_script_is_done(qapp):
    project = Project.new()
    heard = []
    project.subscribe(lambda what: heard.append((threading.get_ident(), set(what))))
    background.run(None, lambda: project.run_source("project.add_shape('box')\nproject.add_shape('cone')"),
                   project=project)
    assert heard and all(thread == threading.get_ident() for thread, _ in heard)
    assert any("content" in what for _, what in heard)


def test_a_stop_asked_for_with_nothing_running_does_nothing(qapp):
    background.stop()
    project = Project.new()
    background.run(None, lambda: project.run_source("project.add_shape('box')"))
    assert len(project.models) == 1


def test_deferring_collects_notifications_and_sends_them_at_the_end():
    project = Project.new()
    heard = []
    project.subscribe(lambda what: heard.append(set(what)))
    with project.deferring():
        project.add_shape("box")
        project.add_shape("cone")
        assert heard == []
    assert len(heard) == 1 and "content" in heard[0]


def test_stop_also_ends_a_long_array_between_copies(qapp):
    import time
    project = Project.new()
    project.add_shape("box", size=(1, 1, 1), name="seed")
    QTimer.singleShot(500, background.stop)
    started = time.monotonic()
    with pytest.raises(sandbox.ScriptCancelled):
        background.run(None, lambda: project.run_source("project.array(count=(12, 12, 12))"), project)
    assert time.monotonic() - started < 2.5  # not the several seconds the whole array takes
    assert [m.name for m in project.models] == ["seed"]


def test_the_time_limit_also_ends_a_long_array_between_copies(monkeypatch):
    monkeypatch.setattr(sandbox.limits, "seconds", 0.4)
    project = Project.new()
    project.add_shape("box", size=(1, 1, 1))
    with pytest.raises(sandbox.ScriptTooLong):
        project.run_source("project.array(count=(12, 12, 12))")
    assert len(project.models) == 1


def test_a_checkpoint_outside_a_run_does_nothing():
    sandbox.stop.set()
    sandbox.checkpoint()  # no script is running: nothing to stop
    sandbox.stop.clear()
