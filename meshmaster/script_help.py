"""The help for writing scripts: every call a script can make on `project`, with its parameters and what it
does. The one-line summaries come from docs/scripts.md (which a test keeps in step with the code), the rest from
the calls themselves."""
import inspect
import re
from dataclasses import dataclass
from pathlib import Path

import typing

from meshmaster import api_types
from meshmaster.project import Project

# Public on Project, but for the window's own use, not for scripts.
NOT_FOR_SCRIPTS = {
    "subscribe", "pick", "shift_pick_plane", "plan_boolean", "finish_boolean", "transform_targets",
    "add_view", "rename_view", "delete_view", "move_view", "next_view_name", "section_plane",
    "movable_planes", "can_scale", "plan_reshape", "reshaped", "apply_reshape", "pick_single_triangles", "take_view_requests", "undo_steps",
    "offset_behind", "one_undo_step", "deferring",
}

DOC = Path(__file__).resolve().parent.parent / "docs" / "scripts.md"


EXAMPLES = {
    "add_text": 'label = project.add_text("Shelf **3**", font="Lora", size=8, depth=1.5, position=(0, -20, 30))',
    "add_shape": 'peg = project.add_shape("cylinder", diameter=2, height=6, name="peg")',
    "find": 'pegs = project.find(name="peg*")   # a wildcard, or a regular expression such as "peg \\d+"\n'
            'selected = project.find(kind="model", selected=True)',
    "select": 'project.select("Block")   # a name, a model, a plane, a group, a list, or None\n'
              'project.select(project.find(name="B*"))',
    "translate": 'project.translate(x=5, on="Block")   # without selecting it first',
    "split": 'pieces = project.split("cut", on="Block")\nproject.group(pieces, name="halves")',
    "boolean": 'ball = project.add_shape("sphere", diameter=1, name="ball")\nproject.select(["Block", ball])\n'
               'project.boolean("union", name="blob")',
    "array_around": 'project.select("Block")\ncopies = project.array_around("z", count=4, radius=3, name="spoke")',
    "set_view": 'project.set_view("front")\nproject.set_view("fit")',
}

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
    kind: str = "call"  # "call" (a function to call) or "data" (something to read)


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
        if sectioned and parsed["summary"]:
            summary = parsed["summary"].rstrip(".")  # the docstring is the source of truth
        made.append(Entry(name, call, summary, full if full and full != summary else "",
                          _params(name, raw), parsed["returns"] or _returns(raw),
                          parsed["example"] or EXAMPLES.get(name, ""),
                          parsed["args"] or None, tuple(parsed["raises"]),
                          "data" if isinstance(raw, property) else "call"))
    return made


def _params(name, raw):
    """(name, type in words, default) for each parameter of a call, from its annotations."""
    function = getattr(raw, "__func__", raw)
    if isinstance(raw, property) or not callable(function):
        return ()
    inner = inspect.unwrap(function)
    try:
        hints = typing.get_type_hints(inner, include_extras=True)
    except Exception:  # an annotation that cannot be resolved: say so in the help rather than fail
        hints = {}
    found = []
    for parameter in list(inspect.signature(function).parameters.values())[1:]:
        key = parameter.name
        if key == "on" and "on" not in hints:
            kind = api_types.words(api_types.Items)
        elif key in hints:
            kind = api_types.words(hints[key])
        else:
            kind = "?"
        default = "" if parameter.default is inspect.Parameter.empty else repr(parameter.default)
        found.append((key if parameter.kind is not inspect.Parameter.VAR_KEYWORD else f"**{key}", kind, default))
    return tuple(found)


def _returns(raw):
    """What a call gives back, in words, from its return annotation ("" for None)."""
    function = inspect.unwrap(getattr(raw, "fget", None) or getattr(raw, "__func__", raw))
    try:
        hint = typing.get_type_hints(function, include_extras=True).get("return")
    except Exception:
        return ""
    return "" if hint is None or hint is type(None) else api_types.words(hint)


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
    """The signature of a method without `self` (or `cls`), as written in a call: no annotations."""
    parameters = [p.replace(annotation=inspect.Parameter.empty)
                  for p in list(inspect.signature(function).parameters.values())[1:]]
    return str(inspect.Signature(parameters))


MEMBERS = {
    "model": ("A model: what a script can read from one (get it from add_shape, find, get, ...). Change it with "
              "calls on project.", [
        ("name", "text", "its name; change it with project.rename"),
        ("size", "(x, y, z) numbers", "width, depth and height of the box around it, in the project unit"),
        ("center", "(x, y, z) numbers", "the middle of the box around it"),
        ("bounds", "two (x, y, z) points", "the corners of the box around it: lowest, then highest"),
        ("volume", "number", "the volume it encloses, in the project unit cubed"),
        ("triangle_count", "whole number", "how many triangles its surface has"),
        ("hidden", "true or false", "True when it is hidden; change it with project.set_appearance"),
        ("visible", "true or false", "True when it is shown (the opposite of hidden)"),
        ("wireframe", "true or false", "True when it is drawn as a wireframe; change it with project.set_appearance"),
        ("color", "(red, green, blue) or None", "its own display color, each 0 to 255; None: the usual color. "
                  "Change it with project.set_appearance(color=...)"),
        ("opacity", "number", "from 0 (invisible) to 1 (solid); change it with project.set_appearance(opacity=...)"),
        ("mesh", "a Mesh", "its triangles: mesh.vertices and mesh.triangles, as numpy arrays"),
    ]),
    "plane": ("A plane: a cutting plane, section or mirror.", [
        ("name", "text", "its name; change it with project.rename"),
        ("origin", "(x, y, z) numbers", "a point on the plane"),
        ("normal", "(x, y, z) numbers", "the direction the plane faces, as a unit vector"),
        ("hidden", "true or false", "True when it is hidden; change it with project.set_appearance"),
        ("section", '"off", "front" or "back"', "which side a section view hides; see project.set_section"),
        ("photo", "a photo or None", "the photo on it, with width, height, turn and opacity; see project.set_photo"),
        ("locked", "true or false", "True when its photo is locked in place; change it with project.set_photo"),
    ]),
    "group": ("A group of models.", [
        ("name", "text", "its name; change it with project.rename"),
        ("members", "a list of models", "the models in it"),
        ("size", "(x, y, z) numbers", "width, depth and height of the box around all its models"),
        ("center", "(x, y, z) numbers", "the middle of the box around all its models"),
        ("bounds", "two (x, y, z) points", "the corners of the box around all its models"),
    ]),
}


def members(kind):
    """Entries for what a script can read from a model, plane or group: ("size", "center", ...)."""
    return [Entry(name, f"{kind}.{name}", summary, "", returns=type_words, kind="data")
            for name, type_words, summary in MEMBERS[kind][1]]


def _text_of(entry):
    """Everything the help says about an entry, lowercased, for the filter to look in."""
    params = " ".join(f"{n} {k} {d}" for n, k, d in entry.params)
    described = " ".join((entry.args or {}).values())
    return " ".join([entry.name, entry.call, entry.summary, entry.detail, params, described, entry.returns,
                     " ".join(entry.raises), entry.example]).lower()


def matches(entry, text):
    """True when every word typed is somewhere in the entry's help text (name, summary, parameters, returns...)."""
    haystack = _text_of(entry)
    return all(word in haystack for word in text.lower().split())


def _rank(entry, text):
    first = text.lower().split()[0] if text.split() else ""
    return (0 if entry.name.lower() == first else 1 if first and first in entry.name.lower() else 2, entry.name)


def search(text):
    """The calls whose help text has every word typed, anywhere in it, ignoring case: name matches first. All of
    them for no text."""
    found = [e for e in entries() if matches(e, text)]
    return found if not text.split() else sorted(found, key=lambda e: _rank(e, text))


@dataclass(frozen=True)
class Node:
    """A line of the help tree: a branch (children) or a leaf (an entry)."""
    label: str
    summary: str = ""
    entry: Entry = None
    children: tuple = ()


# The sections of the help tree under `project`, in order, and the calls in each. A test keeps every call in
# exactly one of them.
SECTIONS = {
    "Project and files": ["new", "open", "save", "set_unit", "load_stl", "read_stl", "add_stl_mesh", "export_stl",
                          "export_3mf", "export_glb",
                          "export_files", "export_selection_separately", "undo", "redo", "can_undo"],
    "Scripts": ["add_script", "remove_script", "import_script", "export_script", "run_script", "run_source",
                "run_line"],
    "Making and deleting": ["add_shape", "add_text", "add_plane", "add_plane_at", "add_plane_on_face", "add_plane_parallel",
                            "delete"],
    "Photos on planes": ["add_photo", "set_photo", "resize_photo", "remove_photo"],
    "Finding and naming": ["find", "get", "rename"],
    "Selection": ["select", "select_all", "invert_selection", "select_face", "select_face_toward", "select_vertex", "select_edge", "select_all_edges", "select_edges_of_face",
                  "select_edge_loop", "edge_loops",
                  "is_selected", "selection_extent", "selection", "plane_selection", "face_selection",
                  "edge_selection", "vertex_selection"],
    "Groups": ["group", "ungroup", "move_to_group", "group_of"],
    "Transformations": ["translate", "rotate", "scale", "move_to", "resize_to", "center_on_origin", "lay_flat",
                        "transform_by"],
    "Copies": ["duplicate", "array", "array_around", "mirror", "array_layout", "array_around_layout"],
    "Reshaping": ["bend", "taper", "twist"],
    "Combining and cutting": ["boolean", "decrease", "split", "split_face"],
    "Shaping exact solids": ["push_pull", "fillet", "chamfer"],
    "Display and view": ["set_appearance", "set_view", "set_section", "toggle_section", "flip_section"],
    "Measuring and checking": ["describe", "render", "render_orbit", "measurement", "is_watertight", "polygon_count", "project_polygon_count",
                               "reduce_polygons"],
}


def tree(text=""):
    """The help as a tree: project (its calls in sections), then model, plane and group (what can
    be read from each). With text, only the leaves whose help text has every word, and the branches above them."""
    by_name = {e.name: e for e in entries()}
    project = tuple(Node(section, children=tuple(Node(n, by_name[n].summary, by_name[n]) for n in names
                                                 if n in by_name))
                    for section, names in SECTIONS.items())
    top = [Node("project", "the project: every call a script can make", children=project)]
    for kind, (summary, _) in MEMBERS.items():
        top.append(Node(kind, summary, children=tuple(Node(e.name, e.summary, e) for e in members(kind))))
    if not text.split():
        return top

    def prune(node):
        if node.entry is not None:
            return node if matches(node.entry, text) else None
        kept = tuple(k for k in (prune(c) for c in node.children) if k is not None)
        return Node(node.label, node.summary, None, kept) if kept else None

    return [k for k in (prune(n) for n in top) if k is not None]


def snippet(entry):
    """What to put in the editor for an entry: the call up to its opening bracket, or the name alone."""
    return entry.call.split("(")[0] + ("(" if "(" in entry.call else "")


def reference(search=None, limit=15):
    """The script calls as plain text for an assistant: with no search, one line per call (its signature and
    what it does); with a search, the whole help of up to `limit` calls whose name or summary contains the
    words (every word must appear)."""
    made = entries()
    if not search or not search.strip():
        return "\n".join(f"{entry.call}: {entry.summary}" for entry in made)
    words = search.lower().split()
    found = [e for e in made if all(w in f"{e.call} {e.summary}".lower() for w in words)]
    if not found:
        return f"No script call matches {search!r}. Call this with no search to list them all."
    text = "\n\n".join(describe(entry) for entry in found[:limit])
    if len(found) > limit:
        text += f"\n\n({len(found) - limit} more match; use a more specific search.)"
    return text
