"""Build the light version of Fallingwater: the same house as version 1, with about 3% of the triangles.

Run from the repo folder:  .venv/Scripts/python examples/fallingwater/fallingwater_v2.py
Writes examples/fallingwater/fallingwater_v2.meshmaster (a number is added when that name is taken).

The plan of the house comes from fallingwater_v1.py. Here the parts it is made of are swapped for simple ones:
a wall is a stack of plain boxes instead of a thousand stones, and every material is one model in one color.
Feet, with the same axes as version 1; saved in millimeters at 1:100.
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fallingwater_v1 as v1  # noqa: E402
import fallingwater_v1_landscape as land  # noqa: E402
from fallingwater_v1 import plain_box, put, rgb  # noqa: E402

rng = np.random.default_rng(1939)


# ---------------------------------------------------------------- simple parts, in place of version 1's
def chamfered_box(x0, x1, y0, y1, z0, z1, r=0.28, step=None):
    """A box with its edges cut flat: 44 triangles, and the edges still catch the light. Thin parts stay plain."""
    lo, hi = np.array([x0, y0, z0], float), np.array([x1, y1, z1], float)
    if r < .25 or (hi - lo).min() < .55: return plain_box(x0, x1, y0, y1, z0, z1)
    c, out, mid = min(r, .2), [], (lo + hi) / 2

    def corner(side, flat):
        """The point near one corner of the box that lies on the face across axis `flat`."""
        p = np.where(side, hi - c, lo + c); p[flat] = (lo, hi)[side[flat]][flat]
        return p

    def face(points):
        q = np.array(points); n = np.cross(q[1] - q[0], q[2] - q[0])
        out.append(q if n @ (q.mean(0) - mid) > 0 else q[::-1])
    for k in range(3):
        i, j = (k + 1) % 3, (k + 2) % 3
        for s in (0, 1):
            sides = []
            for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
                side = np.zeros(3, int); side[k], side[i], side[j] = s, a, b; sides.append(side)
            face([corner(d, k) for d in sides])
        for a in (0, 1):
            for b in (0, 1):                                        # the edge along axis k
                d, e = np.zeros(3, int), np.zeros(3, int); d[i] = e[i] = a; d[j] = e[j] = b; e[k] = 1
                face([corner(d, i), corner(e, i), corner(e, j), corner(d, j)])
    for n in range(8):
        d = np.array([n & 1, n >> 1 & 1, n >> 2 & 1]); p = [corner(d, k) for k in range(3)]
        face([p[0], p[1], p[2], p[2]])
    return np.array(out)


def stone(x0, x1, y0, y1, z0, z1, holes=(), faces="", rough=1.0):
    """A stone wall: courses of plain boxes, each set back a little differently, so the ledges still show."""
    z, proud = z0, False
    while z < z1:
        top = z + (rng.uniform(.3, .6) if proud else rng.uniform(.6, 1.3))
        if top > z1 - .5: top = z1
        a, b, c, d = rng.uniform(0, .09, 4) + (0 if proud else .2)  # a thin course that stands out, then a tall one set back
        proud = not proud
        put("stone", plain_box(x0 + a, x1 - b, y0 + c, y1 - d, z, top))
        z = top


def flags(x0, x1, y0, y1, z):
    put("paving", np.array([[(x0, y0, z + .05), (x1, y0, z + .05), (x1, y1, z + .05), (x0, y1, z + .05)]]))


def bar(a, b, w=0.17, material="window frames"):
    """A bar without its two end faces, which never show."""
    a, b = np.array(a, float), np.array(b, float)
    lo, hi = np.minimum(a, b) - w / 2, np.maximum(a, b) + w / 2
    q = plain_box(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2])
    put(material, np.delete(q, {0: (0, 1), 1: (2, 3), 2: (4, 5)}[int(np.argmax(hi - lo))], axis=0))


def support(x):
    a, b, y0, y1, z0, z1 = x, x + 1.75, 17.3, 13.6, -12.6, -2.2     # the front edge leans out as it rises
    put("concrete", np.array([[(a, y0, z0), (b, y0, z0), (b, y1, z1), (a, y1, z1)], [(a, 33, z0), (a, y0, z0), (a, y1, z1), (a, 33, z1)],
                              [(b, y0, z0), (b, 33, z0), (b, 33, z1), (b, y1, z1)]], float))


def rear():
    """The back of the house, from photos. The sizes and places of the small windows are estimates."""
    N = 56.58                                                       # just proud of the west tower's north wall

    def slot(a, b, z0, z1, rails=(), parts=1):
        """A window in a wall: a dark opening, red frames and glass. a and b are (x, y)."""
        v1.glazing(a, b, z0, z1, parts, rails, w=.2)
        n = np.array([b[1] - a[1], a[0] - b[0]], float); n = n / np.linalg.norm(n) * .05  # into the wall
        put("interior", np.array([[(a[0] + n[0], a[1] + n[1], z0), (b[0] + n[0], b[1] + n[1], z0), (b[0] + n[0], b[1] + n[1], z1), (a[0] + n[0], a[1] + n[1], z1)]]))
    slot((-11.1, N), (-12.7, N), 11.1, 16.2, (13.6,))               # door to the west terrace
    slot((-9.4, N), (-11.6, N), -1.1, 6, (3,))                      # the way in below
    slot((-4, N), (-5.5, N), 12, 15, (13.5,))
    slot((-4, N), (-5.5, N), 20.5, 24, (22.2,))
    slot((-13.83, 51.4), (-13.83, 50.2), 11.1, 20, (13.5, 16, 18.2))
    stone(2.2, 13, 49, 55.6, -2, 22.6)                              # the bathrooms stand out from the back wall
    for z in (4, 12.4, 19.4):
        for x in (4.4, 9): slot((x + 2, 55.68), (x, 55.68), z, z + 2, (), 2)
    slot((18.6, 49.58), (15.2, 49.58), 12.4, 14.6, (), 2)
    slot((33, 49.58), (30, 49.58), 12.4, 14.6, (), 2)
    for x in (18, 23): slot((x + 3, 49.58), (x, 49.58), 19.6, 22, (), 2)
    for x in (20.3, 27.7):                                          # casements where the bridge meets the house
        v1.glazing((x, 49.6), (x, 57.6), 11.8, 15.6, 3, (12.8, 13.8, 14.7), w=.2)


# ---------------------------------------------------------------- land, water and trees
def ball(at, size, divide, seed, rough=.14, cuts=0):
    """A lumpy ball of 20 triangles, or 80 when divided once."""
    g = np.random.default_rng(seed); t = (1 + 5 ** .5) / 2
    v = np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)])
    f = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
                  (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)])
    tri = v[f]
    for _ in range(divide):
        a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]; d, e, h = (a + b) / 2, (b + c) / 2, (c + a) / 2
        tri = np.concatenate([np.stack(p, 1) for p in ((a, d, h), (b, e, d), (c, h, e), (d, e, h))])
    points, back = np.unique(np.round(tri.reshape(-1, 3), 6), axis=0, return_inverse=True)
    points /= np.linalg.norm(points, axis=1, keepdims=True)
    for _ in range(cuts):                                           # flat breaks, for a boulder
        d = g.normal(size=3); d /= np.linalg.norm(d); over = np.maximum(0, points @ d - g.uniform(.6, .85)); points = points - over[:, None] * d
    points = points * (1 + g.normal(0, rough, (len(points), 1)))
    return (points * np.array(size) / 2 + np.array(at))[back.reshape(-1, 3)]


def cone(at, radius, height, sides=6, turn=0.0, top=0.0):
    a = np.linspace(0, 2 * np.pi, sides + 1) + turn
    x, y, z = at; rim = np.c_[x + radius * np.cos(a), y + radius * np.sin(a), np.full(sides + 1, z)]
    up = np.c_[x + top * np.cos(a), y + top * np.sin(a), np.full(sides + 1, z + height)]
    sidesq = np.stack([rim[:-1], rim[1:], up[1:]], 1)
    return sidesq if not top else np.concatenate([sidesq, np.stack([rim[:-1], up[1:], up[:-1]], 1)])


def smooth(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)


def grid_quads(p):
    return np.stack([p[:-1, :-1], p[1:, :-1], p[1:, 1:], p[:-1, 1:]], 2).reshape(-1, 4, 3)


def terrain():
    """Two strips of ground whose edges follow the banks. Returns quads and what each is: land, rock or drive."""
    xs = np.unique(np.r_[np.arange(-92, 133, 7), np.arange(28, 62, 4.25), -47, -44, -12, -5, -2, 1, 12, 15, 17, 18.5, 20, 22.5, 26, 69, 69.3, 86, 88, 14])
    yn, ys, yc = land.north_bank(xs), land.south_bank(xs), land.cliff(xs)
    bed = np.where(xs >= 18.5, land.UP, np.where(xs > -46, land.LOW, land.LOWER)) - 1.2
    wall = np.where(xs < 69.1, 34.3, np.where(xs < 87, 24.6, yn + 12))
    bed_n = np.where(xs > -3, land.UP, np.where(xs > -46, land.LOW, land.LOWER)) - 1.2
    rows, heights = [yn - .7], [bed_n]
    flat = lambda y: land.ground(xs[:, None], y[:, None])[:, 0]
    for f in (.01, .1, .35, .7, .99): rows.append(yn + (wall - yn) * f); heights.append(flat(rows[-1]))
    for y in (wall + .1, (wall + yc) / 2, yc - 1): rows.append(y); heights.append(flat(y))
    jag = lambda s: 1.6 * s * land.noise(xs, xs * 0, .35, int(rng.integers(1e6)))
    for out, z in ((-.2, 5.5), (1.9, 6.3), (2.3, 12.5), (6, 14.5)): rows.append(yc + out + jag(.5)); heights.append(z + jag(.5))
    for out in (18, 32): rows.append(yc + out); heights.append(14 + .42 * (out - 3) + jag(.8))
    north = np.stack([np.tile(xs[:, None], (1, len(rows))), np.array(rows).T, np.array(heights).T], -1)
    # the far bank climbs in one smooth slope from below the falls to the stream above them
    rows, heights = [ys + .7], [bed]
    for s in (.01, 1, 2.5, 5, 8, 12, 17, 24, 32, 42):
        mid, half = 18.5 + .8 * s, 1.3 + 1.6 * s
        t = smooth((xs - mid + half) / (2 * half))
        base = np.where(xs < -43, land.LOWER + (land.LOW - land.LOWER) * smooth((xs + 52) / 9), land.LOW + (land.UP - land.LOW) * t)
        rows.append(ys - s); heights.append(base + .4 + (2.5 + 2 * t) * smooth(s / 5) + max(0, s - 3) * (.05 + .27 * t))
    south = np.stack([np.tile(xs[:, None], (1, len(rows))), np.array(rows).T, np.array(heights).T], -1)[:, ::-1]
    q = np.concatenate([grid_quads(north), grid_quads(south)])
    c, n = q.mean(1), v1.normals_of(q)
    kind = np.where(n[:, 2] < .6, "rock", "land").astype(object)
    kind[c[:, 1] < land.south_bank(c[:, 0])] = "land"
    drive = (c[:, 1] > np.where(c[:, 0] < 69, 34.4, 25)) & (c[:, 1] < land.cliff(c[:, 0]) - .8) & (c[:, 0] > -12) & (c[:, 0] < 104)
    kind[drive] = "drive"
    kind[(c[:, 0] > -3) & (c[:, 0] < 69) & (c[:, 1] > 17) & (c[:, 1] < 34.4)] = "rock"    # no grass under the house
    return q, kind


def add_landscape(scene):
    q, kind = terrain()
    G = "Landscaping"
    scene.add(G, "land", q[kind == "land"], rgb("#7f8b55"))
    scene.add(G, "driveway", q[kind == "drive"], rgb("#a79f94"))
    rocks = [np.concatenate([q[kind == "rock"][:, [0, 1, 2]], q[kind == "rock"][:, [0, 2, 3]]])]
    for k, (at, size) in enumerate([((-7, 12, -17), (14, 13, 11)), ((-10, 5, -23), (14, 9, 11)), ((-5, 3, -20), (9, 9, 10)), ((-19, 10, -24), (12, 9, 9)),
                                    ((-32, 50, -2), (34, 27, 23)), ((-20, 35, -10), (17, 14, 13)), ((-5, 22, -15), (9, 16, 8)), ((-28, 1, -28.5), (9, 6, 5)),
                                    ((-46, -3, -31), (8, 9, 7)), ((-6, 37, -6), (8, 9, 9)), ((21, -12.5, -20), (7, 7, 18))]):
        rocks.append(ball(at, size, 1, 40 + k, .05, 9))
    for k, xx in enumerate((-80, -66, -38, -16, 2, 14, 44, 62, 78, 112)):
        s = rng.uniform(4, 6.5); yy = float(land.south_bank(xx))
        z = land.UP if xx > 19 else land.LOW if xx > -46 else land.LOWER
        rocks.append(ball((xx, yy, z + .4), (s * 1.4, s, s * .8), 0, 70 + k, .12))
    y = np.linspace(-11.5, 17.6, 12); edge = land.lip(y) + .7       # the ledge behind the falls
    p = np.stack([np.stack([edge, y, np.full(12, z)], -1) for z in (land.UP - .2, land.LOW - 1)], 1)
    g = grid_quads(p); rocks += [g[:, [0, 1, 2]], g[:, [0, 2, 3]]]
    scene.add(G, "rocks", np.concatenate(rocks), rgb("#948c80"))

    # water: flat sheets, and the falls as one pleated curtain
    water = []
    def sheet(xs, z, left=None):
        a, b = land.south_bank(xs) - .5, land.north_bank(xs) + .8
        water.append(grid_quads(np.stack([np.stack([xs, a, np.full(len(xs), z)], -1), np.stack([xs, b, np.full(len(xs), z)], -1)], 1)))
    sheet(np.r_[20, 32, 45, 55, 70, 90, 110, 132.], land.UP)
    ys = np.linspace(-13.5, 18, 14)
    water.append(grid_quads(np.stack([np.stack([land.lip(ys), ys, np.full(14, land.UP)], -1), np.stack([np.full(14, 20.), ys, np.full(14, land.UP)], -1)], 0)))
    sheet(np.r_[-47.5, -40, -30, -20, -12, -5, 0, 8, 17, 19], land.LOW); sheet(np.r_[-92, -75, -60, -46.], land.LOWER)
    scene.add(G, "stream", np.concatenate(water), rgb("#5f7b78"))

    def curtain(line, out, top, bottom, n):
        """line: points along the edge; out: the way the water leaves it."""
        t = np.linspace(0, 1, n); at = np.array([np.interp(t, np.linspace(0, 1, len(line)), line[:, k]) for k in (0, 1)]).T
        away = np.array([np.interp(t, np.linspace(0, 1, len(line)), out[:, k]) for k in (0, 1)]).T
        pleat = (np.arange(n) % 2) * .55 + rng.uniform(0, .5, n)
        levels = [(-.15, 0, top + .03), (.4, .25, top - .5), (1.3, .8, top - .4 * (top - bottom)), (1.9, 1.1, bottom - .2)]
        return grid_quads(np.stack([np.c_[at + away * (o + pleat * k)[:, None], np.full(n, z)] for o, k, z in levels], 1))
    ys = np.linspace(-11, 9, 40); line = np.c_[land.lip(ys), ys]
    d = np.gradient(line, axis=0); out = np.c_[-d[:, 1], d[:, 0]]; out /= np.linalg.norm(out, axis=1, keepdims=True)
    step = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    even = np.linspace(0, step[-1], 40)
    line, out = (np.array([np.interp(even, step, m[:, k]) for k in (0, 1)]).T for m in (line, out))
    ys = np.linspace(float(land.south_bank(-47)), float(land.north_bank(-47)), 12)
    scene.add(G, "waterfall", np.concatenate([curtain(line, out, land.UP, land.LOW, 36), curtain(np.c_[np.full(12, -47.), ys], np.tile([-1., 0], (12, 1)), land.LOW, land.LOWER, 14)]), rgb("#e4edef"))

    # trees: a trunk and a few see-through lumps or cones
    level = lambda x, y: float(land.ground(np.array([[float(x)]]), np.array([[float(y)]]))[0, 0])
    trunks, crowns, hemlocks, bushes, spots = [], [], [], [], []
    for _ in range(3000):
        x, y = rng.uniform(-88, 126), rng.uniform(40, 98)
        if y < land.cliff(x) + 8 and not (x < -52 and y > 24): continue
        if 12 < x < 36 and y < land.cliff(x) + 14: continue
        if any(np.hypot(x - a, y - b) < 15 for a, b in spots): continue
        spots.append((x, y))
    for k, (x, y) in enumerate(spots):
        z, tall = level(x, y) - 1.5, rng.uniform(38, 58)
        if k % 4 == 0:
            trunks.append(cone((x, y, z), .8, tall * .5, 4))
            for s, r in ((.12, .24), (.36, .18), (.6, .12)): hemlocks.append(cone((x, y, z + tall * s), tall * r, tall * .42, 7, rng.uniform(0, 1)))
            continue
        trunks.append(cone((x, y, z), .85, tall * .85, 5))
        for s, r in ((.62, 1), (.74, .95), (.88, .75)):
            a, w = rng.uniform(0, 6.28), rng.uniform(13, 17) * r
            crowns.append(ball((x + 3.5 * np.cos(a), y + 3.5 * np.sin(a), z + tall * s), (w, w, w * .72), 0, int(rng.integers(1e6)), .1))
    for s, r in ((.05, 4.6), (.35, 3.4), (.65, 2.1)): hemlocks.append(cone((-8.5, 24, -14 + 15 * s), r, 7, 8, s))
    for x, y, r in [(-14, 30, 5), (-19, 26, 5.5), (-25, 20, 5), (-24, 34, 5), (-12, 21, 4), (-31, 28, 6), (-38, 36, 6), (-32, 14, 4), (-45, 30, 6), (-42, 18, 5),
                    (71.5, 30, 2.5), (60, -17, 4), (72, -14, 4.5), (80, -20, 5), (112, -17, 5), (50, -24, 5), (118, -26, 5)]:
        z = level(x, y) if y > 0 else land.UP + 5 + .3 * (float(land.south_bank(x)) - y)
        bushes.append(ball((x, y, z + r * .3), (2.2 * r, 2 * r, 1.5 * r), 0, int(rng.integers(1e6)), .1))
    scene.add(G, "trunks", np.concatenate(trunks), rgb("#8b7d6e"))
    scene.add(G, "bushes", np.concatenate(bushes), rgb("#7d945c"))
    scene.add(G, "tree crowns", np.concatenate(crowns), rgb("#94b155"), .38)
    scene.add(G, "hemlocks", np.concatenate(hemlocks), rgb("#5b8250"), .5)


# ---------------------------------------------------------------- put together
def add_house(scene, stones=("#b9af9f",)):
    """stones: the colors of the walls. With more than one, each side of each course gets one of them."""
    q = np.concatenate(v1.quads["concrete"])
    c, n = q.mean(1), v1.normals_of(q)
    shade = (n[:, 2] < -.5) | ((c[:, 2] < -3) & (c[:, 1] > 15.5) & (c[:, 0] > 3) & (c[:, 0] < 50))
    scene.add("Concrete", "concrete", q[~shade], rgb("#f0cba4"))
    scene.add("Concrete", "concrete in shade", q[shade], rgb("#8f7159"))
    q = np.concatenate(v1.quads["stone"])
    c = q.mean(1); under = (c[:, 2] < -2.3) & (c[:, 1] > 32) & (c[:, 1] < 36) & (c[:, 0] > 3) & (c[:, 0] < 50)
    pick = np.random.default_rng(73).integers(0, len(stones), len(q))
    for k, color in enumerate(stones):
        scene.add("Stone", "stone" if len(stones) == 1 else f"stone {k + 1}", q[~under & (pick == k)], rgb(color))
    scene.add("Stone", "stone in shade", q[under], rgb("#5c544b"))
    scene.add("Stone", "paving", np.concatenate(v1.quads["paving"]), rgb("#b3aa9b"))
    scene.add("Windows", "window frames", np.concatenate(v1.quads["window frames"]), rgb("#8a3a34"))
    scene.add("Windows", "interior", np.concatenate(v1.quads["interior"]), rgb("#2b2420"))
    scene.add("Windows", "glass", np.concatenate(v1.quads["glass"]), rgb("#26302f"), .62)


def build(stones=("#b9af9f",)):
    v1.rounded_box, v1.stone, v1.flags, v1.bar, v1.support = chamfered_box, stone, flags, bar, support
    v1.house()
    rear()
    scene = v1.Scene()
    add_house(scene, stones)
    add_landscape(scene)
    return scene


def save(scene, name):
    """Save next to this script, or where --out says, and list what is in it."""
    path = HERE / f"{name}.meshmaster"
    if "--out" in sys.argv: path = Path(sys.argv[sys.argv.index("--out") + 1])
    k = 2
    while path.exists() and "--out" not in sys.argv:
        path = HERE / f"{name}_{k}.meshmaster"; k += 1
    scene.finish(str(path))
    for m in scene.project.models: print(f"{m.name:20}{m.triangle_count:7}")
    print(path, path.stat().st_size // 1024, "KB,", scene.project.project_polygon_count(), "triangles,", len(scene.project.models), "models")


if __name__ == "__main__":
    save(build(), "fallingwater_v2")
