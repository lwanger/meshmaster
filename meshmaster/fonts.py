"""Fonts for text: a few free ones that come with MeshMaster, or any font file.

The bundled fonts live in meshmaster/assets/fonts, each with its SIL Open Font License. Text made from a bundled
font looks the same on every computer. A font family has up to four files (regular, bold, italic, bold italic);
a style a family lacks is shown in the nearest one it has."""
from pathlib import Path

FOLDER = Path(__file__).parent / "assets" / "fonts"
DEFAULT = "Lato"

# name -> (kind, {style: file}). Styles: "regular", "bold", "italic", "bolditalic".
FAMILIES = {
    "Lato": ("Sans serif", {"regular": "Lato-Regular.ttf", "bold": "Lato-Bold.ttf", "italic": "Lato-Italic.ttf",
                            "bolditalic": "Lato-BoldItalic.ttf"}),
    "Bricolage Grotesque": ("Sans serif", {"regular": "BricolageGrotesque-Regular.ttf",
                                           "bold": "BricolageGrotesque-Bold.ttf"}),
    "Lora": ("Serif", {"regular": "Lora-Regular.ttf", "bold": "Lora-Bold.ttf", "italic": "Lora-Italic.ttf",
                       "bolditalic": "Lora-BoldItalic.ttf"}),
    "IBM Plex Serif": ("Serif", {"regular": "IBMPlexSerif-Regular.ttf", "bold": "IBMPlexSerif-Bold.ttf",
                                 "italic": "IBMPlexSerif-Italic.ttf", "bolditalic": "IBMPlexSerif-BoldItalic.ttf"}),
    "IBM Plex Mono": ("Monospace", {"regular": "IBMPlexMono-Regular.ttf", "bold": "IBMPlexMono-Bold.ttf"}),
    "Erica One": ("Heavy display", {"regular": "EricaOne-Regular.ttf"}),
    "Nothing You Could Do": ("Handwriting", {"regular": "NothingYouCouldDo-Regular.ttf"}),
}
_FALLBACK = {"regular": ("regular",), "bold": ("bold", "regular"), "italic": ("italic", "regular"),
             "bolditalic": ("bolditalic", "bold", "italic", "regular")}


def names():
    """The names of the bundled font families, in list order."""
    return list(FAMILIES)


def style_of(name):
    """The kind of a bundled family ("Serif", "Handwriting", ...)."""
    return FAMILIES[name][0]


class Face:
    """A font as lettering uses it: the file for each of bold and italic."""

    def __init__(self, files, label):
        self._files = files  # {"regular": path, ...}
        self.label = label

    def path(self, bold=False, italic=False):
        style = "bolditalic" if bold and italic else "bold" if bold else "italic" if italic else "regular"
        for candidate in _FALLBACK[style]:
            if candidate in self._files:
                return self._files[candidate]
        return self._files["regular"]


def _split_style(key):
    """("lora", bold, italic) from "lora bold italic": style words at the end of a name."""
    words, bold, italic = key.split(), False, False
    while words and words[-1] in ("bold", "italic", "regular"):
        word = words.pop()
        bold = bold or word == "bold"
        italic = italic or word == "italic"
    return " ".join(words), bold, italic


def resolve(font=None):
    """(Face, bold, italic) for a font: a bundled family by name (case does not matter; "Lora Bold" is Lora with
    bold as the base style), or the path of a .ttf or .otf file.

    Raises:
        ValueError: when the font is neither.
    """
    if font is None:
        font = DEFAULT
    key = str(font).strip().lower()
    for name, (_, files) in FAMILIES.items():
        if name.lower() == key:
            return Face({s: FOLDER / f for s, f in files.items()}, name), False, False
    family, bold, italic = _split_style(key)
    for name, (_, files) in FAMILIES.items():
        if name.lower() == family and family != key:
            return Face({s: FOLDER / f for s, f in files.items()}, name), bold, italic
    path = Path(str(font)).expanduser()
    if path.is_file():
        return Face({"regular": path}, path.name), False, False
    raise ValueError(f"unknown font {font!r}: use one of {', '.join(names())}, or the path of a .ttf or .otf file")


def path_of(font=None):
    """The regular file of a font (see `resolve`)."""
    face, bold, italic = resolve(font)
    return face.path(bold, italic)


_loaded = {}  # (path, modified time, size) -> Font


def load(path):
    """The smlibpy Font for a font file. The file is read from the path as given (not a resolved link target), and
    a file that is not a usable font gives a ValueError that names the file and says what is needed."""
    from smlibpy.font import FontError, load_font
    path = Path(path).expanduser()
    try:
        stat = path.stat()
        key = (str(path), stat.st_mtime_ns, stat.st_size)
        if key not in _loaded:
            _loaded[key] = load_font(path.read_bytes())
        return _loaded[key]
    except OSError as error:
        raise ValueError(f"the font file {path.name} cannot be read: {error.strerror or error}") from error
    except FontError as error:
        reason = str(error).split(": ", 1)[-1]
        raise ValueError(f"{path.name} is not a font MeshMaster can use ({reason}). It must be a TrueType or "
                         "OpenType file (.ttf, .otf, .ttc or .woff). If it came from a system folder, try a copy "
                         "of the font file from another place.") from error
