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
    "pick_single_triangles", "take_view_requests",
}

DOC = Path(__file__).resolve().parent.parent / "docs" / "scripts.md"


EXAMPLES = {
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
        if sectioned and parsed["summary"]:
            summary = parsed["summary"].rstrip(".")  # the docstring is the source of truth
        made.append(Entry(name, call, summary, full if full and full != summary else "",
                          _params(name, raw), parsed["returns"] or _returns(raw),
                          parsed["example"] or EXAMPLES.get(name, ""),
                          parsed["args"] or None, tuple(parsed["raises"])))
    return [Entry("About scripts", "", "how scripts work: project, names, returns, facts, errors", ABOUT)] + made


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


def search(text):
    """The entries whose name or summary has every word typed, ignoring case; all of them for no text."""
    words = text.lower().split()
    return [e for e in entries() if all(w in f"{e.name} {e.summary}".lower() for w in words)]


def snippet(entry):
    """What to put in the editor for an entry: the call up to its opening bracket, or the name alone."""
    return entry.call.split("(")[0] + ("(" if "(" in entry.call else "")
