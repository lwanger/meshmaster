"""Lettering as a solid: lines of text with **bold** and *italic*, aligned, standing facing one of the standard views.

No Qt and no Project: `make` returns a Mesh. Letters are made from font outlines by smlibpy (exact curves, then
meshed), one piece per run of one style, fused so letters that touch become one solid."""
import math
from functools import reduce

import numpy as np
import smlibpy
from smlibpy import Align, KernelError, Mesh, ModelingError
from smlibpy.font import load_font

from meshmaster import fonts

ALIGNS = ("left", "center", "right")
# facing -> rows of the matrix taking the lettering's own axes (u across the line, v up the page, w out of the
# page toward the reader) to the model's X, Y, Z. Each is a pure turn (determinant 1), so triangles keep their winding.
_FACINGS = {
    "front": ((1, 0, 0), (0, 0, -1), (0, 1, 0)),    # camera at -Y, up is +Z: reads along +X, text stands out toward -Y
    "back": ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
    "left": ((0, 0, -1), (-1, 0, 0), (0, 1, 0)),
    "right": ((0, 0, 1), (1, 0, 0), (0, 1, 0)),
    "top": ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
    "bottom": ((-1, 0, 0), (0, 1, 0), (0, 0, -1)),
}
FACINGS = tuple(_FACINGS)
_ANGLE = 10.0  # degrees between neighboring triangles on curved letters


def parse(text):
    """Lines of runs from text with markup: **bold**, *italic*, ***both***; \\* is a plain star. Each line is a
    list of (string, bold, italic). A star that opens nothing (no closing star, or a space after it) is plain."""
    return [_merge(_parse_line(line, False, False)) for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]


def _merge(runs):
    merged = []
    for string, bold, italic in runs:
        if merged and merged[-1][1:] == (bold, italic):
            merged[-1] = (merged[-1][0] + string, bold, italic)
        elif string:
            merged.append((string, bold, italic))
    return merged


def _parse_line(line, bold, italic):
    runs, plain, i = [], "", 0

    def flush():
        nonlocal plain
        if plain:
            runs.append((plain, bold, italic))
            plain = ""
    while i < len(line):
        ch = line[i]
        if ch == "\\" and i + 1 < len(line) and line[i + 1] in "*\\":
            plain += line[i + 1]
            i += 2
        elif ch == "*":
            n = 1
            while i + n < len(line) and line[i + n] == "*":
                n += 1
            end = _closing(line, i + n, n) if n <= 3 and i + n < len(line) and not line[i + n].isspace() else None
            if end is None:
                plain += line[i:i + n]
                i += n
            else:
                flush()
                runs += _parse_line(line[i + n:end], bold or n >= 2, italic or n in (1, 3))
                i = end + n
        else:
            plain += ch
            i += 1
    flush()
    return runs


def _closing(line, start, n):
    """The index of a run of exactly n stars at or after start, with a non-space before it."""
    j = start
    while j < len(line):
        if line[j] == "\\":
            j += 2
            continue
        if line[j] == "*":
            k = j
            while k < len(line) and line[k] == "*":
                k += 1
            if k - j == n and j > start and not line[j - 1].isspace():
                return j
            j = k
        else:
            j += 1
    return None


def _advance(font, run, size):
    """How far a run moves the pen, in mm: advances and kerning, as the sketch of the run lays them out."""
    scale = size / font.cap_height
    gids = []
    for ch in run:
        g = font.glyph_index(ch)
        if g is None:
            raise ValueError(f"the font {font.name} has no glyph for {ch!r} (U+{ord(ch):04X})")
        gids.append(g)
    total = sum(font.advance(g) for g in gids)
    for a, b in zip(gids, gids[1:]):
        pair = font.kerning(a, b)
        total += pair.advance1 + pair.advance2
    return total * scale


def make(text, font=None, size=10.0, depth=2.0, align="center", facing="front", position=(0.0, 0.0, 0.0), spin=0.0,
         line_spacing=1.5):
    """The Mesh of lettering. See Project.add_text for what the arguments mean.

    Raises:
        ValueError: for empty text, a size, depth or line_spacing that is not positive, an unknown align, facing or
            font, a character the font lacks, or a glyph the geometry kernel cannot build.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("text must not be empty")
    if not size > 0:
        raise ValueError("size must be more than 0 (the height of capital letters)")
    if not depth > 0:
        raise ValueError("depth must be more than 0")
    if not line_spacing > 0:
        raise ValueError("line_spacing must be more than 0 (a multiple of size)")
    if align not in ALIGNS:
        raise ValueError(f"align must be one of {', '.join(ALIGNS)}")
    if facing not in _FACINGS:
        raise ValueError(f"facing must be one of {', '.join(FACINGS)}")
    face, base_bold, base_italic = fonts.resolve(font)
    lines = parse(text)
    step = line_spacing * size
    pieces, widths = [], []
    try:
        for row, runs in enumerate(lines):
            x, line_pieces = 0.0, []
            for string, bold, italic in runs:
                path = str(face.path(bold or base_bold, italic or base_italic))
                loaded = load_font(path)
                if string.strip():
                    sketch = smlibpy.Text(string, float(size), font=loaded, align=Align.MIN)
                    line_pieces.append((x, sketch))
                x += _advance(loaded, string, size)
            widths.append(x)
            pieces.append(line_pieces)
        if not any(pieces):
            raise ValueError("text must not be empty")
        sketches = []
        for row, line_pieces in enumerate(pieces):
            shift = {"left": 0.0, "center": -widths[row] / 2, "right": -widths[row]}[align]
            for x, sketch in line_pieces:
                sketches.append(sketch.translate(x + shift, -row * step))
        flat = reduce(lambda a, b: a.fuse(b), sketches)
        mesh = flat.extrude(float(depth)).mesh(angle=_ANGLE)
    except (ModelingError, KernelError) as error:
        raise ValueError(f"the text could not be made with this font: {error}") from error
    top, bottom = size, -(len(lines) - 1) * step
    v = np.asarray(mesh.vertices, dtype=float).copy()
    v[:, 1] -= (top + bottom) / 2  # the block centered up the page
    if spin:
        a = math.radians(spin)
        c, s = math.cos(a), math.sin(a)
        v[:, 0], v[:, 1] = c * v[:, 0] - s * v[:, 1], s * v[:, 0] + c * v[:, 1]
    v = v @ np.array(_FACINGS[facing], dtype=float).T + np.asarray(position, dtype=float)
    return Mesh(v, np.asarray(mesh.triangles))
