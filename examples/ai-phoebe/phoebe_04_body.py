# Step 4 of 15. The turtleneck, the trousers, the shoes and the stand.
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


shirt = [blob((0, .6, 54), (25, 17.5, 21), PINK, seg=64), blob((0, .2, 43), (25.5, 19, 26), PINK, seg=64), blob((0, .4, 49), (25.4, 18.6, 26), PINK, seg=64), blob((0, 1, 59), (24, 13, 9), PINK, seg=48),
         limb((0, .8, 58), (0, .6, 65), 15, 13.4, PINK, seg=40)]
ring = project.add_shape("torus", ring_diameter=12.2, thickness=3.2, segments=48)          # the collar, folded over
project.resize_to(z=4.2, keep_proportions=False, on=ring)
project.move_to(x=0, y=.5, z=64.9, on=ring)
shirt.append(ring)
shirt = melt(shirt, "Phoebe shirt", PINK, .9, .36)
hem = project.add_shape("box", size=(60, 60, 30))
project.move_to(x=0, y=0, z=33.6 - 15, on=hem)
project.rename(project.boolean("difference", base=shirt, on=[shirt, hem]), "Phoebe shirt")

legs = [blob((0, .8, 34.5), (24, 17.6, 15), NAVY, seg=64)]
for s in (-1, 1):
    legs += rope([(s * 5.9, .8, 33, 12), (s * 6.3, .3, 21, 10.6), (s * 6.8, .9, 10.6, 10.2)], NAVY, steps=3, seg=40)
legs = melt(legs, "Phoebe pants", NAVY, .7, .36)
cuff = project.add_shape("box", size=(60, 60, 20))
project.move_to(x=0, y=0, z=8.4 - 10, on=cuff)
project.rename(project.boolean("difference", base=legs, on=[legs, cuff]), "Phoebe pants")

shoes = []
for s in (-1, 1):
    shoes += [blob((s * 7, -3.6, 7), (9, 13, 7.6), SHOE, [("z", s * 9)]), blob((s * 6.5, .8, 7.6), (8.6, 9, 8), SHOE)]
shoes = melt(shoes, "Phoebe shoes", SHOE, 1, .33)
floor = project.add_shape("box", size=(60, 60, 20))
project.move_to(x=0, y=0, z=4.9 - 10, on=floor)
project.rename(project.boolean("difference", base=shoes, on=[shoes, floor]), "Phoebe shoes")

stand = project.add_shape("cylinder", diameter=46, height=6.25, segments=128, name="Phoebe base")
project.translate(z=-1.25, on=stand)                         # its top stays at 5
project.select_edges_of_face(stand, "top")
project.chamfer(.7)
project.set_appearance(stand, color="#cfc4ae")
