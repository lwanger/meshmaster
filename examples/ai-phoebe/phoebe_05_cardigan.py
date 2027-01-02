# Step 5 of 15. The cardigan: a body a little larger than the shirt, opened at the front, with knitted ribs running down it.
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


def outline(z):
    """Half width and half depth of the body at height z, and the y of its middle."""
    k = [(31, 15.0, 11.6), (36, 15.2, 11.7), (42, 15.0, 11.4), (48, 14.6, 10.8), (53, 14.2, 10.2), (57, 13.2, 9.0), (60, 11.2, 7.4), (62.6, 8.2, 5.6)]
    for (z0, a0, b0), (z1, a1, b1) in zip(k, k[1:]):
        if z <= z1:
            t = (z - z0) / (z1 - z0)
            return a0 + (a1 - a0) * t, b0 + (b1 - b0) * t
    return k[-1][1:]


def spot(around, z, out=0):
    a, b = outline(z)
    q = math.radians(around)
    return ((a + out) * math.sin(q), .9 - (b + out) * math.cos(q), z)


HEIGHTS = (31.6, 36, 42, 48, 53, 57, 60, 62.4)
OPEN = {31.6: 47, 36: 45, 42: 43, 48: 43, 53: 45, 57: 50, 60: 62, 62.4: 88}       # where the front edge is, in degrees
knit = []
for s in (-1, 1):
    for i in range(13):                                        # ribs, from the front edge round to the back
        t = i / 12
        rib = [spot(s * (OPEN[z] + (180 - OPEN[z]) * t), z) + ((3.6 if i == 0 else 3.3),) for z in HEIGHTS]
        knit += rope(rib, RED, steps=1, seg=14)
melt(knit, "Phoebe cardigan", RED, .32, .33)
