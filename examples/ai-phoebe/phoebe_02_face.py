# Step 2 of 15. The face: eyes, lids, brows, a small closed smile and the glasses, each set on the skin where it really is.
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


skin = project.get("Phoebe skin")
near = [v for v in skin.mesh.vertices.tolist() if v[1] < -4 and v[2] > 66]


def face(x, z):
    """How far forward (-y) the skin comes at (x, z)."""
    close = sorted(((v[0] - x) ** 2 + (v[2] - z) ** 2 + .02, v[1]) for v in near if abs(v[0] - x) < 1 and abs(v[2] - z) < 1)[:6]
    return sum(y / d for d, y in close) / sum(1 / d for d, y in close)


white, iris, pupil, glint, lids, lash, brow, lips, line, folds, gold = [[] for _ in range(11)]
EX, EZ = 5.5, 83.4
for s in (-1, 1):
    y = face(s * EX, EZ) + 1.1
    lean = [("z", s * 14)]
    white.append(blob((s * EX, y, EZ), (6.4, 4.4, 5.2), WHITE, lean))
    look = s * EX - s * .15
    iris.append(blob((look, y - 1.42, EZ - .05), (3.5, 2.0, 3.6), "#6f8ea6", lean, seg=32))
    pupil.append(blob((look, y - 1.95, EZ - .05), (1.8, 1.2, 1.9), INK, lean, seg=24))
    glint.append(blob((look + .6, y - 2.38, EZ + .75), (.85, .6, .85), WHITE, seg=16))
    # the lids: a skin-colored egg around the eye, with an almond-shaped opening
    lid = blob((s * EX, y + .1, EZ), (7.3, 5.3, 6.4), SKIN, lean)
    opening = blob((s * EX, y - 3, EZ - .1), (6.5, 14, 4.3), SKIN, lean + [("y", s * 2)])
    lids.append(project.boolean("difference", base=lid, on=[lid, opening]))
    edge = []                                                                 # the lash line, along the upper edge
    for dx, t in ((-2.9, .3), (-2, .45), (0, .6), (2, .6), (3.05, .4)):
        up = 2.2 * math.sqrt(1 - (dx / 3.3) ** 2)
        q, dy = math.radians(s * 14), -2.65 * math.sqrt(1 - (dx / 3.65) ** 2 - (up / 3.2) ** 2 * .6)
        edge.append((s * EX + s * dx * math.cos(q) - dy * math.sin(q), y + .15 + s * dx * math.sin(q) + dy * math.cos(q), EZ - .1 + up, t))
    lash += rope(edge, "#6b6059", 4, 12)
    brow += rope([(s * 2.6, face(s * 2.6, 87.3) - .05, 87.2, .8), (s * 4.6, face(s * 4.6, 88.1) - .05, 88.1, 1.15),
                  (s * 6.8, face(s * 6.8, 88.1) - .05, 88.1, 1.05), (s * 8.8, face(s * 8.8, 87) - .05, 87, .6)], "#7d756b", 3, 12)
    # soft lines beside the mouth and at the corners of the eyes, cut in shallow
    folds += rope([(s * 3.6, face(s * 3.6, 76.5) - .24, 76.5, .8), (s * 4.9, face(s * 4.9, 75.4) - .22, 75.4, .9), (s * 5.7, face(s * 5.7, 73.9) - .24, 73.9, .7)], SKIN, 5, 24)
    for z0, z1 in ((83.6, 84.5), (82.3, 82.0)):
        folds += rope([(s * 9.6, face(s * 9.6, z0) - .14, z0, .5), (s * 10.7, face(s * 10.7, z1) - .14, z1, .45)], SKIN, 2, 10)

mouth = [(-4.5, 73.7), (-3.1, 72.95), (-1.6, 72.5), (0, 72.4), (1.6, 72.5), (3.1, 72.95), (4.5, 73.7)]
for thick, rise, out in (((.4, .7, .95, .85, .95, .7, .4), .52, .1), ((.4, .7, 1.1, 1.3, 1.1, .7, .4), -.66, .05)):
    lips += rope([(x, face(x, z) + out, z + rise * (1 - (x / 4.7) ** 2), t) for (x, z), t in zip(mouth, thick)], "#d28d84", 2, 14)
line += rope([(x, face(x, z) - .12, z, t) for (x, z), t in zip(mouth, (.6, .75, .8, .8, .8, .75, .6))], "#9a4f4c", 2, 10)

GX, GZ, W, H, R = 5.75, 82.9, 4.7, 3.15, 1.3                                    # glasses: middle, half sizes, corner
front = min(face(5.5, 87.6), face(5.5, 83.4) - 1.4, face(4, 79.9)) - .75
for s in (-1, 1):
    ring = []
    for cx, cz, a0 in ((W - R, H - R, 0), (R - W, H - R, 90), (R - W, R - H, 180), (W - R, R - H, 270)):
        for k in range(5):
            q = math.radians(a0 + 22.5 * k)
            x, z = cx + R * math.cos(q), cz + R * math.sin(q)
            ring.append((s * (GX + x), front + .035 * (x + W) ** 2 * .8 - .05 * z, GZ + z))
    gold += [limb(a, b, .95, .95, GOLD, 16) for a, b in zip(ring, ring[1:] + ring[:1])]
    hinge = (s * (GX + W), front + .035 * (2 * W) ** 2 * .8, GZ + 1.5)
    gold += [limb(hinge, (s * 12.6, -7, GZ + 1.7), .95, .95, GOLD, 12), limb((s * 12.6, -7, GZ + 1.7), (s * 13, 0, GZ + 1.5), .95, .95, GOLD, 12)]
gold += rope([(-1.2, front + .05, GZ + .9, .95), (0, front - .35, GZ + 1.35, .95), (1.2, front + .05, GZ + .9, .95)], GOLD, 3, 12)
melt(gold, "Phoebe glasses", GOLD, .15, .17)
melt(lips, "Phoebe lips", "#d28d84", .2, .16)
melt(line, "Phoebe smile", "#9a4f4c", .15, .16)
melt(brow, "Phoebe brows", "#7d756b", .2, .16)
melt(lash, "Phoebe lashes", "#6b6059", .15, .16)
for pair, name in ((white, "eyes"), (iris, "iris"), (pupil, "pupils"), (glint, "glints")):
    project.rename(project.boolean("union", on=pair), "Phoebe " + name)
skin = project.decrease(blend=.35, on=[skin] + lids, detail=.25 * FINE)
folds = melt(folds, "Phoebe folds", SKIN, .1, .11)               # cut after the blend, which would fill them
skin = project.boolean("difference", base=skin, on=[skin, folds])
project.rename(skin, "Phoebe skin")
