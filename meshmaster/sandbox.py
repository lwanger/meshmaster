"""The locked-down Python that scripts run in (no Qt).

A script may drive `project` and use plain Python (numbers, text, lists, loops, functions, `math`). It may not
import anything, reach private names, open files of its own, or touch a file outside the folder it was given.
The checks come in layers: the source is read and refused before anything runs; `project` is a stand-in that
offers only the documented calls and checks every file path; and the script's built-ins are a short list.

This stops the usual ways a script could do harm, and it is not a promise that no way exists: Python cannot be
fenced in from inside itself. Full Python stays available to the person who writes a normal .py file that
imports meshmaster, which is their own code running."""
import ast
import builtins
import functools
import inspect
import math
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from meshmaster import api_types


class ScriptRejected(ValueError):
    """A script that uses something scripts may not. The message says what; `line` says where."""

    def __init__(self, message, line=None):
        super().__init__(f"line {line}: {message}" if line else message)
        self.line = line


@dataclass
class Limits:
    """What one script run may use. seconds is how long it may run (0: no limit); copies is the most models an
    array may make; text is the most characters add_text takes."""
    seconds: float = 60.0
    copies: int = 2000
    text: int = 1000


limits = Limits()
stop = threading.Event()  # set by a Stop button: the running script ends at its next line


class ScriptCancelled(ValueError):
    """A script that the person stopped. Nothing it did is kept."""


class ScriptTooLong(ValueError):
    """A script that ran longer than the time limit and was stopped. Nothing it did is kept."""


class _Stop(BaseException):
    """Raised inside a running script when its time is up. It is not an Exception, so a script's own
    `except Exception` cannot swallow it, and it is raised again on every line after the first time."""


_current = None  # the time_limit that is active, if a script is running


def running():
    """Whether a script is running under a time limit right now."""
    return _current is not None


def checkpoint(doing=None):
    """Called inside long work in the project's own code (making many copies, waiting for a Boolean): ends the
    running script when it has been stopped or has run out of time. Does nothing when no script is running.
    `doing` says what the work is ("joining 40 models"), for the message."""
    if _current is not None:
        _current.check(doing)


class stoppable:
    """While active, long work of a tool (not a script) ends at its next checkpoint when `stop` is set, with
    ScriptCancelled. It has no time limit."""

    def check(self, doing=None):
        if stop.is_set():
            raise ScriptCancelled("stopped")

    def __enter__(self):
        global _current
        self.before, _current = _current, self
        stop.clear()
        return self

    def __exit__(self, kind, error, trace):
        global _current
        _current = self.before
        return False


def use_settings():
    """Take the script time limit from the person's settings."""
    from meshmaster import settings

    limits.seconds = settings.get().script_time_limit


class time_limit:
    """While active, a script (code compiled with filename) is stopped when it has run longer than
    limits.seconds, or when `stop` is set (a Stop button). Only lines of the script are watched, so ordinary Python
    costs a little. A long call into the mesh kernel cannot be interrupted from here, so Booleans in a script run
    in a helper process that can be ended (see booleans.combine_stoppable); other kernel calls run to their end."""

    def __init__(self, filename):
        self.filename = filename
        self.doing = None

    def check(self, doing=None):
        if self.stopped or stop.is_set() or time.monotonic() > self.deadline:
            if not self.stopped:
                self.doing = doing
            self.stopped = True
            raise _Stop()

    def __enter__(self):
        global _current
        _current = self
        self.seconds = limits.seconds
        self.stopped = False
        self.deadline = time.monotonic() + self.seconds if self.seconds > 0 else float("inf")
        self.lines = 0
        stop.clear()
        self.before = sys.gettrace()
        sys.settrace(self._global)
        return self

    def _global(self, frame, event, arg):
        return self._local if frame.f_code.co_filename == self.filename else None

    def _local(self, frame, event, arg):
        if event == "line":
            self.lines += 1
            if self.stopped or stop.is_set() or (self.lines % 64 == 0 and time.monotonic() > self.deadline):
                self.stopped = True
                raise _Stop()
        return self._local

    def __exit__(self, kind, error, trace):
        global _current
        _current = None
        sys.settrace(self.before)
        if kind is _Stop:
            if stop.is_set():
                raise ScriptCancelled("the script was stopped").with_traceback(trace) from None
            if self.doing:
                raise ScriptTooLong(f"the script ran longer than {self.seconds:g} seconds and was stopped while "
                                    f"{self.doing}. Try fewer models at a time, or models with fewer triangles, or "
                                    "allow more time in Edit > Preferences > Scripts").with_traceback(trace) from None
            raise ScriptTooLong(f"the script ran longer than {self.seconds:g} seconds and was stopped "
                                f"(is there a loop that never ends?)").with_traceback(trace) from None
        return False


# What scripts may read from `project` besides its documented calls.
READABLE = ("models", "planes", "groups", "scripts", "unit", "views", "last_skipped", "last_moves", "last_output")
NOT_FOR_SCRIPTS = ("new", "open", "run_source", "run_line", "namespace", "script_folder",
                   "attached_folder")  # they would hand a script the real project

BUILTIN_NAMES = ("abs", "all", "any", "bool", "dict", "divmod", "enumerate", "filter", "float", "int", "isinstance",
                 "len", "list", "map", "max", "min", "pow", "print", "range", "repr", "reversed", "round", "set",
                 "sorted", "str", "sum", "tuple", "zip", "Exception", "ValueError", "TypeError", "KeyError",
                 "IndexError", "ZeroDivisionError", "ArithmeticError", "AttributeError")
SAFE_BUILTINS = {name: getattr(builtins, name) for name in BUILTIN_NAMES}

REFUSED_NAMES = ("open", "exec", "eval", "compile", "getattr", "setattr", "delattr", "globals", "locals", "vars",
                 "dir", "type", "object", "input", "breakpoint", "exit", "quit", "memoryview", "help", "super",
                 "classmethod", "staticmethod", "property", "bytearray", "bytes")
# Attribute names that reach files, frames or memory from objects a script is handed (arrays, meshes, generators).
REFUSED_ATTRIBUTES = frozenset((
    "tofile", "fromfile", "dump", "dumps", "load", "loadtxt", "savetxt", "savez", "export", "to_part", "dispose",
    "ctypes", "format", "format_map", "mro", "gi_frame", "gi_code", "gi_yieldfrom", "cr_frame", "cr_code",
    "cr_await", "ag_frame", "ag_code", "f_globals", "f_locals", "f_builtins", "f_back", "f_code", "tb_frame",
    "tb_next", "co_code", "write", "read", "readlines", "writelines"))


@functools.lru_cache(maxsize=1)
def allowed_calls():
    """The names of `project` a script may use: the documented calls and the readable attributes."""
    from meshmaster import script_help

    names = {n for section in script_help.SECTIONS.values() for n in section}
    return frozenset((names | set(READABLE)) - set(NOT_FOR_SCRIPTS))


def check(source, mode="exec"):
    """The parsed source, or ScriptRejected naming the first thing in it that scripts may not do."""
    tree = ast.parse(source, "<script>", mode)
    from meshmaster.project import Project

    allowed = allowed_calls()
    for node in ast.walk(tree):
        line = getattr(node, "lineno", None)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            raise ScriptRejected("imports are not allowed in scripts (`math` is already there)", line)
        if isinstance(node, (ast.ClassDef, ast.AsyncFunctionDef, ast.Await, ast.AsyncFor, ast.AsyncWith)):
            raise ScriptRejected("classes and async code are not allowed in scripts", line)
        if isinstance(node, ast.Name):
            if node.id.startswith("__"):
                raise ScriptRejected(f"names starting with an underscore are not allowed in scripts ({node.id})",
                                     line)
            if node.id in REFUSED_NAMES:
                raise ScriptRejected(f"{node.id} is not available in scripts", line)
        if isinstance(node, ast.Attribute):
            if node.attr.startswith("_"):
                raise ScriptRejected(
                    f"attributes starting with an underscore are not allowed in scripts (.{node.attr})", line)
            if node.attr in REFUSED_ATTRIBUTES:
                raise ScriptRejected(f".{node.attr} is not available in scripts", line)
            if (isinstance(node.value, ast.Name) and node.value.id == "project" and node.attr not in allowed
                    and (hasattr(Project, node.attr) or node.attr in NOT_FOR_SCRIPTS)):  # a made-up name is left to fail as an ordinary AttributeError
                raise ScriptRejected(f"project.{node.attr} is not available in scripts", line)
    return tree


def confine(value, folder):
    """The path for `value` (relative paths start in `folder`), provided it lies inside `folder`."""
    if folder is None:
        raise ValueError("This script may not use files: it has no folder. Save the project first, or run the "
                         "script with meshmaster --run, which uses the current folder.")
    root = Path(folder).resolve()
    path = Path(value)
    resolved = (path if path.is_absolute() else root / path).resolve()
    if resolved != root and root not in resolved.parents:
        raise ValueError(f"Scripts may use only files inside their folder, {root}; {value} is outside it.")
    return str(resolved)


def confine_photo(value, folder, attached):
    """The path of a photo a script names: "attached/front.jpg" for one attached to a request to the assistant
    (attached is the folder those are in, or None), else one inside the script's folder."""
    path = Path(value)
    if attached is not None and path.parent in (Path(Path(attached).name), Path(attached)):
        root = Path(attached).resolve()
        found = (root / path.name).resolve()
        if found.parent == root and found.is_file():
            return str(found)
    return confine(value, folder)


class ScriptProject:
    """What a script sees as `project`: the documented calls, with every file path held to the script's folder."""

    def __init__(self, project):
        object.__setattr__(self, "_project", project)

    def __getattr__(self, name):
        project = object.__getattribute__(self, "_project")
        if name not in allowed_calls():
            raise AttributeError(f"project.{name} is not available in scripts")
        value = getattr(project, name)
        if callable(value):
            return _guarded(project, value)
        if isinstance(value, (list, tuple)):
            return list(value)  # a copy: a script cannot empty or fill the project's own lists
        if isinstance(value, dict):
            return dict(value)
        return value

    def __setattr__(self, name, value):
        raise AttributeError("a script cannot change project's attributes")


def _check_size(name, arguments):
    """Refuse a call that would make far more than a person could mean (it would freeze or crash the window)."""
    if name == "array" and "count" in arguments:
        count = arguments["count"]
        copies = math.prod(count) if isinstance(count, (list, tuple)) else count
        if copies > limits.copies:
            raise ValueError(f"array would make {copies} copies; scripts are limited to {limits.copies}")
    elif name == "array_around" and arguments.get("count", 0) > limits.copies:
        raise ValueError(f"array_around would make {arguments['count']} copies; scripts are limited to "
                         f"{limits.copies}")
    elif name == "add_text" and len(arguments.get("text") or "") > limits.text:
        raise ValueError(f"the text has {len(arguments['text'])} characters; scripts are limited to {limits.text}")


SIZE_CHECKED = ("array", "array_around", "add_text")


def _guarded(project, function):
    try:
        signature = inspect.signature(function)
    except (TypeError, ValueError):
        return function
    paths = [name for name, parameter in signature.parameters.items() if parameter.annotation is api_types.Path]
    checked = getattr(function, "__name__", "") in SIZE_CHECKED
    if not paths and "font" not in signature.parameters and not checked:
        return function

    @functools.wraps(function)
    def call(*args, **kwargs):
        bound = signature.bind(*args, **kwargs)
        if checked:
            _check_size(function.__name__, bound.arguments)
        for name in paths:
            if name in bound.arguments and bound.arguments[name] is not None:
                value = bound.arguments[name]
                bound.arguments[name] = (
                    confine_photo(value, project.script_folder, project.attached_folder)
                    if function.__name__ == "add_photo" else confine(value, project.script_folder))
        font = bound.arguments.get("font")
        if isinstance(font, str) and _is_a_file(font):  # a font by name is bundled; a font file is a path
            bound.arguments["font"] = _font_path(font, project.script_folder)
        return function(*bound.args, **bound.kwargs)

    return call


def _font_path(font, folder):
    """A font file a script names: one of the fonts that come with MeshMaster, or one in the scripts' folder."""
    from meshmaster import fonts

    resolved = Path(font).expanduser().resolve()
    bundled = fonts.FOLDER.resolve()
    if resolved.is_absolute() and bundled in resolved.parents:
        return str(resolved)
    return confine(font, folder)


def _is_a_file(font):
    return "/" in font or "\\" in font or font.startswith("~") or font.lower().endswith((".ttf", ".otf", ".ttc", ".woff"))


def namespace(project):
    """The variables a script starts with."""
    return {"project": ScriptProject(project), "math": math, "__builtins__": dict(SAFE_BUILTINS)}
