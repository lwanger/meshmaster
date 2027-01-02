# Step 7 of 15. The hands, part of a peeled orange in one and a segment of it in the other.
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


def finger(points, thick):
    return rope([p + (t,) for p, t in zip(points, (thick, thick, thick * .92, thick * .82))], SKIN, 2, 14)


# her left hand (to the right in the picture) lies open under the orange
left = [limb((10.6, -11.0, 39.7), (7.4, -14.2, 38.8), 4.9, 5.2, seg=24), blob((5.4, -15.9, 38.3), (7.4, 6.6, 3.9), turn=[("z", -35)])]
for k in range(4):
    x, y = 4.6 - 1.15 * k + .6, -18.3 + 1.35 * k
    left += finger([(x + 1.2, y + 1.6, 38.1), (x - .6, y - .2, 37.9), (x - 2.1, y - 1.0, 38.9), (x - 2.7, y - 1.2, 40.4)], 2.05)
left += finger([(7.4, -15.6, 39.4), (7.3, -17.8, 40.6), (6.2, -19.2, 41.9), (5.2, -19.7, 42.7)], 2.2)
# her right hand comes from the other side and holds up a segment
right = [limb((-10.6, -11.0, 39.9), (-8.2, -13.9, 41), 4.9, 5, seg=24), blob((-6.9, -15.5, 41.7), (5, 6.6, 5.6), turn=[("z", 35)])]
for k in range(4):
    z = 43.7 - 1.5 * k
    right += finger([(-7.0, -17.2, z), (-5.6, -19.1, z + .1), (-3.9, -19.6, z + .3 - .1 * k), (-3.1 - .25 * k, -18.5, z + .3)], 2.0)
right += finger([(-6.6, -14.4, 43.7), (-5.2, -15.3, 45.4), (-3.7, -16.5, 46.1), (-2.9, -17.2, 46)], 2.1)
melt(left + right, "Phoebe hands", SKIN, .4, .24)

# the orange: peeled, with a quarter of its segments gone on the side of her other hand
orange = [blob((0, 0, 0), (7.9, 7.9, 6.9), ORANGE, seg=48)]
for k in range(10):
    wedge = blob((2.05, 0, 0), (4.5, 2.9, 7), ORANGE, seg=32)
    project.rotate("z", 36 * k + 10, about="origin", on=wedge)
    orange.append(wedge)
orange = melt(orange, "Phoebe orange", ORANGE, .12, .2)
gap = project.add_shape("box", size=(10, 10, 12))                               # its corner is in the middle of the orange
project.move_to(x=5.3, y=5.3, z=0, on=gap)
project.rotate("z", 98, about="origin", on=gap)
orange = project.boolean("difference", base=orange, on=[orange, gap])
project.rotate("x", 50, about="origin", on=orange)                              # tipped to show the gap
project.translate(x=2.5, y=-17.1, z=43.8, on=orange)
melt([orange], "Phoebe orange", ORANGE, .1, .2)

piece = project.add_shape("capsule", diameter=3.7, length=8.6, segments=40)       # a half-moon: plump in the middle, narrow at the ends
project.taper(.42, axis="z", hold="middle", curve="smooth", on=piece)
project.rotate("y", 90, on=piece)
project.bend(85, toward="top", on=piece)
project.rotate("y", 34, on=piece)                                                # its ends level, a little higher on the right
project.move_to(x=-4.4, y=-18.2, z=46.3, on=piece)
project.rotate("z", -12, on=piece)
melt([piece], "Phoebe orange piece", ORANGE, .1, .2)
