"""Model display colors: reading a color as a person or a script writes it, and the named presets.

A color is (red, green, blue), each a whole number from 0 to 255. 3MF and GLB exports carry the colors; STL cannot."""
import re

BASIC = (
    ("red", (220, 50, 47)),
    ("orange", (240, 140, 30)),
    ("yellow", (240, 210, 40)),
    ("green", (60, 170, 70)),
    ("teal", (40, 160, 160)),
    ("blue", (50, 100, 220)),
    ("purple", (140, 70, 190)),
    ("pink", (230, 120, 170)),
    ("brown", (140, 90, 50)),
    ("white", (255, 255, 255)),
    ("gray", (128, 128, 128)),
    ("black", (20, 20, 20)),
)

_NAMED = {name: rgb for name, rgb in BASIC}
_NAMED.update({"grey": _NAMED["gray"]})


def parse(value):
    """The (red, green, blue) for `value`: three whole numbers 0 to 255, "#rrggbb", or a color name such as
    "red" (see BASIC). Raises ValueError for anything else."""
    if isinstance(value, str):
        text = value.strip()
        if re.fullmatch(r"#?[0-9a-fA-F]{6}", text):
            text = text.lstrip("#")
            return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))
        if text.lower() in _NAMED:
            return _NAMED[text.lower()]
        raise ValueError(f"{value!r} is not a color: give (red, green, blue) from 0 to 255, \"#rrggbb\" or a color "
                         "name such as \"red\".")
    try:
        parts = list(value)
        good = (len(parts) == 3 and not any(isinstance(p, (bool, str)) for p in parts)
                and all(float(p) == int(p) and 0 <= int(p) <= 255 for p in parts))
    except (TypeError, ValueError, OverflowError):
        good = False
    if not good:
        raise ValueError(f"{value!r} is not a color: give three whole numbers from 0 to 255, "
                         "for example (255, 0, 0) for red.")
    return tuple(int(p) for p in parts)


def opacity(value):
    """`value` as an opacity from 0.0 (invisible) to 1.0 (solid). Raises ValueError outside that."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"opacity must be a number from 0 to 1, not {value!r}") from None
    if isinstance(value, bool) or not 0.0 <= number <= 1.0:
        raise ValueError(f"opacity must be a number from 0 to 1, not {value!r}")
    return number


def hex_of(rgb):
    """"#rrggbb" for (red, green, blue)."""
    return "#{:02x}{:02x}{:02x}".format(*rgb)
