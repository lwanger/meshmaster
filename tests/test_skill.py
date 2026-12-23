"""The assistant skill's examples must run, and its claims about the command line must be true."""
import re
from pathlib import Path

from meshmaster.project import Project

SKILL = Path(__file__).resolve().parent.parent / "skills" / "meshmaster" / "SKILL.md"


def test_the_skill_has_a_name_and_description():
    head = SKILL.read_text(encoding="utf-8").split("---")[1]
    assert "name: meshmaster" in head and "description:" in head


def test_the_skills_python_examples_run():
    blocks = re.findall(r"^```python\n(.*?)^```", SKILL.read_text(encoding="utf-8"), re.S | re.M)
    box, text, fillet = (next(b for b in blocks if words in b) for words in ("poking out", "No. 7", "fillet(0.9)"))
    project = Project.new()
    project.run_source(box + text)  # the block with a hole, then text sunk into it
    assert len(project.models) == 1
    assert project.describe()["models"][0]["closed"]

    rounded = Project.new()
    rounded.run_source(fillet)
    assert rounded.describe()["models"][0]["closed"]


def test_the_skills_command_line_exists():
    import meshmaster.__main__ as entry
    args = entry.parse_args(["x.meshmaster", "--run", "w.py", "--save", "r.meshmaster", "--quit"])
    assert args.quit and args.run == ["w.py"]


def test_the_curved_text_recipe_for_a_tube_joins_into_one_closed_solid():
    blocks = re.findall(r"^```python\n(.*?)^```", SKILL.read_text(encoding="utf-8"), re.S | re.M)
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


def test_the_figure_and_print_recipes_make_closed_pieces_that_share_no_space():
    blocks = re.findall(r"^```python\n(.*?)^```", SKILL.read_text(encoding="utf-8"), re.S | re.M)
    figure, prints = (next(b for b in blocks if words in b) for words in ("def blob", "def cut_away"))
    project = Project.new()
    project.run_source(figure + prints)

    models = {m["name"]: m for m in project.describe()["models"]}
    assert set(models) == {"body", "eyes", "one piece"}
    assert all(m["closed"] for m in models.values())
    assert models["body"]["color"] == "#3c3c45" and models["eyes"]["color"] == "#b8691c"
    assert abs(models["one piece"]["volume"] - models["body"]["volume"] - models["eyes"]["volume"]) < 1
    low, high = models["body"]["min"], models["body"]["max"]
    assert abs(low[0] + high[0]) < 0.1  # the two sides match
    assert abs(low[2] - 1) < 0.01       # and the feet are trimmed flat


def test_every_call_the_skill_names_exists():
    from meshmaster import script_help
    calls = set(re.findall(r"^[Pp]roject\.(\w+)\(", script_help.reference(""), re.M))
    named = set(re.findall(r"project\.(\w+)\(", SKILL.read_text(encoding="utf-8")))
    assert named - calls == set()
