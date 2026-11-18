"""The help for writing scripts: every call a script can make on `project`, with its parameters and what it
does. The one-line summaries come from docs/scripts.md (which a test keeps in step with the code), the rest from
the calls themselves."""
import inspect
import re
from dataclasses import dataclass
from pathlib import Path

from meshmaster.project import Project

# Public on Project, but for the window's own use, not for scripts.
NOT_FOR_SCRIPTS = {
    "subscribe", "pick", "shift_pick_plane", "plan_boolean", "finish_boolean", "transform_targets",
    "add_view", "rename_view", "delete_view", "move_view", "next_view_name", "section_plane",
    "pick_single_triangles",
}

DOC = Path(__file__).resolve().parent.parent / "docs" / "scripts.md"


@dataclass(frozen=True)
class Entry:
    name: str
    call: str  # as written in a script: project.fillet(radius)
    summary: str  # one line
    detail: str  # the call's own longer description, when it has one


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
        full = _paragraph(doc)
        made.append(Entry(name, call, summary, full if full and full != summary else ""))
    return made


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
