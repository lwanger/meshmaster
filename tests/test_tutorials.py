"""The tutorials in docs/tutorials: present in the Help menu, their links work, and their scripts run."""
import re
from pathlib import Path

from meshmaster.project import Project
from meshmaster.scripting_help import TUTORIALS, tutorial_paths, tutorial_title

LINK = re.compile(r"\]\(([^)#]+)(?:#[^)]*)?\)")
PYTHON = re.compile(r"```python\n(.*?)```", re.S)


def test_there_are_four_tutorials_in_order_and_each_has_a_title():
    paths = tutorial_paths()
    assert [p.name for p in paths] == ["1-basic-geometry.md", "2-combining-and-cutting.md", "3-scripting.md",
                                           "4-ask-an-assistant.md"]
    assert all(p.exists() for p in paths)
    assert [tutorial_title(p).split(":")[0] for p in paths] == ["Tutorial 1", "Tutorial 2", "Tutorial 3", "Tutorial 4"]


def test_every_relative_link_in_a_tutorial_points_to_a_file():
    for path in tutorial_paths():
        for target in LINK.findall(path.read_text(encoding="utf-8")):
            if target.startswith("http"):
                continue
            assert (TUTORIALS / target).resolve().exists(), (path.name, target)


def test_the_scripts_in_the_scripting_tutorial_run_in_order():
    text = (TUTORIALS / "3-scripting.md").read_text(encoding="utf-8")
    project = Project.new()
    blocks = PYTHON.findall(text)
    assert len(blocks) >= 5
    for block in blocks:
        project.run_source(block)
    assert len(project.find(name="Ball *")) == 10
    assert project.find(name="Ring*")
