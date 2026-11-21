"""Fonts for text: a few free ones that come with MeshMaster, or any font file.

The bundled fonts live in meshmaster/assets/fonts, each with its SIL Open Font License. Text made from a bundled
font looks the same on every computer."""
from pathlib import Path

FOLDER = Path(__file__).parent / "assets" / "fonts"
DEFAULT = "Lato"

# (name, file, style). Order is the order of the font list.
BUNDLED = (
    ("Lato", "Lato-Regular.ttf", "Sans serif"),
    ("Bricolage Grotesque", "BricolageGrotesque-Regular.ttf", "Sans serif"),
    ("Bricolage Grotesque Bold", "BricolageGrotesque-Bold.ttf", "Sans serif, bold"),
    ("Lora", "Lora-Regular.ttf", "Serif"),
    ("Lora Bold", "Lora-Bold.ttf", "Serif, bold"),
    ("IBM Plex Mono Bold", "IBMPlexMono-Bold.ttf", "Monospace, bold"),
    ("Erica One", "EricaOne-Regular.ttf", "Heavy display"),
    ("Nothing You Could Do", "NothingYouCouldDo-Regular.ttf", "Handwriting"),
)
# Older spellings: "Lora Regular" and "Lato Regular" are the same fonts as "Lora" and "Lato".
_ALIASES = {"lora regular": "lora", "lato regular": "lato", "bricolage grotesque regular": "bricolage grotesque"}


def names():
    """The names of the bundled fonts, in list order."""
    return [name for name, _, _ in BUNDLED]


def style_of(name):
    """The kind of a bundled font ("Serif", "Handwriting", ...)."""
    return next(style for n, _, style in BUNDLED if n == name)


def path_of(font=None):
    """The file of a font: a bundled font by name (case does not matter), or a path to a .ttf/.otf file.

    Raises:
        ValueError: when the font is neither.
    """
    if font is None:
        font = DEFAULT
    key = _ALIASES.get(str(font).strip().lower(), str(font).strip().lower())
    for name, file, _ in BUNDLED:
        if name.lower() == key:
            return FOLDER / file
    path = Path(str(font)).expanduser()
    if path.is_file():
        return path
    raise ValueError(f"unknown font {font!r}: use one of {', '.join(names())}, or the path of a .ttf or .otf file")


def lettering(text, font=None, size=10.0, thickness=2.0):
    """The mesh of flat lettering: letters on z = 0, centered on x and y, `thickness` tall.

    Raises:
        ValueError: for empty text, a size or thickness that is not positive, an unknown font, a character the
            font lacks, or a glyph the geometry kernel cannot build.
    """
    import smlibpy
    if not isinstance(text, str) or not text.strip():
        raise ValueError("text must not be empty")
    if not size > 0:
        raise ValueError("size must be more than 0 (the height of capital letters)")
    if not thickness > 0:
        raise ValueError("thickness must be more than 0")
    path = path_of(font)
    try:
        part = smlibpy.Text(text, float(size), font=str(path)).extrude(float(thickness))
        return part.mesh(angle=10)
    except (smlibpy.ModelingError, smlibpy.KernelError) as error:
        raise ValueError(f"the text could not be made with this font: {error}") from error
