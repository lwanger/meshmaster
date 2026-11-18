"""docs/scripts.md names the calls a script can make: each must exist on Project, and the calls a script
would use must all be named there."""
import re
from pathlib import Path

from meshmaster.project import Project

DOC = Path(__file__).resolve().parent.parent / "docs" / "scripts.md"

# Public on Project, but for the window's own use, not for scripts.
NOT_FOR_SCRIPTS = {
    "subscribe", "pick", "shift_pick_plane", "plan_boolean", "finish_boolean", "transform_targets",
    "add_view", "rename_view", "delete_view", "move_view", "next_view_name", "section_plane",
    "pick_single_triangles",
}


def calls_in_doc():
    text = DOC.read_text()
    headings = set(re.findall(r"^### (\w+)$", text, flags=re.M))
    # Also calls named in backticks as `project.name(` or `Project.name(`, so "also `x`" mentions count.
    named = set(re.findall(r"`(?:project|Project)\.(\w+)\(", text))  # a call written out: project.name(
    named |= set(re.findall(r"(?:also|and) `(\w+)`", text))  # "also `set_planes_hidden`"
    return headings, named


def test_every_call_named_in_the_scripts_doc_exists_on_project():
    headings, named = calls_in_doc()
    missing = sorted(n for n in headings | named if not hasattr(Project, n))
    assert missing == [], f"docs/scripts.md names calls Project does not have: {missing}"


def test_every_call_a_script_could_use_is_in_the_scripts_doc():
    headings, named = calls_in_doc()
    documented = headings | named
    public = {n for n in dir(Project) if not n.startswith("_")} - NOT_FOR_SCRIPTS
    missing = sorted(public - documented)
    assert missing == [], f"Project calls not in docs/scripts.md (add them, or list them in NOT_FOR_SCRIPTS): {missing}"


def test_the_example_in_the_doc_runs():
    block = re.search(r"```python\n(box = project\.add_shape.*?)```", DOC.read_text(), flags=re.S).group(1)
    project = Project.new()
    project.set_unit("millimeter")
    project.add_script("example", block)
    project.run_script("example")
    assert len(project.models) == 1  # the box with the hole cut out
    assert project.models[0].mesh.volume < 40 * 20 * 20
