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
from pathlib import Path

from meshmaster import api_types


class ScriptRejected(ValueError):
    """A script that uses something scripts may not. The message says what; `line` says where."""

    def __init__(self, message, line=None):
        super().__init__(f"line {line}: {message}" if line else message)
        self.line = line


# What scripts may read from `project` besides its documented calls.
READABLE = ("models", "planes", "groups", "scripts", "unit", "views", "last_skipped", "last_moves", "last_output")
NOT_FOR_SCRIPTS = ("new", "open", "run_source", "run_line", "namespace", "script_folder")  # they would hand a script the real project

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


def _guarded(project, function):
    try:
        signature = inspect.signature(function)
    except (TypeError, ValueError):
        return function
    paths = [name for name, parameter in signature.parameters.items() if parameter.annotation is api_types.Path]
    if not paths and "font" not in signature.parameters:
        return function

    @functools.wraps(function)
    def call(*args, **kwargs):
        bound = signature.bind(*args, **kwargs)
        for name in paths:
            if name in bound.arguments and bound.arguments[name] is not None:
                bound.arguments[name] = confine(bound.arguments[name], project.script_folder)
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
