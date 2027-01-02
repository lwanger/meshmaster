"""The stream, falls, rocks and woods around the house: kept simple, all in the group "Landscaping"."""
import numpy as np

from fallingwater_v1 import mesh_of, normals_of, plain_box, rgb, rng, tones  # noqa: F401

UP, LOW, LOWER = -12.3, -29.0, -37.0    # water levels: above the falls, below them, below the second falls


def line(x, *pairs):
    a = np.array(pairs, float)
    return np.interp(x, a[:, 0], a[:, 1])


def north_bank(x):
    return line(x, (-95, 2), (-60, 3), (-40, 4), (-12, 4.5), (-5, 9), (-2, 17.2), (40, 17.5), (50, 19), (68, 20), (78, 22), (95, 20), (135, 12))


def south_bank(x):
    return line(x, (-95, -14), (-40, -8), (-25, -13), (-5, -18.5), (8, -18), (17, -13), (20, -9.8), (50, -9), (70, -6.5), (90, -8), (135, -9))


def lip(y):
    return line(y, (-19, 19), (-10, 19), (-7, 9), (-2, 2), (4, -1.8), (18, -2))


def cliff(x):
    return line(x, (-95, 90), (-40, 84), (13, 71), (40, 63), (75, 57), (104, 46), (135, 40))


def noise(x, y, scale, seed):
    g = np.random.default_rng(seed); out = np.zeros_like(x)
    for k in range(6):
        a, p, s = g.uniform(0, 6.28), g.uniform(0, 6.28), scale * 1.45 ** k
        out += np.sin((x * np.cos(a) + y * np.sin(a)) * s + p + 1.3 * np.sin((y * np.cos(a) - x * np.sin(a)) * s * .7)) / (1 + k * .6)
    return out / 2.6


def ground(x, y):
    step = lambda v: np.clip(v, 0, 1) ** 2 * (3 - 2 * np.clip(v, 0, 1))
    yn, ys, yc = north_bank(x), south_bank(x), cliff(x)
    bed = np.where(x > lip(y), UP - 1, np.where(x > -47, LOW - 1.5, LOWER - 1.5))
    d = y - yn
    west = line(d.ravel(), (0, -28), (1.5, -24), (5, -18), (12, -13.5), (30, -9), (52, -1.2), (60, -1.2)).reshape(x.shape)
    wall = np.where(x < 69, 34.3, 24.5)
    east = np.where(y > wall, -1.2, -12.9)
    east = np.where(x > 87, -12.9 + 11.7 * step((d - 1) / 9), east)
    north = west + (east - west) * step((x + 5) / 4)
    north += 9.5 * np.exp(-((x + 33) / 11) ** 2 - ((y - 52) / 10) ** 2)
    north += 15 * step((y - yc) / 4) + np.maximum(0, y - yc - 3) * .42
    s = ys - y
    back = np.maximum(0, s)
    base = np.where(x < -44, line(x.ravel(), (-95, LOWER), (-50, LOWER), (-44, LOW)).reshape(x.shape),
                    LOW + (UP - LOW) * step((x - .6 * back - 12) / (9 + 1.5 * back)))
    high = step((base - LOW) / 12)                                  # the low bank stays low, to keep the falls in view
    south = base + (2.5 + 2.5 * high) * step(s / 3) + np.maximum(0, s - 2) * (.05 + .3 * high)
    h = np.where(y > yn, north, np.where(y < ys, south, bed))
    wild = np.where((y > wall) & (y < yc - 1) & (x > -12), .05, 1.0) * np.where((x > -6) & (y < 40) & (y > yn), .15, 1)
    return h + wild * (.7 * noise(x, y, .22, 1) + .3 * noise(x, y, .8, 2))


def rock(at, size, seed, n=20):
    """A weathered boulder: a lumpy, flattened ball."""
    g = np.random.default_rng(seed)
    u, v = np.meshgrid(np.linspace(0, 2 * np.pi, 2 * n + 1), np.linspace(-1, 1, n), indexing="ij")
    c = np.sqrt(np.maximum(0, 1 - v * v)) ** .55
    p = np.stack([np.cos(u) * c, np.sin(u) * c, v], -1)
    lump = np.ones(u.shape)
    for _ in range(20):
        d = g.normal(size=3); d /= np.linalg.norm(d)
        lump = np.minimum(lump, g.uniform(.6, .9) / np.maximum(p @ d, .05))
    p = p * np.minimum(lump, 1.1)[..., None]
    layer = np.sin(v * 9 + g.uniform(0, 6)) * .015
    p[..., :2] *= (1 + layer)[..., None]
    a = g.uniform(0, 6.28); ca, sa = np.cos(a), np.sin(a)
    p = p @ np.array([[ca, sa, 0], [-sa, ca, 0], [0, 0, 1]]) * (np.array(size) / 2) + np.array(at)
    return np.stack([p[:-1, :-1], p[1:, :-1], p[1:, 1:], p[:-1, 1:]], 2).reshape(-1, 4, 3)


def leaves(centers, size, droop=0.0):
    """One pointed leaf, or spray of leaves, at each center."""
    n = len(centers)
    a = rng.normal(size=(n, 3)); a[:, 2] = a[:, 2] * .45 - droop; a /= np.linalg.norm(a, axis=1, keepdims=True)
    b = np.cross(a, rng.normal(size=(n, 3)) * .5 + [0, 0, 1]); b /= np.linalg.norm(b, axis=1, keepdims=True)
    s = (size * rng.uniform(.6, 1.35, n))[:, None]
    return np.stack([centers - a * s, centers + b * s * .42, centers + a * s, centers - b * s * .42], 1)


def tube(a, b, ra, rb, n=7):
    a, b = np.array(a, float), np.array(b, float); d = (b - a) / np.linalg.norm(b - a)
    u = np.cross(d, [1, .3, 0]); u /= np.linalg.norm(u); v = np.cross(d, u)
    t = np.linspace(0, 2 * np.pi, n + 1)[:, None]; ring = np.cos(t) * u + np.sin(t) * v
    p, q = a + ring * ra, b + ring * rb
    return np.stack([p[:-1], p[1:], q[1:], q[:-1]], 1)


def add_landscape(scene):
    # ground
    xs, ys = np.arange(-92, 132, 1.6), np.arange(-62, 118, 1.6)
    x, y = np.meshgrid(xs, ys, indexing="ij")
    p = np.stack([x, y, ground(x, y)], -1)
    q = np.stack([p[:-1, :-1], p[1:, :-1], p[1:, 1:], p[:-1, 1:]], 2).reshape(-1, 4, 3)
    c, n = q.mean(1), normals_of(q)
    steep = n[:, 2] < .72
    wet = (c[:, 1] < north_bank(c[:, 0])) & (c[:, 1] > south_bank(c[:, 0]))
    drive = (c[:, 1] > np.where(c[:, 0] < 69, 35, 26)) & (c[:, 1] < cliff(c[:, 0]) - 1.5) & (c[:, 0] > -12)
    patch = noise(c[:, 0], c[:, 1], .12, 5)
    mix = np.clip(.5 + .9 * patch + .35 * noise(c[:, 0], c[:, 1], .5, 6) + rng.normal(0, .07, len(c)), 0, 1)[:, None]
    soil = rgb("#6c7a45") * (1 - mix) + rgb("#857757") * mix        # moss and grass to leaf litter
    col = np.where(steep[:, None], rgb("#6f6a62"), soil)
    col = np.where(drive[:, None], rgb("#978f85"), col)
    col = np.where(wet[:, None], rgb("#4c443a"), col)
    under = (c[:, 0] > -3) & (c[:, 0] < 50) & (c[:, 1] > 2) & (c[:, 1] < 34)
    col = col * np.where(under, .5, 1)[:, None] * rng.normal(1.2, .025, len(c))[:, None]
    scene.add_tones("Landscaping", "ground", q, col, 9)

    # rocks: the ledge beside the falls, the boulders the house grew from, and the cliff behind the drive
    rocks = [rock(*a) for a in [((-7, 12, -17), (13, 13, 10), 3), ((-10, 5, -22.5), (13, 9, 10), 4), ((-5, 3, -19), (8, 9, 9), 11),
                                ((-19, 10, -23), (12, 9, 9), 5), ((-32, 50, -2), (34, 27, 23), 6), ((-20, 35, -10), (17, 14, 13), 7),
                                ((-5, 22, -15), (9, 16, 8), 8), ((-28, 2, -28), (9, 6, 6), 9), ((-47, -2, -31), (8, 9, 7), 10)]]
    for k in range(46):
        xx = rng.uniform(-88, 128); side = rng.random() < .5
        yy = north_bank(xx) + 1 if side else south_bank(xx) - 1
        if side and -14 < xx < 88: continue
        s = rng.uniform(2.5, 7)
        rocks.append(rock((xx, yy, float(ground(np.array([[xx]]), np.array([[yy]]))[0, 0]) + .2 * s), (s * 1.3, s, s * .7), 100 + k, 8))
    q = np.concatenate(rocks)
    col = rgb("#9a9286") * (.72 + .36 * np.clip(normals_of(q)[:, 2], -.6, 1))[:, None] * rng.normal(1, .05, len(q))[:, None]
    mossy = (normals_of(q)[:, 2] > .55) & (noise(q[:, 0, 0], q[:, 0, 1], .5, 8) > .25)
    col = np.where(mossy[:, None], rgb("#66703f"), col)
    scene.add_tones("Landscaping", "rocks", q, col, 7)
    slabs = []
    for xx in np.arange(-62, 128, 3.1):
        z = -1.5
        while z < 13.5:
            h = rng.uniform(.8, 2.3); w = rng.uniform(3, 8); out = rng.uniform(-1.2, 1.8)
            b = plain_box(-w / 2, w / 2, 0, 6, z, z + h - .08) + rng.normal(0, .12, (1, 4, 3))
            a = np.arctan2(float(cliff(xx + 3) - cliff(xx - 3)), 6.0); r = np.array([[np.cos(a), np.sin(a), 0], [-np.sin(a), np.cos(a), 0], [0, 0, 1]])
            slabs.append(b @ r + [xx + rng.uniform(-1, 1), float(cliff(xx)) - out, 0]); z += h
    slabs = np.array(slabs)
    col = np.array([rgb("#77726a"), rgb("#66625b"), rgb("#857d70"), rgb("#5f6547")])[rng.integers(0, 4, len(slabs))] * rng.normal(1.4, .09, len(slabs))[:, None]
    which, centers = tones(col, 6)
    for i in range(6): scene.add("Landscaping", f"cliff {i + 1}", slabs[which == i].reshape(-1, 4, 3), centers[i])

    # water
    xs, ys = np.arange(-92, 132, .8), np.arange(-20, 24, .8)
    x, y = np.meshgrid(xs, ys, indexing="ij")
    cx, cy = x[:-1, :-1] + .4, y[:-1, :-1] + .4
    parts = []
    for level, keep in ((UP, cx > lip(cy) - .4), (LOW, (cx < lip(cy) + 1) & (cx > -47.5)), (LOWER, cx < -46)):
        p = np.stack([x, y, level + .09 * noise(x, y, .9, 21)], -1)
        q = np.stack([p[:-1, :-1], p[1:, :-1], p[1:, 1:], p[:-1, 1:]], 2)
        parts.append(q[keep & (cy < north_bank(cx) + 1.2) & (cy > south_bank(cx) - 1.2)])
    q = np.concatenate(parts); c = q.mean(1)
    shine = np.clip(.5 + .55 * noise(c[:, 0] * .5, c[:, 1] * 1.6, .9, 22), 0, 1)
    fall = np.hypot(c[:, 0] - lip(c[:, 1]) + 3, 0) * 1.0
    foam = np.where((c[:, 2] < -20) & (c[:, 2] > -33), np.exp(-(fall / 3.2) ** 2), 0) + np.where(c[:, 2] < -33, np.exp(-((c[:, 0] + 49) / 2.5) ** 2), 0)
    foam = np.clip(foam * rng.uniform(.5, 1.5, len(c)), 0, 1)[:, None]
    col = rgb("#3c4a45") + (rgb("#82938f") - rgb("#3c4a45")) * shine[:, None] ** 2 * .7
    dark = (c[:, 0] > 2) & (c[:, 0] < 50) & (c[:, 1] > 0) & (c[:, 2] > -20)
    col = col * np.where(dark, .55, 1)[:, None] * (1 - foam) + rgb("#eef3f4") * foam
    scene.add_tones("Landscaping", "stream", q, col, 7)
    ribbons, shades = [], []

    def falls(xa, ya, out, top, bottom, wide):
        s = np.linspace(0, 1, 8)
        reach = rng.uniform(1.2, 2.6)
        dist = reach * np.sqrt(s) * .9 + .25 - .6 * (s == 0)
        z = top + .12 - (top - bottom + rng.uniform(0, .5)) * s ** 1.25
        out = np.array(out) / np.hypot(*out); side = np.array([-out[1], out[0]]) * wide / 2
        mid = np.c_[xa + out[0] * dist, ya + out[1] * dist] + rng.normal(0, .07, (8, 2))
        l, r = np.c_[mid - side, z], np.c_[mid + side, z]
        ribbons.append(np.stack([l[:-1], l[1:], r[1:], r[:-1]], 1)); shades.append(np.full(7, rng.uniform()))
    for yy in np.r_[np.linspace(-9.6, 3.5, 170), rng.uniform(4, 15, 16)]:
        for _ in range(2 if yy < 3.6 else 1):
            dy = .05; t = (lip(yy + dy) - lip(yy - dy)) / (2 * dy)
            falls(float(lip(yy)) + rng.normal(0, .25), yy + rng.normal(0, .15), (-1, float(np.clip(t, -6, 6))), UP, LOW, rng.uniform(.15, .8))
    for yy in np.linspace(float(south_bank(-47)) + .5, float(north_bank(-47)) - .5, 60):
        falls(-47 + rng.normal(0, .3), yy, (-1, 0), LOW, LOWER, rng.uniform(.15, .6))
    q, t = np.concatenate(ribbons), np.concatenate(shades)[:, None]
    scene.add_tones("Landscaping", "falls", q, rgb("#b4c3c9") + (rgb("#ffffff") - rgb("#b4c3c9")) * t, 4)

    # woods: behind and beside the house, so that the falls and the terraces stay in view
    wood, green, tint = [], [], []
    GREENS = np.array([rgb(h) for h in ("#7f9a3c", "#93ad4a", "#6a8736", "#a7b95a", "#587532")])

    def leaf_cloud(center, radius, count, size, base, droop=0.0):
        d = rng.normal(size=(count, 3)); d /= np.linalg.norm(d, axis=1, keepdims=True)
        r = rng.uniform(.35, 1, count) ** .5
        pts = np.array(center) + d * r[:, None] * np.array(radius)
        green.append(leaves(pts, size, droop))
        light = .72 + .25 * d[:, 2] * r + .2 * (r - .6) + rng.normal(0, .06, count)
        tint.append(base * light[:, None] * 1.32)

    def level(xx, yy):
        return float(ground(np.array([[float(xx)]]), np.array([[float(yy)]]))[0, 0])

    spots = []
    for _ in range(4000):
        xx, yy = rng.uniform(-88, 128), rng.uniform(40, 114)
        if yy < cliff(xx) + 7 and not (xx < -52 and yy > 22): continue
        if 12 < xx < 36 and yy < cliff(xx) + 12: continue
        if any(np.hypot(xx - a, yy - b) < 11 for a, b in spots): continue
        spots.append((xx, yy))
    for k, (xx, yy) in enumerate(spots):
        z, tall = level(xx, yy) - 1, rng.uniform(38, 62)
        lean = rng.normal(0, 2, 2); top = np.array([xx + lean[0], yy + lean[1], z + tall])
        thick = rng.uniform(.5, .95)
        if k % 5 == 0:                                              # a hemlock
            wood.append(tube((xx, yy, z), top, thick, .1))
            for s in np.linspace(.12, .98, 15):
                wide = (1.02 - s) * tall * .24 + .5
                leaf_cloud((xx + lean[0] * s, yy + lean[1] * s, z + s * tall), (wide, wide, 1.3), int(50 + 80 * (1 - s)), 1.15, rgb("#587a48"), .35)
            continue
        mid = np.array([xx, yy, z]) * .45 + top * .55
        wood.append(tube((xx, yy, z), mid, thick, thick * .65)); wood.append(tube(mid, top, thick * .65, .12))
        base = GREENS[rng.integers(0, 5)]
        for _ in range(8):
            s = rng.uniform(.42, .98); a = rng.uniform(0, 6.28); reach = rng.uniform(4, 12) * (1.15 - s * .6)
            start = np.array([xx + lean[0] * s, yy + lean[1] * s, z + tall * s])
            end = start + [np.cos(a) * reach, np.sin(a) * reach, rng.uniform(2, 6)]
            wood.append(tube(start, end, .22, .07, 5))
            leaf_cloud(end, (rng.uniform(4, 6.5), rng.uniform(4, 6.5), rng.uniform(2.2, 3.6)), 75, 1.25, base)
    # rhododendrons on the banks and round the foot of the west tower
    bushes = [(-14, 30, 5), (-6, 34, 3.5), (-7.5, 37, 2.5), (-8, 33, 4), (-19, 26, 5.5), (-25, 20, 5), (-24, 34, 5), (-12, 22, 4.5), (-31, 28, 6), (-17, 17, 3.5), (-38, 36, 6), (-32, 14, 4),
              (-45, 30, 6), (-42, 18, 5), (71.5, 30, 2.5), (74, 20.5, 2.5)]
    for _ in range(70):
        xx = rng.uniform(-88, 126); yy = float(south_bank(xx)) - rng.uniform(5, 38)
        if xx < 48 and .62 < (yy + 123) / (xx + 222) < .68 - .1 * (xx < 12) + .06: continue   # the classic view of the falls
        if xx < 25 and yy > -45: continue
        bushes.append((xx, yy, rng.uniform(3, 5.5)))
    for _ in range(26):
        xx = rng.uniform(-88, -45); bushes.append((xx, rng.uniform(10, 60), rng.uniform(3, 6)))
    for _ in range(34):
        xx = rng.uniform(-60, 126); bushes.append((xx, float(cliff(xx)) + rng.uniform(4, 10), rng.uniform(2.5, 4)))
    for xx, yy, r in bushes:
        base = [rgb("#5f7d3b"), rgb("#6f8d42"), rgb("#4f6c35")][rng.integers(0, 3)]
        leaf_cloud((xx, yy, level(xx, yy) + r * .45), (r, r, r * .8), int(70 + 26 * r), .75, base)
    z = level(-9, 27)                                               # the young hemlock below the tall window
    for s in np.linspace(.05, .98, 16):
        leaf_cloud((-8, 24, -14 + 15 * s), ((1.05 - s) * 4.2 + .2,) * 2 + (.9,), 70, .8, rgb("#47693c"), .3)
    scene.add("Landscaping", "trunks", np.concatenate(wood), rgb("#7d7266"))
    scene.add_tones("Landscaping", "leaves", np.concatenate(green), np.concatenate(tint), 12)
