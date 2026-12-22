"""Scripts run in a locked-down subset of Python: they can drive `project`, and nothing else."""
import threading
import time

import pytest

from meshmaster import booleans, sandbox, settings
from meshmaster.project import Project


@pytest.fixture
def project():
    return Project.new()


def rejected(project, source, match=None):
    with pytest.raises(sandbox.ScriptRejected, match=match) as caught:
        project.run_source(source)
    return caught.value


def test_ordinary_scripts_still_run(project):
    project.run_source(
        "import_free = 3\n"
        "for i in range(import_free):\n"
        "    project.add_shape('box', size=(10 + i, 10, 10))\n"
        "total = sum(m.volume for m in project.models)\n"
        "print(len(project.models), round(total), math.sqrt(16), max(1, 2), sorted([3, 1]))\n"
        "try:\n"
        "    project.add_shape('nonsense')\n"
        "except ValueError as error:\n"
        "    print('refused:', error)\n")

    assert len(project.models) == 3
    assert "3 " in project.last_output and "refused" in project.last_output and "4.0" in project.last_output


def test_the_example_scripts_run(project):
    from pathlib import Path
    folder = Path(__file__).resolve().parent.parent / "examples" / "scripts"
    for path in sorted(folder.glob("*.py")):
        fresh = Project.new()
        fresh.run_source(path.read_text())


@pytest.mark.parametrize("source", [
    "import os",
    "import os.path as p",
    "from os import system",
    "__import__('os').system('echo hi')",
    "x = __import__",
])
def test_imports_are_refused(project, source):
    rejected(project, source)


@pytest.mark.parametrize("source", [
    "project.__class__",
    "project.__dict__",
    "project.run_source.__globals__",
    "print(().__class__.__bases__[0].__subclasses__())",
    "x = (lambda: 0).__globals__",
    "project.add_shape.__func__",
    "(1).__class__.__mro__",
    "object.__subclasses__",
    "__builtins__",
    "__builtins__['open']",
    "__name__",
])
def test_underscore_names_and_attributes_are_refused(project, source):
    rejected(project, source, "underscore|not allowed|not available")


@pytest.mark.parametrize("name", ["open", "exec", "eval", "compile", "getattr", "setattr", "delattr", "globals",
                                  "locals", "vars", "dir", "type", "object", "input", "breakpoint", "exit",
                                  "memoryview", "help"])
def test_dangerous_builtins_are_not_there(project, name):
    rejected(project, f"x = {name}", "not available")


@pytest.mark.parametrize("source", [
    "'{0.__class__}'.format(project)",
    "'{}'.format_map({})",
    "g = (i for i in [1])\ng.gi_frame",
    "g = (i for i in [1])\ng.gi_frame.f_back.f_globals",
    "try:\n    1/0\nexcept Exception as e:\n    e.__traceback__",
    "project.models[0].mesh.vertices.tofile('/tmp/x')",
    "project.add_shape('box').mesh.vertices.dump('/tmp/x')",
    "project.add_shape('box').mesh.export('/tmp/x.stl')",
    "project.add_shape('box').mesh.vertices.ctypes",
    "class A: pass",
    "async def f(): pass",
])
def test_other_ways_out_are_refused(project, source):
    rejected(project, source)


def test_the_project_given_to_a_script_is_not_the_raw_project(project):
    project.run_source("project.add_shape('box')")
    assert len(project.models) == 1
    for name in ("run_source", "run_line", "new", "open", "namespace", "subscribe"):
        rejected(project, f"project.{name}", "not available")


def test_calls_a_script_may_use_are_the_documented_ones(project):
    project.run_source("print(project.describe()['unit'])")


def test_files_are_refused_unless_the_script_has_a_folder(project, tmp_path):
    project.add_shape("box")
    with pytest.raises(ValueError, match="folder"):
        project.run_source(f"project.save({str(tmp_path / 'a.meshmaster')!r})")
    assert not (tmp_path / "a.meshmaster").exists()


def test_files_are_allowed_inside_the_scripts_folder_only(project, tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    project.script_folder = work
    project.add_shape("box")

    project.run_source("project.save('a.meshmaster')\nproject.export_stl('b.stl')")
    assert (work / "a.meshmaster").exists() and (work / "b.stl").exists()

    for bad in (str(tmp_path / "outside.meshmaster"), "../outside.meshmaster", "sub/../../outside.stl"):
        with pytest.raises(ValueError, match="folder"):
            project.run_source(f"project.save({bad!r})")
    assert not (tmp_path / "outside.meshmaster").exists()


def test_a_symlink_cannot_lead_out_of_the_folder(project, tmp_path):
    work, elsewhere = tmp_path / "work", tmp_path / "elsewhere"
    work.mkdir()
    elsewhere.mkdir()
    (work / "link").symlink_to(elsewhere, target_is_directory=True)
    project.script_folder = work
    project.add_shape("box")

    with pytest.raises(ValueError, match="folder"):
        project.run_source("project.save('link/a.meshmaster')")
    assert not (elsewhere / "a.meshmaster").exists()


def test_a_rejected_script_changes_nothing_and_says_which_line(project):
    with pytest.raises(sandbox.ScriptRejected) as caught:
        project.run_source("project.add_shape('box')\nimport os\n")

    assert len(project.models) == 0  # nothing ran: the whole script is checked first
    assert "line 2" in str(caught.value)
    assert caught.value.line == 2


def test_run_line_is_locked_down_too_and_keeps_its_variables(project):
    project.run_line("n = 2")
    assert project.run_line("n + 1") == "3"
    with pytest.raises(sandbox.ScriptRejected):
        project.run_line("import os")
    with pytest.raises(sandbox.ScriptRejected):
        project.run_line("project.__class__")


def test_stored_scripts_run_locked_down_too(project):
    project.add_script("evil", "import os")
    with pytest.raises(sandbox.ScriptRejected):
        project.run_script("evil")


def test_import_script_from_a_file_outside_the_folder_is_refused(project, tmp_path):
    other = tmp_path / "x.py"
    other.write_text("project.add_shape('box')")
    with pytest.raises(ValueError, match="folder"):
        project.run_source(f"project.import_script({str(other)!r})")


def test_a_rejected_script_does_not_leave_the_project_running(project):
    rejected(project, "import os")
    project.run_source("project.add_shape('box')")  # still usable afterwards
    assert len(project.models) == 1


def test_a_script_run_from_the_command_line_may_use_files_in_the_current_folder(tmp_path, monkeypatch):
    from meshmaster import batch
    monkeypatch.chdir(tmp_path)
    (tmp_path / "work.py").write_text("project.add_shape('box')\nproject.save('out.meshmaster')\n")

    batch.run_files(["work.py"])

    assert (tmp_path / "out.meshmaster").exists()


def test_a_script_run_from_the_command_line_cannot_write_elsewhere(tmp_path, monkeypatch):
    from meshmaster import batch
    monkeypatch.chdir(tmp_path)
    (tmp_path / "work.py").write_text("project.add_shape('box')\nproject.save('../escape.meshmaster')\n")

    with pytest.raises(batch.ScriptFailed, match="folder"):
        batch.run_files(["work.py"])
    assert not (tmp_path.parent / "escape.meshmaster").exists()


def test_a_script_with_forbidden_code_fails_the_command_line_with_its_line(tmp_path):
    from meshmaster import batch
    (tmp_path / "bad.py").write_text("project.add_shape('box')\nimport os\n")

    with pytest.raises(batch.ScriptFailed, match="line 2") as caught:
        batch.run_files([str(tmp_path / "bad.py")])
    assert caught.value.line == 2


def test_the_windows_project_gets_the_folder_of_its_file(make_window, tmp_path):
    window = make_window(Project.new())
    window.project.add_shape("box")
    window.save_project_to(str(tmp_path / "a.meshmaster"))

    assert window.project.script_folder == tmp_path.resolve()
    window.new_project()
    assert window.project.script_folder is None


def test_what_a_script_reads_from_project_is_a_copy_it_cannot_use_to_damage_the_project(project):
    project.add_shape("box")
    project.add_script("keep", "pass")

    project.run_source("project.models.clear()\nproject.scripts.clear()\nproject.models.append(1)")

    assert len(project.models) == 1 and project.models[0].name == "Box 1"
    assert list(project.scripts) == ["keep"]
    project.describe()  # still works


def test_reading_the_project_still_works_in_every_way_scripts_use(project):
    project.run_source(
        "project.add_shape('box')\n"
        "project.add_script('s', 'pass')\n"
        "print(len(project.models), project.models[-1].name, [m.name for m in project.models],\n"
        "      's' in project.scripts, project.unit)\n")
    assert "1 Box 1 ['Box 1'] True" in project.last_output


def test_a_font_file_outside_the_scripts_folder_is_refused(project, tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    project.script_folder = work
    for font in (str(tmp_path / "x.ttf"), "/etc/hostname", "../x.otf"):
        with pytest.raises(ValueError, match="folder"):
            project.run_source(f"project.add_text('A', font={font!r})")


def test_bundled_font_names_still_work_in_scripts(project):
    project.run_source("project.add_text('A', font='Lora Bold', size=5, depth=1)")
    assert len(project.models) == 1


def test_a_font_file_in_the_bundled_fonts_folder_may_be_used_by_path(project):
    from meshmaster import fonts
    path = str(fonts.FOLDER / "Lora-Regular.ttf") if (fonts.FOLDER / "Lora-Regular.ttf").exists() else str(
        next(fonts.FOLDER.glob("*.ttf")))

    project.run_source(f"project.add_text('A', font={path!r}, size=5, depth=1)")

    assert len(project.models) == 1


def test_a_path_that_climbs_out_of_the_bundled_fonts_folder_is_still_refused(project, tmp_path):
    from meshmaster import fonts
    project.script_folder = tmp_path
    sneaky = str(fonts.FOLDER / ".." / ".." / "project.py")

    with pytest.raises(ValueError, match="folder"):
        project.run_source(f"project.add_text('A', font={sneaky!r})")


# ---- ticket 48: a script that runs too long or asks for too much is stopped --------------------------------

@pytest.fixture
def quick_limit(monkeypatch):
    monkeypatch.setattr(sandbox.limits, "seconds", 0.3)


def test_a_script_that_never_ends_is_stopped_and_changes_nothing(project, quick_limit):
    project.add_shape("box", name="before")
    with pytest.raises(sandbox.ScriptTooLong, match="0.3 seconds"):
        project.run_source("project.add_shape('sphere')\nwhile True:\n    pass\n")
    assert [m.name for m in project.models] == ["before"]  # the run changed nothing


def test_a_script_cannot_swallow_the_stop(project, quick_limit):
    source = ("try:\n"
              "    while True:\n"
              "        pass\n"
              "except Exception:\n"
              "    pass\n"
              "while True:\n"
              "    try:\n"
              "        pass\n"
              "    except:\n"
              "        pass\n")
    with pytest.raises(sandbox.ScriptTooLong):
        project.run_source(source)


def test_the_limit_names_the_line_it_was_on(project, quick_limit):
    from meshmaster.project import error_line
    with pytest.raises(sandbox.ScriptTooLong) as caught:
        project.run_source("x = 1\nwhile True:\n    x = x + 1\n")
    assert error_line(caught.value) in (2, 3)


def test_a_quick_script_is_not_affected_and_the_next_run_works(project, quick_limit):
    with pytest.raises(sandbox.ScriptTooLong):
        project.run_source("while True:\n    pass\n")
    project.run_source("project.add_shape('box')")
    assert len(project.models) == 1


def test_the_stop_also_covers_one_line_runs(project, quick_limit):
    with pytest.raises(sandbox.ScriptTooLong):
        project.run_line("[i for i in range(10**12)]")


def test_the_limit_can_be_turned_off_with_zero(project, monkeypatch):
    monkeypatch.setattr(sandbox.limits, "seconds", 0)
    project.run_source("total = 0\nfor i in range(200000):\n    total = total + i\n")


def test_an_array_of_a_huge_number_of_copies_is_refused(project):
    project.add_shape("box")
    with pytest.raises(ValueError, match="copies"):
        project.run_source("project.array(count=(100, 100, 100))")
    with pytest.raises(ValueError, match="copies"):
        project.run_source("project.array_around(count=100000)")
    assert len(project.models) == 1


def test_a_modest_array_is_still_fine(project):
    project.add_shape("box", size=(5, 5, 5))
    project.run_source("project.array(count=(4, 4, 2), gap=1)")
    assert len(project.models) == 32


def test_enormous_text_is_refused(project):
    with pytest.raises(ValueError, match="characters"):
        project.run_source("project.add_text('x' * 100000)")


# ---- ticket 63: the time limit and Stop also end a Boolean that is still working -----------------------------

@pytest.fixture
def helper():
    """The helper process, already started, so that starting it does not use up a short limit."""
    project = Project.new()
    project.run_source("project.boolean('union', on=[project.add_shape('box'), project.add_shape('sphere')])")
    yield booleans
    booleans.stop_helper()


def test_a_boolean_that_takes_too_long_is_ended_and_changes_nothing(project, helper, monkeypatch):
    source = "project.boolean('union', on=[project.add_shape('box'), project.add_shape('sphere')])"
    monkeypatch.setattr(sandbox.limits, "seconds", 0.4)
    slow_down(monkeypatch)
    start = time.monotonic()
    with pytest.raises(sandbox.ScriptTooLong, match="joining 2 models"):
        project.run_source(source)
    assert time.monotonic() - start < 10
    assert project.models == [] and booleans._helper is None


def slow_down(monkeypatch):
    """Make the helper look busy: its answer is not seen."""
    helper = booleans._helper
    monkeypatch.setattr(booleans, "_helper", (helper[0], Busy(helper[1])))


class Busy:
    def __init__(self, connection):
        self.connection = connection

    def send(self, message):
        self.connection.send(message)

    def poll(self, seconds):
        time.sleep(seconds)
        return False

    def close(self):
        self.connection.close()


def test_stop_ends_a_boolean_too(project, helper, monkeypatch):
    slow_down(monkeypatch)
    threading.Timer(0.3, sandbox.stop.set).start()
    with pytest.raises(sandbox.ScriptCancelled):
        project.run_source("project.boolean('union', on=[project.add_shape('box'), project.add_shape('sphere')])")
    assert project.models == []


def test_the_helper_is_used_again_and_gives_the_same_result(project, helper):
    process = booleans._helper[0]
    project.run_source("project.boolean('difference', on=[project.add_shape('box'), project.add_shape('sphere')])")
    assert booleans._helper[0] is process
    plain = Project.new()
    plain.boolean("difference", on=[plain.add_shape("box"), plain.add_shape("sphere")])
    assert project.models[0].volume == pytest.approx(plain.models[0].volume)


def test_a_boolean_outside_a_script_uses_no_helper(project, monkeypatch):
    monkeypatch.setattr("meshmaster.project.combine_stoppable", None)
    project.boolean("union", on=[project.add_shape("box"), project.add_shape("sphere")])
    assert len(project.models) == 1


def test_a_refused_boolean_in_a_script_gives_its_reason(project, helper):
    source = ("a = project.add_shape('box')\nb = project.add_shape('box')\nproject.translate(x=50, on=b)\n"
              "project.boolean('intersection', on=[a, b])")
    with pytest.raises(ValueError, match="overlap"):
        project.run_source(source)


def test_runs_without_a_window_use_the_limit_in_the_settings(monkeypatch):
    monkeypatch.setattr(sandbox.limits, "seconds", 30.0)
    settings.update(script_time_limit=7.0)
    from meshmaster import session
    host = session.HeadlessHost(Project.new())
    session.handle(host, {"op": "run", "code": "x = 1"})
    assert sandbox.limits.seconds == 7.0
