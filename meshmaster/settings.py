"""The user's settings, kept in a JSON file in their folder. No Qt in here, so it is easy to test.

Code reads `settings.get().<field>` at the moment it needs a value, never at import time."""
import json
import math
import os
import sys
import tempfile
from dataclasses import dataclass, fields, replace
from pathlib import Path

UNITS = ("millimeter", "centimeter", "inch")
EXPORT_FORMATS = (("binary", "STL, for one-color printing"), ("3mf", "3MF, for color printing"),
                  ("glb", "GLB, for viewing and sharing"), ("text", "STL, as text"))
# What `--save` and an assistant can write besides a project, by the file's ending: the Project call that writes it.
SAVE_EXPORTS = {".stl": "export_stl", ".3mf": "export_3mf", ".glb": "export_glb"}
SAVE_KINDS = ".meshmaster, .stl, .3mf or .glb"
VERSION = 2  # written in the file, so load knows which defaults it was saved under


@dataclass
class Settings:
    default_unit: str = "millimeter"        # unit of a new project
    import_unit: str = "ask"                # "ask", or the unit STL files are read in
    export_format: str = "binary"           # "binary" or "text" (both STL), "3mf" or "glb"
    export_unit: str = "project"            # "project" (the project's unit), or a unit
    last_export_folder: str = ""            # where the last export went; empty until there is one
    size_warning_mb: int = 25
    boolean_warning_triangles: int = 100_000
    shape_segments: int = 32
    single_triangle_picking: bool = False
    single_triangle_above: int = 2_000_000
    key_turn_degrees: float = 5.0
    key_pan_pixels: int = 40
    key_zoom_factor: float = 0.9
    length_decimals: int = 2
    angle_decimals: int = 1
    snap_move: float = 1.0                  # Ctrl while dragging: move in steps of this, in the project's unit
    snap_degrees: float = 15.0              # ... turn in steps of this many degrees
    snap_scale: float = 0.1                 # ... scale in steps of this factor
    array_in_group: bool = False            # the Array tool: put the originals and copies in a new group
    section_caps: bool = True               # cap the cut of a section view, so solids do not look hollow
    theme: str = "light"
    assistant_place: str = ""               # where the Assistant panel was put and its size, as Qt describes it
    assistant_backend: str = "claude_code"  # "claude_code" (your Claude Code) or "api" (an Anthropic API key)
    assistant_command: str = ""             # how to start Claude Code for the Assistant panel; empty finds `claude`
    assistant_model: str = "haiku"          # the model to ask for (fast and cheap); empty means Claude Code's own choice
    assistant_max_turns: int = 30           # most steps (commands run) one request may take
    assistant_budget_usd: float = 2.0       # most one request may spend (Claude Code)
    assistant_max_tokens: int = 400_000     # most tokens one request may use (API key)
    assistant_notice_accepted: bool = False  # the person has read that requests go to Anthropic
    assistant_photo_accepted: bool = False  # ... and that a photo in a marked-up view goes with it
    mark_color: str = ""                    # the ink new marks are drawn in, #rrggbb; empty means the usual one
    script_time_limit: float = 60.0         # seconds a script may run before it is stopped; 0 means no limit


# Keys that may only hold one of a few words.
CHOICES = {
    "default_unit": UNITS,
    "import_unit": ("ask",) + UNITS,
    "export_format": ("binary", "3mf", "glb", "text"),
    "export_unit": ("project",) + UNITS,
    "theme": ("light", "dark", "system"),
    "assistant_backend": ("claude_code", "api"),
}
# The smallest value each number may have; anything below it counts as a bad value.
MINIMUMS = {
    "size_warning_mb": 0, "boolean_warning_triangles": 0, "shape_segments": 3, "single_triangle_above": 0,
    "key_turn_degrees": 0, "key_pan_pixels": 0, "key_zoom_factor": 0.01, "length_decimals": 0,
    "snap_move": 0.0001, "snap_degrees": 0.01, "snap_scale": 0.001,
    "angle_decimals": 0, "assistant_max_turns": 1, "assistant_budget_usd": 0.01, "assistant_max_tokens": 1000,
    "script_time_limit": 0,
}


def _good(name, default, value):
    """The value if it is acceptable for this key, else None."""
    if isinstance(default, bool):
        return value if isinstance(value, bool) else None
    if isinstance(default, str) and name not in CHOICES:  # free text, such as a folder
        return value if isinstance(value, str) else None
    if isinstance(default, str):
        return value if isinstance(value, str) and value in CHOICES[name] else None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(default, int):
        if not isinstance(value, int):
            return None
    else:
        value = float(value)
        if not math.isfinite(value):
            return None
    return value if value >= MINIMUMS[name] else None


def default_path():
    override = os.environ.get("MESHMASTER_SETTINGS")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "MeshMaster" / "settings.json"


def load(path=None):
    """The settings in the file. A missing or unreadable file, or a bad value in it, gives the defaults."""
    path = Path(path) if path is not None else default_path()
    result = Settings()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):  # missing, unreadable, or not JSON (UnicodeDecodeError is a ValueError)
        return result
    if not isinstance(data, dict):
        return result
    if "version" not in data and data.get("script_time_limit") == 30:
        # Every setting is saved, changed or not, so this is most likely the old default and not a choice.
        del data["script_time_limit"]
    for field in fields(Settings):
        if field.name in data:
            value = _good(field.name, getattr(result, field.name), data[field.name])
            if value is not None:
                setattr(result, field.name, value)
    return result


def save(settings, path=None):
    """Write the settings as readable JSON. The file is written beside its final place and then moved
    over it, so a crash never leaves half a file."""
    path = Path(path) if path is not None else default_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {f.name: getattr(settings, f.name) for f in fields(Settings)}
    text = json.dumps(data | {"version": VERSION}, indent=2, sort_keys=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(text + "\n")
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


current = None


def get():
    """The settings in use. Loaded from the file the first time they are asked for."""
    global current
    if current is None:
        current = load()
    return current


def set_current(settings):
    global current
    current = settings


def reset():
    """Forget the loaded settings; the next get() loads them again."""
    global current
    current = None


def update(**changes):
    """Change some settings in use and save them. A file that cannot be written is not an error: the change
    still holds until the app closes."""
    set_current(replace(get(), **changes))
    try:
        save(current)
    except OSError:
        pass
