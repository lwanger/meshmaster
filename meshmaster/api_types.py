"""The types the script calls are written with (PEP 484), and how the help says them in words.

An alias made with Annotated carries its wording, so `Items` is shown as "model, plane or group, a name or
pattern, or a list of them", and a plain `float` as "number"."""
import os
import typing
from typing import Annotated, Literal, Optional, Sequence, Union, get_args, get_origin

from meshmaster.model import Group, Model, Plane

Item = Annotated[Union[Model, Plane, Group, str], "model, plane or group, or its name or pattern"]
Items = Annotated[Union[Model, Plane, Group, str, Sequence[Union[Model, Plane, Group, str]]],
                  "model, plane or group, a name or pattern, or a list of them"]
Models = Annotated[Union[Model, Group, str, Sequence[Union[Model, Group, str]]],
                   "model or group, a name or pattern, or a list of them"]
ModelOrName = Annotated[Union[Model, str], "model, or its name"]
PlaneOrName = Annotated[Union[Plane, str], "plane, or its name"]
GroupOrName = Annotated[Union[Group, str], "group, or its name"]
Point = Annotated[Sequence[float], "a point (x, y, z)"]
Direction = Annotated[Sequence[float], "a direction (x, y, z)"]
Side = Annotated[Union[str, Sequence[float]], "top, bottom, front, back, left or right, or a direction (x, y, z)"]
About = Annotated[Union[None, Literal["middle", "origin"], Sequence[float]],
                  'None or "middle" (the middle of what is acted on), "origin", or a point (x, y, z)']
Axis = Annotated[Literal["x", "y", "z"], '"x", "y" or "z"']
Count3 = Annotated[Union[int, Sequence[int]], "whole number (along x), or (x, y, z) numbers"]
Hold = Literal["start", "end", "middle"]
Curve = Literal["straight", "smooth", "bulge", "hollow"]
Ease = Literal["straight", "smooth"]
View = Literal["front", "back", "left", "right", "top", "bottom"]
Path = Annotated[Union[str, os.PathLike], "file path (text)"]
Color = Annotated[Union[str, Sequence[int]], '(red, green, blue) from 0 to 255, "#rrggbb", a color name, or "default"']

_WORDS = {float: "number", int: "whole number", str: "text", bool: "true or false", type(None): "None"}


def words(annotation) -> str:
    """The annotation in plain words, as the help shows it. An alias made with Annotated says its own."""
    if annotation is typing.Any or annotation is None:
        return "anything"
    if get_origin(annotation) is Annotated:
        for note in get_args(annotation)[1:]:
            if isinstance(note, str):
                return note
        return words(get_args(annotation)[0])
    origin = get_origin(annotation)
    if origin is Literal:
        quoted = [repr(a).replace("'", '"') for a in get_args(annotation)]
        return ", ".join(quoted[:-1]) + (" or " if len(quoted) > 1 else "") + quoted[-1]
    if origin is Union:
        parts = get_args(annotation)
        rest = [p for p in parts if p is not type(None)]
        text = " or ".join(words(p) for p in rest)
        return text + (", or None" if len(rest) < len(parts) else "")
    if origin in (list, Sequence, typing.Sequence, tuple):
        inner = get_args(annotation)
        return f"a list of {words(inner[0])}" if inner else "a list"
    if origin is dict or annotation is dict:
        return "a dict"
    return _WORDS.get(annotation, getattr(annotation, "__name__", str(annotation)))
