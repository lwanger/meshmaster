"""Naming things in scripts: a call that takes a model, plane or group accepts the object itself, or its name as
the model list shows it. Where a call takes several, one item, a list, or nothing (None) are all fine.

`install(Project)` wraps the calls named in RESOLVING so each argument is turned into the objects before the call
runs. The calls themselves only ever see objects."""
import difflib
import fnmatch
import re
import functools
import inspect

from meshmaster.model import Group, Model, Plane

TYPES = {"model": Model, "plane": Plane, "group": Group}
ORDER = ("model", "plane", "group")

# What each call takes: {argument: (mode, kinds)}. Modes:
#   "one"    exactly one item
#   "one or none"  like "one", but None stays None
#   "many"   a list of items, one item, or None (which the call reads as "the selection")
#   "items"  like "many" but None means nothing, and a group stands for all its members (select)
MODEL, MODELS = ("one", ("model",)), ("many", ("model",))
PLANE, PLANES = ("one", ("plane",)), ("many", ("plane",))
PLANE_OR_NONE = ("one or none", ("plane",))
GROUP = ("one", ("group",))
ANY = ("many", ORDER)  # models, planes and groups, or names or patterns; None stays None (the selection)
RESOLVING = {
    "select": {"on": ("items", ORDER)},
    "select_face": {"model": MODEL}, "select_face_toward": {"model": MODEL}, "select_all_edges": {"model": MODEL}, "select_edges_of_face": {"model": MODEL},
    "select_vertex": {"model": MODEL}, "select_edge": {"model": MODEL},
    "select_edge_loop": {"model": MODEL}, "edge_loops": {"model": MODEL},
    "duplicate": {"on": ANY}, "delete": {"on": ANY}, "reduce_polygons": {"on": ANY}, "decrease": {"on": ANY}, "set_appearance": {"on": ANY}, "rename": {"item": ("one", ORDER)},
    "group": {"on": ANY}, "ungroup": {"on": ANY}, "move_to_group": {"on": ANY, "group": GROUP},
    "split": {"plane": PLANE, "on": ("many", ("model", "group"))}, "mirror": {"plane": PLANE}, "split_face": {"model": MODEL},
    "boolean": {"base": ("one", ("model", "group"))},
    "is_watertight": {"model": MODEL}, "polygon_count": {"model": MODEL}, "group_of": {"model": MODEL},
    "set_section": {"plane": PLANE}, "toggle_section": {"plane": PLANE}, "flip_section": {"plane": PLANE},
    "lay_flat": {"plane": PLANE},
    "add_photo": {"plane": PLANE_OR_NONE}, "set_photo": {"plane": PLANE}, "remove_photo": {"plane": PLANE},
    "resize_photo": {"plane": PLANE},
}


def _expects(kinds):
    words = [k for k in ORDER if k in kinds]
    return f"a {', '.join(words)} or name"


def items_of(project, kinds):
    for kind in ORDER:
        if kind in kinds:
            yield kind, {"model": project.models, "plane": project.planes, "group": project.groups}[kind]


REGEXP_CHARACTERS = set(".^$+()[]{}|\\")


def matcher(pattern):
    """A function saying whether a name fits `pattern`: a compiled regular expression, or a string that is
    a regular expression (it has regexp characters), else a wildcard pattern (* and ?). The whole name must
    match."""
    if isinstance(pattern, re.Pattern):
        return lambda name: pattern.fullmatch(name) is not None
    if any(c in REGEXP_CHARACTERS for c in pattern):
        try:
            compiled = re.compile(pattern)
        except re.error as error:
            raise ValueError(f"{pattern!r} is not a valid regular expression: {error}") from None
        return lambda name: name == pattern or compiled.fullmatch(name) is not None
    return lambda name: name == pattern or fnmatch.fnmatchcase(name, pattern)


def is_pattern(name):
    return any(c in REGEXP_CHARACTERS or c in "*?" for c in name)


def matching(project, name, kinds=ORDER):
    """Every model, plane or group (of these kinds) called `name`; if none is, those whose names fit it as a
    pattern."""
    pool = [item for _, items in items_of(project, kinds) for item in items]
    exact = [item for item in pool if item.name == name]
    if exact or not is_pattern(name):
        return exact
    fits = matcher(name)
    return [item for item in pool if fits(item.name)]


def _words(kinds):
    return "model, plane or group" if set(kinds) == set(ORDER) else " or ".join(k for k in ORDER if k in kinds)


def _missing(project, name, kinds):
    if is_pattern(name):
        return ValueError(f"Nothing matches {name!r}: no {_words(kinds)} has a name that fits.")
    every = [item.name for _, items in items_of(project, kinds) for item in items]
    close = difflib.get_close_matches(name, every, n=1, cutoff=0.6)
    hint = f" Did you mean {close[0]!r}?" if close else ""
    return ValueError(f"There is no {_words(kinds)} named {name!r}.{hint}")


def by_name(project, name, kinds=ORDER):
    """The one model, plane or group (of these kinds) called `name` (or whose name fits it as a pattern)."""
    found = matching(project, name, kinds)
    if len(found) == 1:
        return found[0]
    if found:
        raise ValueError(f"There is more than one {_words(kinds)} named {name!r}. Rename one, or use "
                         "project.find() and pick from the list.")
    raise _missing(project, name, kinds)


def one(project, value, kinds, caller):
    if isinstance(value, str):
        return by_name(project, value, kinds)
    if isinstance(value, tuple(TYPES[k] for k in kinds)):
        return value
    raise ValueError(f"{caller} expects {_expects(kinds)}, not {type(value).__name__}")


def _expand(project, name, kinds):
    found = matching(project, name, kinds)
    if not found:
        raise _missing(project, name, kinds)
    return found


def many(project, value, kinds, caller):
    """A list of items, from one item, a list, or None (an empty list)."""
    if value is None:
        return []
    if isinstance(value, str):
        return _expand(project, value, kinds)
    if isinstance(value, tuple(TYPES.values())):
        return [one(project, value, kinds, caller)]
    try:
        values = list(value)
    except TypeError:
        raise ValueError(f"{caller} expects {_expects(kinds)}, or a list of them, not {type(value).__name__}") from None
    allowed = tuple(TYPES[k] for k in kinds)
    bad = [v for v in values if not isinstance(v, (str, *allowed))]
    if bad:
        types = sorted({type(v).__name__ for v in bad})
        what = f"a list of {types[0]}" if len(bad) == len(values) and len(types) == 1 else \
            f"a list containing {', '.join(types)}"
        raise ValueError(f"{caller} expects {_expects(kinds)}, or a list of them, not {what}")
    return [item for v in values for item in (_expand(project, v, kinds) if isinstance(v, str)
                                              else [one(project, v, kinds, caller)])]


def convert(project, value, mode, kinds, caller):
    if mode == "one or none" and value is None:
        return None
    if mode in ("one", "one or none"):
        return one(project, value, kinds, caller)
    if mode == "many" and value is None:
        return None
    items = many(project, value, kinds, caller)
    if mode == "items":
        expanded = []
        for item in items:
            expanded.extend(item.members if isinstance(item, Group) else [item])
        return expanded
    return items


def _wrap(function, spec, caller):
    signature = inspect.signature(function)

    @functools.wraps(function)
    def wrapper(self, *args, **kwargs):
        bound = signature.bind(self, *args, **kwargs)
        for argument, (mode, kinds) in spec.items():
            if argument in bound.arguments:
                bound.arguments[argument] = convert(self, bound.arguments[argument], mode, kinds, caller)
        return function(*bound.args, **bound.kwargs)

    return wrapper


ON = {"translate": True, "rotate": True, "scale": True, "move_to": True, "resize_to": True,
      "center_on_origin": True, "lay_flat": True, "transform_by": True, "bend": True, "taper": True, "twist": True,
      "array": False, "array_around": False, "mirror": False, "boolean": False, "export_stl": False,
      "export_3mf": False, "export_glb": False}
# Calls that take `on=`, naming what to act on instead of the selection. True: the selection is put back
# afterward (the call only changes the models); False: the call's own selection stands (it made new models).


def _with_on(function, restore, caller):
    signature = inspect.signature(function)
    parameters = list(signature.parameters.values())
    extra = inspect.Parameter("on", inspect.Parameter.KEYWORD_ONLY, default=None)
    if parameters and parameters[-1].kind is inspect.Parameter.VAR_KEYWORD:
        parameters.insert(-1, extra)
    else:
        parameters.append(extra)

    @functools.wraps(function)
    def wrapper(self, *args, on=None, **kwargs):
        if on is None:
            return function(self, *args, **kwargs)
        targets = convert(self, on, "items", ORDER, caller)
        models = [t for t in targets if isinstance(t, TYPES["model"])]
        planes = [t for t in targets if isinstance(t, TYPES["plane"])]
        if not targets:
            raise ValueError(f"{caller}: on= names nothing to act on")
        before = (list(self.selection), list(self.plane_selection))
        self.select([*models, *planes])
        try:
            return function(self, *args, **kwargs)
        finally:
            if restore:
                self.select([*before[0], *before[1]])

    wrapper.__signature__ = signature.replace(parameters=parameters)
    return wrapper


def install(project_class):
    for name, restore in ON.items():
        setattr(project_class, name, _with_on(getattr(project_class, name), restore, f"project.{name}"))
    for name, spec in RESOLVING.items():
        setattr(project_class, name, _wrap(getattr(project_class, name), spec, f"project.{name}"))
