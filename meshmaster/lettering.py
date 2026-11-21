"""Lettering as a solid: lines of text with **bold** and *italic*, aligned, standing facing one of the standard views.

No Qt and no Project: `make` returns a Mesh. Letters are made from font outlines by smlibpy (exact curves, then
meshed), one piece per run of one style, fused so letters that touch become one solid."""
import math
from functools import reduce

import numpy as np
import smlibpy
from smlibpy import Align, KernelError, Mesh, ModelingError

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


def place_on_face(center, normal, offset=0.0, shift=(0.0, 0.0)):
    """(facing matrix, position) for text on a face: its middle is `shift` (across, up) from the face center, and the
    back of the letters is `offset` along the outward normal from the face. Pass them to `make` as facing and
    position."""
    frame = face_frame(normal)
    unit = frame[:, 2]
    position = (np.asarray(center, dtype=float) + unit * float(offset)
                + frame[:, 0] * float(shift[0]) + frame[:, 1] * float(shift[1]))
    return frame, position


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


CURVES = ("outward", "inward")


def face_frame(normal):
    """The 3 x 3 matrix (columns: across, up, outward) for text lying on a face with this outward normal, reading
    upright: up is the world's +Z projected onto the face, or +Y on a face that looks straight up or down.

    Across is up x normal, so the text reads left to right seen from outside the face (the same as the standard
    facings: a front face gives across +X, up +Z)."""
    n = np.asarray(normal, dtype=float)
    n = n / np.linalg.norm(n)
    up = np.array([0.0, 0.0, 1.0]) - n[2] * n
    if np.linalg.norm(up) < 1e-6:
        up = np.array([0.0, 1.0, 0.0]) - n[1] * n
    up = up / np.linalg.norm(up)
    return np.column_stack([np.cross(up, n), up, n])


def _bend(part, depth, radius, angle, curve):
    """The part bent around a cylinder, and what `_arc_to_origin` needs to put the middle of the arc on the origin.
    Outward: the letters stand on the outside (the cylinder is behind the text); inward: on the inside (the
    cylinder is in front of it). The bend keeps the start of the text where it is and runs the arc from there."""
    box = part.bbox()
    length = box.max.x - box.min.x
    start = box.min.x
    if angle is not None:
        radius = length / math.radians(angle)
    else:
        angle = math.degrees(length / radius)
    if angle >= 360:
        raise ValueError(f"the text is {length:.4g} long: on a radius of {radius:.4g} it would wrap {angle:.0f} "
                         "degrees. Use a bigger radius, a smaller size or less text")
    if curve == "inward" and radius <= depth:
        raise ValueError(f"radius must be more than the depth ({depth:.4g}) for text on the inside of a curve")
    plane = smlibpy.Plane((start, 0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    bent = smlibpy.bend(part, angle if curve == "inward" else -angle, radius=radius, plane=plane,
                        start=0.0, end=length)
    return bent, (curve, radius, math.radians(angle), start)


def _arc_to_origin(v, arc):
    """Turn and move bent vertices (columns u, v, w) so the middle of the arc is at u = 0, w = 0 with the text
    running along u there, the cylinder's axis lying along v at w = -radius (outward) or +radius (inward)."""
    curve, radius, alpha, start = arc
    sign = 1.0 if curve == "outward" else -1.0
    centre_w = -radius if curve == "outward" else radius
    u, w = v[:, 0] - start, v[:, 2] - centre_w
    a = sign * alpha / 2  # outward: counterclockwise in (u, w); inward: clockwise
    c, s = math.cos(a), math.sin(a)
    v[:, 0] = c * u - s * w
    v[:, 2] = s * u + c * w + centre_w


def _rigid_fit(before, after):
    """The rotation matrix R and translation t with after = before @ R.T + t, for two sets of the same points
    (Kabsch). The lettering is only ever moved and turned after it is made, so the fit is exact."""
    a, b = before.mean(axis=0), after.mean(axis=0)
    u, _, vt = np.linalg.svd((before - a).T @ (after - b))
    sign = np.sign(np.linalg.det(vt.T @ u.T))
    rotation = vt.T @ np.diag([1.0, 1.0, sign]) @ u.T
    return rotation, b - rotation @ a


def make(*args, **kwargs):
    """The Mesh of lettering; see `build` for the arguments."""
    return build(*args, **kwargs)[0]


def build(text, font=None, size=10.0, depth=2.0, align="center", facing="front", position=(0.0, 0.0, 0.0), spin=0.0,
          line_spacing=1.5, radius=None, angle=None, curve="outward", want_part=False):
    """(Mesh, arc) of lettering: the arc is (radius, angle in degrees) for curved text, else None. See
    Project.add_text for what the arguments mean. With want_part, (Mesh, arc, Part): the exact solid of the
    lettering, in place.

    Raises:
        ValueError: for empty text, a size, depth or line_spacing that is not positive, an unknown align, facing,
            curve or font, a radius or angle that does not fit, a character the font lacks, or a glyph the geometry
            kernel cannot build.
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
    if isinstance(facing, str):
        if facing not in _FACINGS:
            raise ValueError(f"facing must be one of {', '.join(FACINGS)}")
        turn = np.array(_FACINGS[facing], dtype=float)
    else:  # a 3 x 3 matrix whose columns are where the text's across, up and outward directions point
        turn = np.asarray(facing, dtype=float)
        if turn.shape != (3, 3):
            raise ValueError(f"facing must be one of {', '.join(FACINGS)} or a 3 x 3 matrix")
    if curve not in CURVES:
        raise ValueError(f"curve must be one of {', '.join(CURVES)}")
    if radius is not None and angle is not None:
        raise ValueError("give a radius or an angle for curved text, not both")
    if radius is not None and not radius > 0:
        raise ValueError("radius must be more than 0")
    if angle is not None and not 0 < angle < 360:
        raise ValueError("angle must be more than 0 and less than 360 degrees")
    curved = radius is not None or angle is not None
    face, base_bold, base_italic = fonts.resolve(font)
    lines = parse(text)
    step = line_spacing * size
    pieces, widths = [], []
    try:
        for row, runs in enumerate(lines):
            x, line_pieces = 0.0, []
            for string, bold, italic in runs:
                path = str(face.path(bold or base_bold, italic or base_italic))
                loaded = fonts.load(path)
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
        part = flat.extrude(float(depth))
        arc = None
        if curved:
            part, arc = _bend(part, float(depth), radius, angle, curve)
        mesh = part.mesh(angle=_ANGLE)
    except (ModelingError, KernelError) as error:
        raise ValueError(f"the text could not be made with this font: {error}") from error
    top, bottom = size, -(len(lines) - 1) * step
    v = np.asarray(mesh.vertices, dtype=float).copy()
    local = v.copy()
    v[:, 1] -= (top + bottom) / 2  # the block centered up the page
    if arc is not None:
        _arc_to_origin(v, arc)  # curved text: the middle of the arc on the origin
    if spin:
        a = math.radians(spin)
        c, s = math.cos(a), math.sin(a)
        v[:, 0], v[:, 1] = c * v[:, 0] - s * v[:, 1], s * v[:, 0] + c * v[:, 1]
    v = v @ turn.T + np.asarray(position, dtype=float)
    shown = None if arc is None else (arc[1], math.degrees(arc[2]))
    result = Mesh(v, np.asarray(mesh.triangles))
    if not want_part:
        return result, shown
    rotation, offset = _rigid_fit(local, v)
    plane = smlibpy.Plane(tuple(offset), x_dir=tuple(rotation[:, 0]), z_dir=tuple(rotation[:, 2]))
    return result, shown, part.moved(smlibpy.Location(plane))
