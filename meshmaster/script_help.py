"""The help for writing scripts: every call a script can make on `project`, with its parameters and what it
does. The one-line summaries come from docs/scripts.md (which a test keeps in step with the code), the rest from
the calls themselves."""
import inspect
import re
from dataclasses import dataclass
from pathlib import Path

from meshmaster import lookup
from meshmaster.project import Project

# Public on Project, but for the window's own use, not for scripts.
NOT_FOR_SCRIPTS = {
    "subscribe", "pick", "shift_pick_plane", "plan_boolean", "finish_boolean", "transform_targets",
    "add_view", "rename_view", "delete_view", "move_view", "next_view_name", "section_plane",
    "pick_single_triangles", "take_view_requests",
}

DOC = Path(__file__).resolve().parent.parent / "docs" / "scripts.md"


# What a parameter is, by name, for the parameters the lookup table does not already describe.
PARAM_TYPES = {
    "x": "number", "y": "number", "z": "number", "degrees": "number, in degrees", "angle": "number, in degrees",
    "factor": "number", "distance": "number", "offset": "number", "length": "number", "radius": "number",
    "rise": "number", "gap": "number, or (x, y, z) for each direction",
    "about": 'a point (x, y, z), or "middle" or "origin"',
    "axis": '"x", "y" or "z"', "count": "whole number", "name": "text", "kind": "text",
    "keep": '"both", "above" or "below"',
    "operation": '"union", "difference" or "intersection"', "side": '"front", "back" or "off"',
    "hidden": "true or false", "add": "true or false", "binary": "true or false", "keep_groups": "true or false",
    "keep_originals": "true or false", "keep_proportions": "true or false", "selected": "true or false, or None",
    "index": "whole number (a triangle, vertex or edge number)", "origin": "a point (x, y, z)",
    "normal": "a direction (x, y, z)", "a": "a point (x, y, z)", "b": "a point (x, y, z)",
    "face": "a selected face, or None", "joints": "None, or a dict (see split)", "matrix": "4 x 4 matrix",
    "mesh": "a Mesh", "unit": '"millimeter", "centimeter" or "inch"', "path": "file path (text)",
    "folder": "folder path (text)", "project_path": "file path (text), or None", "source": "Python code (text)",
    "line": "one line of Python code (text)", "sizes": "sizes for the kind, for example size=(x, y, z)",
    "item": "model, plane or group, or a name", "group": "a group, or its name",
}
ON_TYPE = "model, plane or group, a name or pattern, or a list of them"
SWITCHES = {"set_wireframe", "set_group_wireframe"}  # their `on` is a switch, not a target

# What each call gives back. A call not listed gives back nothing and changes the project.
RETURNS = {
    "add_shape": "the new model", "add_plane": "the new plane", "add_plane_at": "the new plane",
    "add_plane_on_face": "the new plane", "add_plane_parallel": "the new plane",
    "array": "the new copies, as a list (not the originals)", "array_around": "the new copies, as a list",
    "boolean": "the new model", "duplicate": "the copies, as a list", "mirror": "the mirrored copies, as a list",
    "split": "the new pieces, as a list (models the plane missed are named in project.last_skipped)",
    "group": "the new group", "duplicate_group": "the new group", "duplicate_planes": "the new planes, as a list",
    "duplicate_selection": "the copies, as a list", "find": "a list of what matches", "get": "the one match",
    "group_of": "the group the model is in, or None", "is_watertight": "True or False",
    "is_selected": "True or False", "can_undo": "True or False", "polygon_count": "a number",
    "project_polygon_count": "a number", "measurement": "the measurement between the two selected faces or planes",
    "selection_extent": "(center, size) of the selection", "load_stl": "the new model(s)",
    "read_stl": "a mesh", "import_script": "the script's name", "run_line": "the value as text, or None",
    "new": "a new project", "open": "the opened project", "add_stl_mesh": "the new model",
    "array_layout": "the matrix of each copy", "array_around_layout": "the matrix of each copy and the axis",
    "selection": "the selected models, as a list", "plane_selection": "the selected planes, as a list",
    "face_selection": "the selected faces", "edge_selection": "the selected edges",
    "vertex_selection": "the selected vertices", "export_files": "the files written",
}

EXAMPLES = {
    "add_shape": 'peg = project.add_shape("cylinder", diameter=2, height=6, name="peg")',
    "find": 'pegs = project.find(name="peg*")   # a wildcard, or a regular expression such as "peg \\d+"\n'
            'selected = project.find(kind="model", selected=True)',
    "select": 'project.select("Block")   # a name, a model, a plane, a group, a list, or None\n'
              'project.select(project.find(name="B*"))',
    "translate": 'project.translate(x=5, on="Block")   # without selecting it first',
    "split": 'pieces = project.split("cut", models="Block")\nproject.group(pieces, name="halves")',
    "boolean": 'ball = project.add_shape("sphere", diameter=1, name="ball")\nproject.select(["Block", ball])\n'
               'project.boolean("union", name="blob")',
    "array_around": 'project.select("Block")\ncopies = project.array_around("z", count=4, radius=3, name="spoke")',
    "set_view": 'project.set_view("front")\nproject.set_view("fit")',
}

ABOUT = """\
A script is Python code that is given one thing, `project`, and makes calls on it. Run it from the editor, or one line at a time from the box under the editor.

Names. Wherever a call takes a model, plane or group you can give its name as text ("Block"). A name can also be a pattern: "peg*" (any text), "peg ?" (one character) or a regular expression such as "peg \\d+". Calls that take several things accept a list, one item, or None for nothing. project.find() lists what is there and project.get("name") gets one.

Selecting. Most calls act on the selection. Instead, give on= (a model, a name, a pattern, a list, a group) to act on those without selecting them: project.translate(x=5, on="peg*").

Returns. Calls that make things give them back: add_shape returns the model, array and split return lists of the new models. Keep them in variables and pass them on: pieces = project.split(...); project.group(pieces).

Facts. A model has name, size, center, bounds, volume, triangle_count, hidden and wireframe. A plane has origin and normal; a group has members.

Errors. A call that cannot be done raises an error in words, and a whole run is one undo step: if anything fails, nothing changes. Errors name the line.

Views. project.set_view("fit"), or "top", "front" and so on, changes the camera after the run."""


@dataclass(frozen=True)
class Entry:
    name: str
    call: str  # as written in a script: project.fillet(radius)
    summary: str  # one line
    detail: str  # the call's own longer description, when it has one
    params: tuple = ()  # (name, type, default as text or "") for each parameter
    returns: str = ""
    example: str = ""
    args: dict = None  # {parameter: its description}, from the docstring's Args: section
    raises: tuple = ()  # "ValueError: when" lines, from the docstring's Raises: section


def _doc_summaries():
    """{call name: the summary line under its heading in docs/scripts.md}."""
    try:
        text = DOC.read_text(encoding="utf-8")
    except OSError:
        return {}
    found = {}
    for name, line in re.findall(r"^### (\w+)\n(.+)$", text, flags=re.M):
        match = re.match(r"`[^`]*` : (.*)$", line)
        if match:
            found[name] = match.group(1).strip()
    return found


def _paragraph(doc):
    return " ".join((inspect.cleandoc(doc or "")).split())


def entries():
    """Every call a script can make, by name."""
    summaries = _doc_summaries()
    made = []
    for name in sorted(n for n in dir(Project) if not n.startswith("_") and n not in NOT_FOR_SCRIPTS):
        raw = inspect.getattr_static(Project, name)
        if isinstance(raw, property):
            call, doc = f"project.{name}", raw.fget.__doc__
        elif isinstance(raw, (classmethod, staticmethod)):
            function = raw.__func__
            call, doc = f"Project.{name}{inspect.signature(function)}", function.__doc__
            if isinstance(raw, classmethod):
                call = f"Project.{name}{_without_first(function)}"
        elif callable(raw):
            call, doc = f"project.{name}{_without_first(raw)}", raw.__doc__
        else:
            call, doc = f"project.{name}", None
        first = _paragraph(doc).split(". ")[0].rstrip(".") if doc else ""
        summary = (summaries.get(name) or first).replace("`", "")  # the doc is Markdown; the list is plain text
        parsed = parse_docstring(doc)
        sectioned = bool(parsed["args"] or parsed["returns"])  # a docstring already in the Google layout
        full = parsed["body"] if sectioned else _paragraph(doc)
        if sectioned and parsed["summary"] and name not in summaries:
            summary = parsed["summary"].rstrip(".")
        made.append(Entry(name, call, summary, full if full and full != summary else "",
                          _params(name, raw),
                          parsed["returns"] or (RETURNS.get(name, "nothing") if not isinstance(raw, property)
                                                else RETURNS.get(name, "")),
                          parsed["example"] or EXAMPLES.get(name, ""),
                          parsed["args"] or None, tuple(parsed["raises"])))
    return [Entry("About scripts", "", "how scripts work: project, names, returns, facts, errors", ABOUT)] + made


def _params(name, raw):
    """(name, type, default) for each parameter of a call, with the type in words."""
    function = getattr(raw, "__func__", raw)
    if isinstance(raw, property) or not callable(function):
        return ()
    spec = lookup.RESOLVING.get(name, {})
    found = []
    for parameter in list(inspect.signature(function).parameters.values())[1:]:
        key = parameter.name
        if key in spec:
            kind = _item_type(*spec[key])
        elif key == "on" and name not in SWITCHES:
            kind = ON_TYPE
        elif key == "on":
            kind = "true or false"
        elif key in PARAM_TYPES:
            kind = PARAM_TYPES[key]
        else:
            kind = _from_default(parameter.default)
        default = "" if parameter.default is inspect.Parameter.empty else repr(parameter.default)
        found.append((key if parameter.kind is not inspect.Parameter.VAR_KEYWORD else f"**{key}", kind, default))
    return tuple(found)


def _item_type(mode, kinds):
    words = " or ".join(k for k in lookup.ORDER if k in kinds) if len(kinds) < 3 else "model, plane or group"
    if mode == "one":
        return f"{words}, or its name"
    return f"{words}, a list of them, or names; None for none"


def _from_default(default):
    if isinstance(default, bool):
        return "true or false"
    if isinstance(default, (int, float)):
        return "number"
    if isinstance(default, str):
        return "text"
    return "?"


def parse_docstring(doc):
    """The parts of a Google-style docstring: {"summary": first line, "body": the text before any section,
    "args": {parameter: description}, "returns": text, "raises": ["Type: when"]}. A docstring with no sections
    is all summary and body."""
    lines = inspect.cleandoc(doc or "").splitlines()
    sections, current, plain = {}, None, []
    for line in lines:
        head = re.fullmatch(r"(Args|Returns|Raises|Example|Examples):\s*", line)
        if head:
            current = head.group(1)
            sections[current] = []
        elif current is None:
            plain.append(line)
        else:
            sections[current].append(line)

    def entries_of(block):
        """Items at one indent (4 spaces); deeper lines continue the item above."""
        found = []
        for line in block:
            if re.match(r" {4}\S", line):
                found.append([line.strip()])
            elif line.strip() and found:
                found[-1].append(line.strip())
        return [" ".join(parts) for parts in found]

    args = {}
    for item in entries_of(sections.get("Args", [])):
        key, _, text = item.partition(":")
        args[key.split("(")[0].strip()] = text.strip()
    returns = " ".join(l.strip() for l in sections.get("Returns", []) if l.strip())
    text = "\n".join(plain).strip()
    summary, _, body = text.partition("\n")
    return {"summary": summary.strip(), "body": " ".join(body.split()), "args": args, "returns": returns,
            "raises": entries_of(sections.get("Raises", [])),
            "example": "\n".join(l[4:] if l.startswith("    ") else l for l in
                                sections.get("Example", sections.get("Examples", []))).strip()}


def _block(lines):
    return "\n".join("    " + line for line in lines)


def describe(entry):
    """The whole help for an entry as plain text, in the Google docstring layout: the call, what it does, Args
    (each with its type, default and description), Returns, Raises and an Example."""
    parts = [entry.call, entry.summary]
    if entry.detail:
        parts.append(entry.detail)
    if entry.params:
        described = entry.args or {}
        lines = []
        for name, kind, default in entry.params:
            line = f"{name} ({kind})" + (f", default {default}" if default else "")
            lines.append(line + (f": {described[name.lstrip('*')]}" if name.lstrip("*") in described else ""))
        parts.append("Args:\n" + _block(lines))
    if entry.returns:
        parts.append("Returns:\n" + _block([entry.returns]))
    if entry.raises:
        parts.append("Raises:\n" + _block(entry.raises))
    if entry.example:
        parts.append("Example:\n" + _block(entry.example.splitlines()))
    return "\n\n".join(p for p in parts if p)


def _without_first(function):
    """The signature of a method without `self` (or `cls`), as written in a call."""
    parameters = list(inspect.signature(function).parameters.values())[1:]
    return str(inspect.Signature(parameters))


def search(text):
    """The entries whose name or summary has every word typed, ignoring case; all of them for no text."""
    words = text.lower().split()
    return [e for e in entries() if all(w in f"{e.name} {e.summary}".lower() for w in words)]


def snippet(entry):
    """What to put in the editor for an entry: the call up to its opening bracket, or the name alone."""
    return entry.call.split("(")[0] + ("(" if "(" in entry.call else "")
