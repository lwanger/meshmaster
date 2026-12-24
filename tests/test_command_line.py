import os
import subprocess
import sys

import pytest

from meshmaster import __main__ as entry
from meshmaster import batch


def meshmaster(*args, cwd=None):
    return subprocess.run([sys.executable, "-m", "meshmaster", *args], capture_output=True, text=True,
                          cwd=cwd, timeout=120, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})


@pytest.fixture
def box_script(tmp_path):
    path = tmp_path / "box.py"
    path.write_text("project.add_shape('box')\nprint('made a box')\n")
    return path


def test_quit_runs_a_script_and_saves_a_project(tmp_path, box_script):
    out = tmp_path / "out.meshmaster"

    result = meshmaster("--run", str(box_script), "--save", str(out), "--quit")

    assert result.returncode == 0, result.stderr
    assert "made a box" in result.stdout
    from meshmaster.project import Project
    assert [m.name for m in Project.open(out).models] == ["Box 1"]


def test_save_by_extension_writes_an_stl(tmp_path, box_script):
    out = tmp_path / "out.stl"

    result = meshmaster("--run", str(box_script), "--save", str(out), "--quit")

    assert result.returncode == 0, result.stderr
    assert out.stat().st_size > 84


def test_scripts_run_in_order_each_as_one_undo_step(tmp_path, box_script):
    second = tmp_path / "second.py"
    second.write_text("project.add_shape('sphere')\n")
    project = batch.run_files([str(box_script), str(second)])

    assert [m.name for m in project.models] == ["Box 1", "Sphere 1"]
    project.undo()
    assert [m.name for m in project.models] == ["Box 1"]


def test_a_failing_script_reports_its_line_and_saves_nothing(tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text("project.add_shape('box')\n\nproject.add_shape('nonsense')\n")
    out = tmp_path / "out.meshmaster"

    result = meshmaster("--run", str(bad), "--save", str(out), "--quit")

    assert result.returncode == 1
    assert "bad.py" in result.stderr and "line 3" in result.stderr
    assert not out.exists()


def test_a_missing_script_file_is_an_error(tmp_path):
    result = meshmaster("--run", str(tmp_path / "nope.py"), "--quit")

    assert result.returncode == 1
    assert "nope.py" in result.stderr


def test_quit_never_loads_the_viewport(tmp_path, box_script):
    code = ("import sys\nimport meshmaster.__main__ as m\n"
            f"m.main(['meshmaster','--run',{str(box_script)!r},'--quit'])\n"
            "print(sorted(x for x in ('pyvistaqt','meshmaster.viewport','meshmaster.app') "
            "if x in sys.modules))")
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)

    assert result.stdout.strip().endswith("[]"), result.stdout + result.stderr


def test_run_stored_runs_a_script_kept_in_the_project(tmp_path):
    from meshmaster.project import Project
    project = Project.new()
    project.add_script("Make box", "project.add_shape('box')\n")
    path = tmp_path / "in.meshmaster"
    project.save(path)
    out = tmp_path / "out.stl"

    result = meshmaster(str(path), "--run-stored", "Make box", "--save", str(out), "--quit")

    assert result.returncode == 0, result.stderr
    assert out.exists()


def test_run_stored_with_an_unknown_name_is_an_error(tmp_path):
    result = meshmaster("--run-stored", "Nope", "--quit")

    assert result.returncode == 1
    assert "Nope" in result.stderr


def test_quit_needs_something_to_do():
    assert entry.build_parser().parse_args(["--run", "a.py", "--quit"]).quit is True


def test_window_mode_runs_the_scripts_after_opening(qapp, tmp_path, box_script):
    window = entry.create_window(["--run", str(box_script)])

    assert [m.name for m in window.project.models] == ["Box 1"]


@pytest.mark.parametrize("name", ["scripted", "scripted.txt"])
def test_a_save_file_we_cannot_write_fails_before_any_script_runs(tmp_path, box_script, name):
    result = meshmaster("--run", str(box_script), "--save", str(tmp_path / name), "--quit")

    assert result.returncode == 2
    assert ".meshmaster, .stl, .3mf or .glb" in result.stderr
    assert "made a box" not in result.stdout


def test_save_can_be_given_more_than_once(tmp_path, box_script):
    first, second = tmp_path / "a.meshmaster", tmp_path / "b.stl"

    result = meshmaster("--run", str(box_script), "--save", str(first), "--save", str(second), "--quit")

    assert result.returncode == 0, result.stderr
    assert first.exists() and second.exists()


def test_session_command_is_handled_before_the_window_starts():
    result = meshmaster("session", "list")
    assert result.returncode == 0, result.stderr
    assert "No MeshMaster session is running" in result.stdout


def test_session_command_with_no_session_fails_with_a_hint():
    result = meshmaster("session", "describe")
    assert result.returncode == 1
    assert "meshmaster session serve" in result.stderr


def test_render_writes_a_picture_after_the_scripts(tmp_path, box_script):
    from PIL import Image
    out = tmp_path / "look.png"
    result = meshmaster("--run", str(box_script), "--render", str(out), "--view", "front", "--size", "320x200",
                        "--quit")
    assert result.returncode == 0, result.stderr
    assert Image.open(out).size == (320, 200)


def test_render_of_an_empty_project_says_why(tmp_path):
    result = meshmaster("--render", str(tmp_path / "a.png"), "--quit")
    assert result.returncode == 1 and "nothing" in result.stderr


def test_render_mistakes_are_answered_before_anything_runs(tmp_path):
    result = meshmaster("--render", str(tmp_path / "a.txt"), "--quit")
    assert result.returncode == 2 and ".png" in result.stderr
    result = meshmaster("--render", str(tmp_path / "a.png"), "--size", "big", "--quit")
    assert result.returncode == 2 and "WIDTHxHEIGHT" in result.stderr


def test_render_adds_png_when_the_name_has_no_ending(tmp_path, box_script):
    result = meshmaster("--run", str(box_script), "--render", str(tmp_path / "look"), "--quit")
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "look.png").exists()
    assert entry.parse_args(["--render", "look"]).render == "look.png"
    assert entry.parse_args(["--render", "LOOK.PNG"]).render == "LOOK.PNG"
