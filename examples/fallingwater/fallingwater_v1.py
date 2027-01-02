"""Build a model of Fallingwater (Frank Lloyd Wright, 1936-39) as a MeshMaster project.

Run from the repo folder:  .venv/Scripts/python examples/fallingwater/fallingwater_v1.py
Writes examples/fallingwater/fallingwater_v1.meshmaster (a number is added when that name is taken).

Everything below is in real feet; the project is saved in millimeters at 1:100.
x is east, y is north, z is up. x=0, y=0 is the south-west corner of the living room, z=0 its floor.
MeshMaster's view has no shadows or textures, so the shade each bit of surface gets from the sky is worked
out here and put into its color: each material is a handful of models, one per tone.
"""
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from smlibpy.mesh import Mesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from meshmaster.project import Project  # noqa: E402

FT = 3.048  # millimeters per foot at 1:100
rng = np.random.default_rng(1936)
solids = []  # boxes that block light: (x0, y0, z0, x1, y1, z1)
quads = {}   # material -> list of (n, 4, 3) arrays
LIT = {}     # material -> one shade per piece (True) or per quad (False)


def block(x0, x1, y0, y1, z0, z1):
    solids.append((x0, y0, z0, x1, y1, z1))


# ---------------------------------------------------------------- shapes
def rounded_box(x0, x1, y0, y1, z0, z1, r=0.28, step=1.0):
    """Quads of a box with rounded edges, cut small enough to carry shading."""
    lo, hi = np.array([x0, y0, z0], float), np.array([x1, y1, z1], float)
    r = min(r, (hi - lo).min() / 2 - 1e-4)
    t = r * (1 - np.tan(np.radians([45, 30, 15, 0])))
    nodes = []
    for k in range(3):
        a, b = lo[k] + r, hi[k] - r
        mid = np.linspace(a, b, max(2, int(math.ceil((b - a) / step)) + 1))
        nodes.append(np.r_[lo[k] + t[:3], mid, (hi[k] - t[:3])[::-1]])
    out = []
    for k in range(3):
        i, j = (k + 1) % 3, (k + 2) % 3
        u, v = np.meshgrid(nodes[i], nodes[j], indexing="ij")
        for side in (0, 1):
            p = np.empty(u.shape + (3,))
            p[..., i], p[..., j], p[..., k] = u, v, (lo, hi)[side][k]
            inner = np.clip(p, lo + r, hi - r)
            d = p - inner
            p = inner + r * d / np.linalg.norm(d, axis=-1, keepdims=True)
            q = np.stack([p[:-1, :-1], p[1:, :-1], p[1:, 1:], p[:-1, 1:]], axis=2).reshape(-1, 4, 3)
            out.append(q if side else q[:, ::-1])
    return np.concatenate(out)


def plain_box(x0, x1, y0, y1, z0, z1):
    c = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)
    return c[[[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]]


def put(material, q):
    quads.setdefault(material, []).append(q)


def concrete(x0, x1, y0, y1, z0, z1, r=0.28, step=1.0):
    put("concrete", rounded_box(x0, x1, y0, y1, z0, z1, r, step))
    block(x0, x1, y0, y1, z0, z1)


def tray(x0, x1, y0, y1, z0, floor, top, walls="SWEN", thick=0.62):
    """A terrace: a slab with parapets on the named sides."""
    e = 0.03
    concrete(x0 + e, x1 - e, y0 + e, y1 - e, z0, floor)
    if "S" in walls: concrete(x0, x1, y0, y0 + thick, z0, top)
    if "N" in walls: concrete(x0, x1, y1 - thick, y1, z0, top)
    if "W" in walls: concrete(x0, x0 + thick, y0, y1, z0, top)
    if "E" in walls: concrete(x1 - thick, x1, y0, y1, z0, top)


def stone(x0, x1, y0, y1, z0, z1, holes=(), faces="SNWE", rough=1.0):
    """Ledge stone masonry round a dark core: long thin stones in courses, some standing well proud.
    holes: (face, low, high, z0, z1) left without stones."""
    put("mortar", plain_box(x0, x1, y0, y1, z0, z1))
    block(x0, x1, y0, y1, z0, z1)
    z, made = z0, []
    while z < z1 - 0.05:
        h = float(rng.choice([0.2, 0.28, 0.36, 0.48, 0.7], p=[.18, .3, .27, .17, .08]))
        if z + h > z1 - 0.14: h = z1 - z
        proud = rng.choice([0.0, 0.22], p=[.84, .16])
        for face in faces:
            along = (x0, x1) if face in "SN" else (y0, y1)
            a = along[0] - rng.uniform(0.02, 0.22) * rough
            end = along[1] + rng.uniform(0.02, 0.22) * rough
            while a < end - 1e-6:
                b = a + rng.uniform(0.8, 2.4) * (1 + 1.2 * rng.random())
                if end - b < 0.6: b = end
                split = h > 0.3 and rng.random() < .3
                for zz0, zz1 in (((z, z + h / 2), (z + h / 2, z + h)) if split else ((z, z + h),)):
                    pieces = [(a, b)]
                    for f, lo, hi, c, d in holes:
                        if f == face and c < (zz0 + zz1) / 2 < d:
                            pieces = [p for s, e in pieces for p in ((s, min(e, lo)), (max(s, hi), e)) if p[1] - p[0] > .05]
                    for s, e in pieces:
                        out = (0.05 + 0.2 * rng.random() ** 1.6 + proud * rng.random()) * rough
                        made.append((face, s, e, zz0 + 0.012, zz1 - 0.022, out))
                a = b + 0.02
        z += h
    boxes = []
    for face, a, b, c, d, out in made:
        deep = 0.35
        if face == "S": q = plain_box(a, b, y0 - out, y0 + deep, c, d)
        if face == "N": q = plain_box(a, b, y1 - deep, y1 + out, c, d)
        if face == "W": q = plain_box(x0 - out, x0 + deep, a, b, c, d)
        if face == "E": q = plain_box(x1 - deep, x1 + out, a, b, c, d)
        # knock the outer corners about a little, so no two stones catch the light alike
        key = {"S": (1, min), "N": (1, max), "W": (0, min), "E": (0, max)}[face]
        outer = np.isclose(q[..., key[0]], key[1](q[..., key[0]].min(), q[..., key[0]].max()))
        corner = rng.normal(0, 0.028 * rough, (2, 2))
        other = 1 - key[0]
        i = (q[..., other] > (a + b) / 2).astype(int)
        k = (q[..., 2] > (c + d) / 2).astype(int)
        q[..., key[0]] += np.where(outer, corner[i, k], 0)
        boxes.append(q)
    # a cap of flat stones
    xs = np.arange(x0, x1, 1.7)
    for xa in xs:
        ya = y0
        while ya < y1 - .05:
            yb = min(y1, ya + rng.uniform(1.2, 2.6))
            boxes.append(plain_box(xa + .03, min(x1, xa + 1.7) - .03, ya + .03, yb - .03, z1 - .2, z1 + rng.uniform(.03, .14)))
            ya = yb
    put("stone", np.concatenate(boxes))


def flags(x0, x1, y0, y1, z):
    """Flagstone paving."""
    y = y0
    while y < y1 - 0.1:
        yb = min(y1, y + rng.uniform(1.3, 2.6)); x = x0
        while x < x1 - 0.1:
            xb = min(x1, x + rng.uniform(1.5, 4))
            put("flagstone", plain_box(x + .04, xb - .04, y + .04, yb - .04, z - .05, z + .05))
            x = xb
        y = yb


def bar(a, b, w=0.17, material="window frames"):
    a, b = np.array(a, float), np.array(b, float)
    lo, hi = np.minimum(a, b) - w / 2, np.maximum(a, b) + w / 2
    put(material, plain_box(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))


def glazing(a, b, z0, z1, parts=1, rails=(), w=0.17, heavy=()):
    """Glass from a to b (each x, y) in red steel frames: `parts` bays, and rails at the given heights."""
    a, b = np.array(a, float), np.array(b, float)
    n = np.array([-(b - a)[1], (b - a)[0]]) / np.linalg.norm(b - a) * 0.03
    lo, hi = np.minimum(a, b) - abs(n), np.maximum(a, b) + abs(n)
    put("glass", plain_box(lo[0], hi[0], lo[1], hi[1], z0, z1))
    for i in range(parts + 1):
        p = a + (b - a) * i / parts
        bar((*p, z0), (*p, z1), w * (1.9 if i in heavy else 1))
    for z in (z0 + w / 2, z1 - w / 2, *rails):
        bar((*a, z), (*b, z), w)


def support(x):
    """A concrete wall under the living room, its front edge leaning out toward the stream."""
    y_bot, y_top, B = 17.3, 13.6, -2.3
    n = 12
    z = np.linspace(-12.6, B + .1, n + 1)
    y = y_bot + (y_top - y_bot) * (z - z[0]) / (z[-1] - z[0])
    for i in range(n):
        for s, xx in ((0, x), (1, x + 1.75)):
            ys = [np.linspace(y[i + d], 33, 13) for d in (0, 1)]
            q = np.array([[(xx, ys[0][k], z[i]), (xx, ys[0][k + 1], z[i]), (xx, ys[1][k + 1], z[i + 1]),
                           (xx, ys[1][k], z[i + 1])] for k in range(12)])
            put("concrete", q if s else q[:, ::-1])
        put("concrete", np.array([[(x, y[i], z[i]), (x + 1.75, y[i], z[i]), (x + 1.75, y[i + 1], z[i + 1]), (x, y[i + 1], z[i + 1])]]))
    block(x, x + 1.75, 16, 33, -12.6, B)


# ---------------------------------------------------------------- the house
def house():
    A, B, C, D = 2.75, -2.3, 11.8, 7.6      # first and second floor parapets: top, bottom
    # first floor terraces and slab
    tray(-14.5, 49.75, 0, 16.25, B, -0.05, A, "SWE")
    concrete(-14.5, -3.2, 15.63, 16.25, B, A)
    concrete(-3.5, 49.7, 16, 30.6, B, -0.05, step=1.6)
    concrete(-1.5, 49.7, 30, 47, B, -0.05, step=1.6)
    concrete(-3.5, -2.88, 16, 30.6, B, 2.2)
    concrete(49.13, 49.75, 0, 30, B, A)
    concrete(38, 48.8, 15.2, 16.0, -0.1, 1.5)                       # planter on the east terrace
    flags(-13.8, 49.1, .7, 15.6, 0); flags(-2.8, 49.1, 16.2, 34, 0)
    # second floor: master terrace to the south, guest terrace to the east, as one parapet
    tray(-0.25, 25.5, -6, 28, D, 8.7, C, "SW")
    concrete(24.88, 25.5, -6, 23.37, D, C)
    tray(25.0, 66, 22.75, 34, D, 8.7, C, "SE")
    concrete(0, 38, 27, 48, D, 8.7, step=1.6)
    flags(.5, 24.8, -5.3, 24.3, 8.75); flags(38.2, 65.3, 23.5, 33.8, 8.75)
    concrete(-3.75, 0.3, -1.25, 30.75, 6.85, 7.5)                   # long thin eave under the west parapet
    for x0, x1, y0, y1 in ((25.4, 38, -6, -5.1), (37.1, 38, -6, 22.9)):  # trellis over the east terrace
        concrete(x0, x1, y0, y1, 7.15, 7.95)
    for k in range(1, 9):
        concrete(25.4, 37.6, -6 + 3.25 * k, -5.25 + 3.25 * k, 7.2, 7.9, r=.15)
    # the great roof slab, and the third floor terrace standing on it
    concrete(-8.75, 40, 20.75, 31, 15.55, 16.4)
    concrete(38, 73, 20.75, 34.5, 15.55, 16.4)
    tray(2.5, 38, 28.25, 42, 15.6, 17, 20.25, "SE")
    concrete(2.5, 38, 41, 48, 15.6, 17, step=1.6)
    flags(2.7, 37.3, 28.9, 41.3, 17.05)
    concrete(2.5, 27.5, 37.2, 49.5, 23.6, 24.35)                    # roof of the third floor gallery
    concrete(-10.1, -0.9, 35, 41.5, 25.75, 26.5)                    # hood over the tall window
    # west side
    tray(-42.75, -13.4, 42.75, 60, 9.75, 11, 15.1, "SWN")
    flags(-42, -14, 43.5, 59.3, 11.05)
    tray(-18.25, -13.4, 43, 47.75, 17.8, 18.4, 20.8, "SWN")
    for z0, z1 in ((-1, 0), (7.7, 8.7), (16, 17), (26.9, 27.7)):    # floors inside the west tower
        concrete(-12, 2, 40.6, 54, z0, z1, step=2)
    # bridge from the second floor to the hillside, and the beams over the drive
    tray(20, 28, 48, 76, D, 8.7, C, "WE")
    concrete(19, 29, 49.3, 76, 15.6, 16.3, step=1.6)
    for k in range(7):
        x = 31 + 5.4 * k
        concrete(x, x + .8, 48.5 if x < 38 else 43.5 if x < 50 else 35.5, 66 - .28 * (x - 28), 6.95, 7.95, r=.2)
    concrete(38, 51, 36, 44, D, 8.7, step=1.6)
    concrete(38, 51, 34, 44, 15.6, 16.35, step=1.6)
    # supports under the living room
    for x in (11.75, 24, 36.25): support(x)
    # bridge over the stream
    concrete(86, 102, -10, 28, -1.9, -.3, step=1.6)
    concrete(86, 86.8, -10, 28, -1.9, 2.3); concrete(101.2, 102, -10, 28, -1.9, 2.3)

    # stone
    stone(-1.75, 2.5, 28, 39, -11, 33.1)                            # chimney
    window_w, window_w2 = ("W", 43.9, 46.6, 20.9, 26), ("W", 43.6, 47.5, 11.2, 15.6)
    stone(-13.75, -10, 38.75, 56.5, -14, 28.6, holes=(window_w, window_w2))
    stone(-10.4, 2, 53, 56.5, -2, 28.5, faces="SNE")
    stone(.4, 2.5, 44.5, 53.4, -2, 28.4, faces="SWE")
    stone(2, 34, 46.5, 49.5, -2, 23.7)
    stone(34.4, 38, 24, 38, -2, 15.6)
    stone(40.75, 50.5, 41.75, 44, -2, 15.6)
    stone(27.5, 29.6, 40, 48, 17, 25)
    stone(44, 66, 34, 36, -12.6, 15.6, faces="SN")
    stone(65.3, 69, 27.6, 36.2, -12.6, 15.6)
    stone(61, 65.4, 31.5, 34.2, 8.7, 15.6, faces="SW")
    stone(49.6, 53.2, 29.4, 34.2, -12.6, 2.9)
    stone(-2, 3, 18, 31, -12.5, B)                                  # pier at the falls
    stone(3, 50, 33, 35, -12.6, B, faces="S")
    stone(-1.75, 1.3, 14.5, 17.2, 0, D)
    stone(23.2, 26.2, 14.5, 17.2, 0, D)
    stone(53, 69, 20.5, 22, -13.5, -8.4)                            # plunge pool
    stone(67.5, 69, 21.9, 27.7, -13.5, -8.4)
    stone(69, 86, 22.5, 26.5, -13.5, -.3)
    stone(79, 86.5, -14.5, -9, -13.5, -.2); stone(101.5, 109, -14.5, -9, -13.5, -.2)
    stone(101.5, 109, 24, 29, -13.5, .2)

    # windows, first floor
    G = 7.0
    glazing((.35, .8), (25.2, .8), 2.6, D, 12, (3.9,), heavy=(0, 3, 6, 9, 12))
    glazing((.3, .8), (.3, 14.5), 0, D, 5, (), heavy=(0, 2, 5))
    glazing((25.2, .8), (25.2, 14.5), 0, D, 5, (2.4, 4, 5.6), heavy=(0, 5))
    glazing((-3.15, 16.4), (-3.15, 29.5), 2.1, 6.85, 3, (5.2, 6.1))
    glazing((-3.15, 16.4), (-1.8, 16.4), 2.1, 6.85, 1, (5.2, 6.1))
    glazing((26.2, 16.3), (37.9, 16.3), 0, D, 5, (2.4, 4, 5.6), heavy=(0, 3, 5))
    glazing((37.9, 16.3), (37.9, 24), 0, D, 3, (), heavy=(0, 3))
    # second floor
    glazing((3.1, 24.5), (25.4, 24.5), 8.7, 15.6, 10, (14,), heavy=(0, 3, 7, 10))
    glazing((3.1, 24.5), (3.1, 28.2), 8.7, 15.6, 1, (14,))
    glazing((25.5, 23.6), (37.9, 23.6), 11.7, 15.6, 7, (12.9, 14.2), heavy=(0, 7))
    glazing((37.9, 23.6), (37.9, 25), 11.7, 15.6, 1, (12.9, 14.2))
    # third floor
    glazing((2.5, 41.6), (27.5, 41.6), 17, 23.6, 10, (19.5, 22), heavy=(0, 10))
    # the three-storey corner window between the towers
    rails = np.arange(.3, 25.6, 1.42)
    glazing((-8, 37), (-8, 40.2), -1.2, 25.8, 1, rails, w=.2)
    glazing((-8, 37), (-5.75, 37), -1.2, 25.8, 1, rails, w=.2)
    glazing((-5.75, 37), (-1.5, 37), -1.2, 25.8, 1, rails, w=.13)
    glazing((-10.1, 40.2), (-8, 40.2), -1.2, 25.8, 1, rails[::3], w=.13)
    for f, a, b, z0, z1 in (window_w, window_w2):
        put("interior", plain_box(-13.79, -13.7, a, b, z0, z1))
        glazing((-13.86, a), (-13.86, b), z0, z1, 2, np.linspace(z0, z1, 5)[1:-1])
    # what shows through the glass
    for b in ((4, 34, 33, 33.3, 8.7, 15.6), (3, 27, 45.8, 46.1, 17, 23.6), (-9.6, -1, 46, 46.3, 0, 26.9),
              (26, 34.3, 30, 30.3, 8.7, 15.6), (17.6, 17.9, 24.8, 33, 8.7, 15.6)):
        put("interior", plain_box(*b)); block(*b)
    # hanging stair down to the stream
    n = 11
    for k in range(n):
        x, z = 28.2 + k * 1.02, -3.0 - k * .72
        concrete(x, x + .95, 7.3, 14.3, z - .22, z, r=.1, step=1.5)
        for y in (7.4, 14.2):
            bar((x + .5, y, z - .2), (x + .5, y, B), .11)
            bar((x + 1.0, y, z - .2), (x + 1.0, y, B), .11)
    concrete(39.4, 44, 6.9, 14.7, -11.5, -11, r=.15)
    for x in (39.8, 41.4, 43):
        for y in (7.1, 14.5): bar((x, y, -11.3), (x, y, B), .14)
    # rain spouts on the west parapet, and the chimney flues
    for y in (3.4, 8.4, 13.3, 18.3, 23.4):
        bar((-.5, y, 8.25), (-.1, y, 8.25), .26, "interior")
    for y in (31, 34, 37): put("interior", plain_box(-.6, 1.3, y - .8, y + .8, 33, 33.7))


# ---------------------------------------------------------------- shade
def shade(points, normals, directions=72):
    """shade_part over the points, shared out between half the processor's cores."""
    parts = max(1, min(6, (os.cpu_count() or 2) // 2))
    if len(points) < 20000: return shade_part((points, normals, directions, solids))
    jobs = [(p, n, directions, solids) for p, n in zip(np.array_split(points, parts * 4), np.array_split(normals, parts * 4))]
    with ProcessPoolExecutor(parts) as pool: return np.concatenate(list(pool.map(shade_part, jobs)))


def shade_part(job):
    """How much sky each point sees, 0 to 1, with a little light back from the ground and the walls."""
    points, normals, directions, solids = job
    k = np.arange(directions) + .5
    phi, r = k * 2.399963, np.sqrt(k / directions)
    local = np.c_[r * np.cos(phi), r * np.sin(phi), np.sqrt(1 - r * r)]
    hidden = [(-95, 35, -40, 69, 47, -1.3), (-95, 62, -40, 130, 110, 14), (-95, -20, -60, 130, 20, -12.5)]  # the ground
    boxes = np.array(solids + hidden, np.float32)
    total = np.zeros(len(points), np.float32)
    for s in range(0, len(points), 4000):
        p, n = points[s:s + 4000].astype(np.float32), normals[s:s + 4000]
        up = np.where(abs(n[:, 2:3]) > .9, [[1., 0, 0]], [[0, 0, 1.]])
        t = np.cross(up, n); t /= np.linalg.norm(t, axis=1, keepdims=True)
        b = np.cross(n, t)
        start = p + (n * .12).astype(np.float32)
        for d in local:
            v = (d[0] * t + d[1] * b + d[2] * n).astype(np.float32)
            v[abs(v) < 1e-5] = 1e-5
            lo = (boxes[None, :, :3] - start[:, None]) / v[:, None]
            hi = (boxes[None, :, 3:] - start[:, None]) / v[:, None]
            near = np.minimum(lo, hi).max(-1); far = np.maximum(lo, hi).min(-1)
            hit = ((far > np.maximum(near, 0.0)) & (near < 45) & (near > -0.05)).any(1)
            sky = np.where(v[:, 2] > 0, .80 + .2 * v[:, 2], .40)
            total[s:s + 4000] += np.where(hit, .13, sky)
    under = (points[:, 2] < -2.2) & (points[:, 0] > 3.3) & (points[:, 0] < 49) & (points[:, 1] > 13) & (points[:, 1] < 33.5)
    return total / directions * np.where(under, np.clip(1 - (points[:, 1] - 14) * .25, .22, 1), 1)


def normals_of(q):
    n = np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1])
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def visible(q):
    """Leave out quads buried inside a solid."""
    c, keep = q.mean(1), np.ones(len(q), bool)
    for b in solids:
        keep &= ~((c > np.array(b[:3]) + .1) & (c < np.array(b[3:]) - .1)).all(1)
    return q[keep]


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def tones(colors, count):
    """Group colors (n, 3) into `count` tones (k-means). Returns tone number of each, and the tones."""
    colors = colors * np.minimum(1, 250 / colors.max(1, keepdims=True))  # too bright: keep the hue
    order = np.argsort(colors.sum(1))
    centers = colors[order[np.linspace(0, len(order) - 1, count).astype(int)]].copy()
    for _ in range(14):
        which = np.concatenate([((c[:, None] - centers) ** 2).sum(-1).argmin(1) for c in np.array_split(colors, max(1, len(colors) // 20000))])
        for i in range(count):
            if (which == i).any(): centers[i] = colors[which == i].mean(0)
    return which, centers


def mesh_of(q):
    """Quads or triangles to a mesh in millimeters, with shared corners joined."""
    k = q.shape[1]
    v, back = np.unique(np.round(q.reshape(-1, 3), 4), axis=0, return_inverse=True)
    f = back.reshape(-1, k)
    t = f if k == 3 else np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]])
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    return Mesh(v * FT, t)


class Scene:
    def __init__(self):
        self.project = Project.new()
        self.project.set_unit("millimeter")
        self.groups = {}

    def add(self, group, name, q, color, opacity=None):
        if not len(q): return
        m = self.project.add_stl_mesh(mesh_of(q), name, "millimeter")
        self.project.set_appearance(m, color=tuple(int(round(min(255, max(0, c)))) for c in color))
        if opacity: self.project.set_appearance(m, opacity=opacity)
        self.groups.setdefault(group, []).append(m)

    def add_tones(self, group, name, q, colors, count):
        which, centers = tones(colors, count)
        for rank, i in enumerate(np.argsort(-centers.sum(1))):
            self.add(group, f"{name} {rank + 1}", q[which == i], centers[i])

    def finish(self, path):
        for name, models in self.groups.items(): self.project.group(models, name=name)
        self.project.select(None)
        self.project.save(path)


def curve(e):
    """Shade (0 to about .95) to how bright the color is drawn: the dark end lifted, as in a photo."""
    return .12 + .95 * np.clip(e / .9, 0, 1.05) ** .8


STONES = ["#a79f92", "#948c80", "#b9afa0", "#837c72", "#ab977d", "#9c9288", "#8d8f8e", "#c2b8a6", "#a08a74"]


def add_house(scene):
    q = visible(np.concatenate(quads["concrete"]))
    e = curve(shade(q.mean(1), normals_of(q)))
    dark = rgb("#a07c5e"); light = np.array([300., 252, 207])                   # the shadows of the ochre are warmer
    scene.add_tones("Concrete", "concrete", q, dark * .42 * (1 - e[:, None]) + light * e[:, None], 30)

    q = np.concatenate(quads["stone"]).reshape(-1, 6, 4, 3)        # one shade for each stone
    c = q.mean((1, 2)); core = np.array(solids)
    n = np.zeros_like(c)                                            # which way the stone faces: out of its wall
    best = np.full(len(c), np.inf)
    for b in core:
        inside = ((c > b[:3] - .4) & (c < b[3:] + .4)).all(1)
        for k in range(3):
            for s, face in ((-1, b[k]), (1, b[k + 3])):
                d = np.where(inside, abs(c[:, k] - face) + (.25 if k == 2 else 0), np.inf)
                pick = d < best
                best[pick] = d[pick]; n[pick] = np.eye(3)[k] * s
    e = curve(shade(c + n * .4, n))
    tint = np.array([rgb(h) for h in STONES])[rng.choice(len(STONES), len(c), p=[.18, .16, .13, .1, .1, .12, .09, .06, .06])]
    colors = tint * (e * rng.normal(1, .05, len(c)))[:, None] * 1.68
    which, centers = tones(colors, 16)
    for rank, i in enumerate(np.argsort(-centers.sum(1))):
        scene.add("Stone", f"stone {rank + 1}", q[which == i].reshape(-1, 4, 3), centers[i])
    scene.add("Stone", "mortar", np.concatenate(quads["mortar"]), rgb("#3d3833"))

    q = np.concatenate(quads["flagstone"]).reshape(-1, 6, 4, 3)
    c = q.mean((1, 2)); e = curve(shade(c + [0, 0, .1], np.tile([0., 0, 1], (len(c), 1)), 24))
    which, centers = tones(np.array([rgb("#a19a90"), rgb("#8b8780"), rgb("#aba08f")])[rng.integers(0, 3, len(c))] * e[:, None] * 1.25, 5)
    for i in range(5): scene.add("Stone", f"flagstone {i + 1}", q[which == i].reshape(-1, 4, 3), centers[i])

    scene.add("Windows", "window frames", np.concatenate(quads["window frames"]), rgb("#7d3430"))
    scene.add("Windows", "interior", np.concatenate(quads["interior"]), rgb("#2b2420"))
    scene.add("Windows", "glass", np.concatenate(quads["glass"]), rgb("#26302f"), .62)


if __name__ == "__main__":
    house()
    scene = Scene()
    add_house(scene)
    if "--house" not in sys.argv:
        sys.path.insert(0, str(HERE))
        from fallingwater_v1_landscape import add_landscape
        add_landscape(scene)
    path = HERE / "fallingwater_v1.meshmaster"
    if "--out" in sys.argv: path = Path(sys.argv[sys.argv.index("--out") + 1])
    k = 2
    while path.exists() and "--out" not in sys.argv:
        path = HERE / f"fallingwater_v1_{k}.meshmaster"; k += 1
    scene.finish(str(path))
    print(path, scene.project.project_polygon_count(), "triangles,", len(scene.project.models), "models")
