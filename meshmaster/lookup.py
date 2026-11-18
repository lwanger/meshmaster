"""Naming things in scripts: a call that takes a model, plane or group accepts the object itself, or its name as
the model list shows it. Where a call takes several, one item, a list, or nothing (None) are all fine.

`install(Project)` wraps the calls named in RESOLVING so each argument is turned into the objects before the call
runs. The calls themselves only ever see objects."""
import difflib
import functools
import inspect

from meshmaster.model import Group, Model, Plane

TYPES = {"model": Model, "plane": Plane, "group": Group}
ORDER = ("model", "plane", "group")

# What each call takes: {argument: (mode, kinds)}. Modes:
#   "one"    exactly one item
#   "many"   a list of items, one item, or None (which the call reads as "the selection")
#   "items"  like "many" but None means nothing, and a group stands for all its members (select)
MODEL, MODELS = ("one", ("model",)), ("many", ("model",))
PLANE, PLANES = ("one", ("plane",)), ("many", ("plane",))
GROUP = ("one", ("group",))
RESOLVING = {
    "select": {"models": ("items", ORDER)},
    "select_items": {"models": MODELS, "planes": PLANES},
    "select_planes": {"planes": PLANES},
    "select_face": {"model": MODEL}, "select_vertex": {"model": MODEL}, "select_edge": {"model": MODEL},
    "duplicate": {"models": MODELS}, "delete": {"models": MODELS},
    "group": {"models": MODELS}, "ungroup_models": {"models": MODELS},
    "split": {"plane": PLANE, "models": MODELS}, "mirror": {"plane": PLANE}, "split_face": {"model": MODEL},
    "boolean": {"base": ("one", ("model", "group"))},
    "rename_model": {"model": MODEL}, "hide": {"model": MODEL}, "show": {"model": MODEL},
    "is_watertight": {"model": MODEL}, "polygon_count": {"model": MODEL}, "set_wireframe": {"model": MODEL},
    "group_of": {"model": MODEL}, "remove_from_group": {"model": MODEL},
    "move_to_group": {"model": MODEL, "group": GROUP},
    "rename_plane": {"plane": PLANE}, "set_plane_hidden": {"plane": PLANE}, "set_planes_hidden": {"planes": PLANES},
    "delete_planes": {"planes": PLANES}, "duplicate_planes": {"planes": PLANES},
    "set_section": {"plane": PLANE}, "toggle_section": {"plane": PLANE}, "flip_section": {"plane": PLANE},
    "lay_flat": {"plane": PLANE},
    "rename_group": {"group": GROUP}, "set_group_wireframe": {"group": GROUP}, "delete_group": {"group": GROUP},
    "duplicate_group": {"group": GROUP}, "ungroup": {"group": GROUP},
}


def _expects(kinds):
    words = [k for k in ORDER if k in kinds]
    return f"a {', '.join(words)} or name"


def items_of(project, kinds):
    for kind in ORDER:
        if kind in kinds:
            yield kind, {"model": project.models, "plane": project.planes, "group": project.groups}[kind]


def by_name(project, name, kinds=ORDER):
    """The one model, plane or group (of these kinds) called `name`."""
    found = [item for _, items in items_of(project, kinds) for item in items if item.name == name]
    if len(found) == 1:
        return found[0]
    words = "model, plane or group" if set(kinds) == set(ORDER) else " or ".join(k for k in ORDER if k in kinds)
    if found:
        raise ValueError(f"There is more than one {words} named {name!r}. Rename one, or use "
                         "project.find() and pick from the list.")
    every = [item.name for _, items in items_of(project, kinds) for item in items]
    close = difflib.get_close_matches(name, every, n=1, cutoff=0.6)
    hint = f" Did you mean {close[0]!r}?" if close else ""
    raise ValueError(f"There is no {words} named {name!r}.{hint}")


def one(project, value, kinds, caller):
    if isinstance(value, str):
        return by_name(project, value, kinds)
    if isinstance(value, tuple(TYPES[k] for k in kinds)):
        return value
    raise ValueError(f"{caller} expects {_expects(kinds)}, not {type(value).__name__}")


def many(project, value, kinds, caller):
    """A list of items, from one item, a list, or None (an empty list)."""
    if value is None:
        return []
    if isinstance(value, (str, *TYPES.values())):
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
    return [one(project, v, kinds, caller) for v in values]


def convert(project, value, mode, kinds, caller):
    if mode == "one":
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


def install(project_class):
    for name, spec in RESOLVING.items():
        setattr(project_class, name, _wrap(getattr(project_class, name), spec, f"project.{name}"))
