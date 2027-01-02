# Step 3 of 15. The hair: a soft mass that falls to the shoulders and flips out, with a few broad, gentle waves.
project.set_unit("millimeter")
SKIN, HAIR, GOLD, PINK, RED = "#e9b896", "#8f877c", "#c79a36", "#e3a3c4", "#8e1b3a"
NAVY, SHOE, ORANGE, WHITE, INK = "#23242c", "#c9cdd1", "#f79a35", "#fbf8f2", "#1d1a1e"


FINE = 1                # larger makes quick, rougher drafts


def blob(at, size, color=SKIN, turn=(), seg=40):
    """A sphere stretched to `size`, turned, with its middle at `at`."""
    shape = project.add_shape("sphere", diameter=10, segments=seg)
    project.resize_to(x=size[0], y=size[1], z=size[2], keep_proportions=False, on=shape)
    project.move_to(x=0, y=0, z=0, on=shape)
    for axis, degrees in turn:
        project.rotate(axis, degrees, about="origin", on=shape)
    project.translate(x=at[0], y=at[1], z=at[2], on=shape)
    project.set_appearance(shape, color=color)
    return shape


def limb(a, b, thick, thin, color=SKIN, seg=20):
    """A round-ended limb from a to b: a capsule, tapered from `thick` to `thin`."""
    v = [b[k] - a[k] for k in range(3)]
    long = math.sqrt(sum(c * c for c in v))
    shape = project.add_shape("capsule", diameter=thick, length=long + thick, segments=seg)
    if abs(thin - thick) > .01:
        project.taper(thin / thick, axis="z", on=shape)
    d = [c / long for c in v]                                  # the way it points, and two directions across it
    u = [d[2], 0, -d[0]] if abs(d[1]) < .9 else [0, d[2], -d[1]]
    n = math.sqrt(sum(c * c for c in u))
    u = [c / n for c in u]
    w = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
    r = thick / 2                                              # the capsule starts with its bottom on z = 0
    project.transform_by([[u[k], w[k], d[k], a[k] - r * d[k]] for k in range(3)] + [[0, 0, 0, 1]], on=shape)
    project.set_appearance(shape, color=color)
    return shape


def curve(points, steps=3):
    """Points along a smooth curve through `points` (each can carry a thickness as its last number)."""
    p = [[2 * a - b for a, b in zip(points[0], points[1])]] + [list(q) for q in points]
    p.append([2 * a - b for a, b in zip(points[-1], points[-2])])
    out = []
    for i in range(1, len(p) - 2):
        for k in range(steps):
            t = k / steps
            out.append([.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                        for a, b, c, d in zip(p[i - 1], p[i], p[i + 1], p[i + 2])])
    return out + [list(points[-1])]


def rope(points, color=SKIN, steps=3, seg=16):
    """A smooth rope through points (x, y, z, thickness), as a chain of tapered capsules."""
    q = curve(points, steps)
    return [limb(q[i][:3], q[i + 1][:3], q[i][3], q[i + 1][3], color, seg) for i in range(len(q) - 1)]


def melt(parts, name, color, blend, detail, keep=None):
    """Join parts into one smooth skin with Decrease, then thin out its triangles."""
    out = project.decrease(blend=blend, on=parts, detail=detail * FINE)
    if keep:
        project.reduce_polygons(on=out, keep=keep, tolerance=.06)
    project.rename(out, name)
    project.set_appearance(out, color=color)
    return out


def both(points):
    """The same points on the other side."""
    return [(-p[0],) + tuple(p[1:]) for p in points]


CX, CY, CZ, A, B, C = 0, 3, 86, 14.2, 15, 17                 # the head under the hair


def fall(around, start, sink, thick, wave, steps, seg, flip=0):
    """Hair from the part at y = start, over the head and down, `around` degrees from straight ahead. `wave` swings it from side to side."""
    points = []
    for u, size in ((80, .7), (56, .95), (30, 1), (5, 1)):
        q, r = math.radians(around + wave * math.sin(u / 11)), math.radians(u)
        x = (A - sink) * math.cos(r) * math.sin(q)
        y = (start - CY) * math.sin(r) ** 3 - (B - sink) * math.cos(r) * math.cos(q) * (1 - .35 * math.sin(r))
        points.append((CX + x, CY + y, CZ + (C - sink) * math.sqrt(max(0, 1 - (x / A) ** 2 - (y / B) ** 2)) if u > 10 else CZ + 1.4, thick * size))
    for z, out, size in ((80.5, 14.9, 1), (75, 15.3, 1), (70.6, 16.2, 1), (67 + flip, 17.8, .95), (66.2 + 1.6 * flip, 19.9 + flip, .55)):
        q = math.radians(around + wave * math.sin((z - 86) / 2.6))
        points.append((CX + (out - sink) * math.sin(q), CY - (out + .6 - sink) * math.cos(q), z, thick * size))
    return rope(points, HAIR, steps, seg)


parts = [blob((CX, CY + .6, CZ - .5), (2 * A + 1, 2 * B, 2 * C + 1.5), HAIR, seg=64), blob((0, 7.4, 75), (28, 17, 20), HAIR, seg=48)]
for s in (-1, 1):
    side = [(s * 1.5, -10.2, 99.2, 4.6), (s * 5.6, -10.6, 98.2, 6), (s * 10, -8.9, 93.8, 6.4), (s * 12.9, -5.8, 88, 6.2), (s * 14, -3.9, 82, 6),
            (s * 13.9, -3.7, 76.5, 6), (s * 15, -4.6, 71.3, 6.2), (s * 17.4, -5.6, 68, 5.4), (s * 20.3, -6.2, 68.4, 3.2)]
    parts += rope(side, HAIR, 3, 20)                                                  # frames the face
    parts += rope([(x - s * .6, y + 3.6, z + .8, t) for x, y, z, t in side[:-2]], HAIR, 2, 16)
    for k in range(12):                                                                # the mass
        parts += fall(s * (80 + 9 * k), -3 + 1.05 * k, 2.4, 7.4, 0, 1, 14)
    for k in range(4):                                                                # broad waves on top of it
        parts += fall(s * (84 + 27 * k), -4 + 3.6 * k, 1.9, 7.4, s * 2, 2, 16, .35)
melt(parts, "Phoebe hair", HAIR, 1.6, .45)
