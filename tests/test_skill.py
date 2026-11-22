"""The assistant skill's examples must run, and its claims about the command line must be true."""
import re
from pathlib import Path

from meshmaster.project import Project

SKILL = Path(__file__).resolve().parent.parent / "skills" / "meshmaster" / "SKILL.md"


def test_the_skill_has_a_name_and_description():
    head = SKILL.read_text().split("---")[1]
    assert "name: meshmaster" in head and "description:" in head


def test_the_skills_python_examples_run():
    blocks = re.findall(r"^```python\n(.*?)^```", SKILL.read_text(), re.S | re.M)
    assert len(blocks) == 4
    project = Project.new()
    project.run_source("\n".join(blocks[:2]))  # the block with a hole, then text sunk into it
    assert len(project.models) == 1
    assert project.describe()["models"][0]["closed"]

    rounded = Project.new()
    rounded.run_source(blocks[2])
    assert rounded.describe()["models"][0]["closed"]


def test_the_skills_command_line_exists():
    import meshmaster.__main__ as entry
    args = entry.parse_args(["x.meshmaster", "--run", "w.py", "--save", "r.meshmaster", "--quit"])
    assert args.quit and args.run == ["w.py"]


def test_the_curved_text_recipe_for_a_tube_joins_into_one_closed_solid():
    blocks = re.findall(r"^```python\n(.*?)^```", SKILL.read_text(), re.S | re.M)
    recipe = next(b for b in blocks if "WELCOME" in b)
    project = Project.new()
    outer = project.add_shape("cylinder", diameter=50, height=30)
    inner = project.add_shape("cylinder", diameter=40, height=40)
    project.select([outer, inner])
    project.boolean("difference")
    ring = project.models[0].name

    project.run_source(f"ring = {ring!r}\n" + recipe)

    info = project.describe()["models"]
    assert len(info) == 1 and info[0]["closed"]
    assert info[0]["min"][1] < -25.9  # the letters stand out of the wall at -y
