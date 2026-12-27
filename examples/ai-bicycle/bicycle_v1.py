# Version 1 ("Make a bicycle model").
# A classic single-speed road bicycle at 1:10, in millimeters. +x is forward, z is up, and the chain is on the
# bike's right side (-y), as on a real one.
project.set_unit("millimeter")

FRAME, RUBBER, TAN = "#15808a", "#26262a", "#c9995e"
METAL, STEEL, LEATHER, CREAM = "#c4cad1", "#70767e", "#8f4f26", "#f4ead2"

WHEEL_R = 34.0
REAR, FRONT, BB = (0.0, 34.0), (99.0, 34.0), (40.4, 27.0)     # (x, z) of the axles and the bottom bracket
SEAT, CROWN = (25.5, 77.5), (83.9, 68.1)                      # seat cluster; top of the fork
UP = (-0.292, 0.956)                                          # the steering axis, 73 degrees
CHAIN_Y = -4.7


def paint(part, color):
    project.set_appearance(part, color=color)
    return part


def tube(a, b, d, color, name, end=None, segments=32):
    """A round bar from point a to point b (x, y, z), d thick, tapering to `end` at b if given."""
    v = [b[k] - a[k] for k in range(3)]
    long = math.sqrt(sum(c * c for c in v))
    bar = project.add_shape("cylinder", diameter=d, height=long, segments=segments, name=name)
    if end:
        project.taper(end / d, axis="z", on=bar)
    project.rotate("y", math.degrees(math.acos(v[2] / long)), about="origin", on=bar)
    project.rotate("z", math.degrees(math.atan2(v[1], v[0])), about="origin", on=bar)
    project.translate(x=a[0], y=a[1], z=a[2], on=bar)
    return paint(bar, color)


def across(x, y, z, d, length, color, name, segments=48):
    """A round bar or disc lying across the bike, with its middle at (x, y, z)."""
    bar = project.add_shape("cylinder", diameter=d, height=length, segments=segments, name=name)
    project.rotate("x", 90, on=bar)
    project.move_to(x=x, y=y, z=z, on=bar)
    return paint(bar, color)


def ring(kind, x, y, z, color, name, **sizes):
    """A torus or tube standing in the plane of the wheels."""
    part = project.add_shape(kind, name=name, **sizes)
    project.rotate("x", 90, on=part)
    project.move_to(x=x, y=y, z=z, on=part)
    return paint(part, color)


def ball(x, y, z, size, color, name, segments=32):
    part = project.add_shape("sphere", diameter=10, segments=segments, name=name)
    project.resize_to(x=size[0], y=size[1], z=size[2], keep_proportions=False, on=part)
    project.move_to(x=x, y=y, z=z, on=part)
    return paint(part, color)


def along(p, distance, direction=UP):
    return (p[0] + direction[0] * distance, p[1] + direction[1] * distance)


def wheel(at, name):
    x, z = at
    tire = ring("torus", x, 0, z, RUBBER, name + " tire", ring_diameter=2 * WHEEL_R - 2.9, thickness=2.9, segments=96)
    wall = ring("torus", x, 0, z, TAN, name + " tire wall", ring_diameter=2 * WHEEL_R - 4.0, thickness=2.8, segments=96)
    rim = ring("tube", x, 0, z, METAL, name + " rim", outer_diameter=62.6, inner_diameter=58.6, height=2.0, segments=96)
    metal = [rim, across(x, 0, z, 2.4, 7.4, METAL, name + " hub"),
             across(x, 2.9, z, 5.4, 0.7, METAL, name + " hub flange"), across(x, -2.9, z, 5.4, 0.7, METAL, name + " hub flange")]
    for i, (side, lean) in enumerate(((1, 55), (1, -55), (-1, 55), (-1, -55))):      # crossed spokes, four sets of seven
        out = math.radians(360 / 28 * i)
        hub = out + math.radians(lean)
        spoke = tube((x + 2.1 * math.sin(hub), 2.9 * side, z + 2.1 * math.cos(hub)),
                     (x + 30.2 * math.sin(out), 0.25 * side, z + 30.2 * math.cos(out)), 0.6, METAL, name + " spoke", segments=8)
        metal += [spoke] + project.array_around(axis="y", count=7, about=(x, 0, z), on=spoke)
    return {"rubber": [tire], "tan": [wall], "metal": metal}


def fork_blade(y):
    """Straight, then swept forward to the axle: a cylinder tapered and bent over its lower part."""
    low, high = 0.01, 1.5
    for _ in range(60):                       # the bend that puts the axle 4.5 mm ahead of the steering axis
        t = (low + high) / 2
        long = 37.0 / (0.55 + 0.45 * math.sin(t) / t)
        low, high = (t, high) if 0.45 * long * (1 - math.cos(t)) / t < 4.5 else (low, t)
    blade = project.add_shape("cylinder", diameter=2.5, height=long, segments=32, name="fork blade")
    project.taper(0.6, axis="z", part=(0.3, 1), on=blade)
    project.bend(math.degrees(t), toward="left", axis="z", part=(0.55, 1), on=blade)
    project.rotate("y", 180 - math.degrees(math.asin(0.292)), about="origin", on=blade)
    project.translate(x=CROWN[0], y=y, z=CROWN[1], on=blade)
    return paint(blade, FRAME)


def frame():
    parts = [tube((BB[0], 0, BB[1]), (SEAT[0], 0, SEAT[1]), 3.0, FRAME, "seat tube")]
    head_low, head_top = along(CROWN, 1.0), along(CROWN, 15.0)
    a, b = along(CROWN, 12.4), along(CROWN, 3.8)
    parts += [tube((SEAT[0] + 0.5, 0, SEAT[1] - 1.8), (a[0], 0, a[1]), 2.8, FRAME, "top tube"),
              tube((BB[0], 0, BB[1]), (b[0], 0, b[1]), 3.5, FRAME, "down tube"),
              tube((head_low[0], 0, head_low[1]), (head_top[0], 0, head_top[1]), 4.2, FRAME, "head tube"),
              across(BB[0], 0, BB[1], 4.6, 7.0, FRAME, "bottom bracket shell")]
    for s in (-1, 1):
        parts += [tube((BB[0] - 1, 2.2 * s, BB[1] + 0.2), (REAR[0], 6.1 * s, REAR[1]), 2.0, FRAME, "chain stay", end=1.4),
                  tube((SEAT[0] - 0.2, 1.3 * s, SEAT[1] - 2.4), (REAR[0], 6.1 * s, REAR[1]), 1.5, FRAME, "seat stay", end=1.3),
                  across(REAR[0], 6.1 * s, REAR[1], 3.4, 1.2, FRAME, "dropout"),
                  fork_blade(4.4 * s),
                  across(FRONT[0], 4.4 * s, FRONT[1], 3.0, 1.1, FRAME, "fork end")]
    c = along(CROWN, 0.2)
    crown = project.add_shape("capsule", diameter=3.4, length=12.0, segments=32, name="fork crown")
    project.rotate("x", 90, on=crown)
    project.move_to(x=c[0], y=0, z=c[1], on=crown)
    return parts + [paint(crown, FRAME)]


def cockpit():
    """Headset, stem, drop bars, brake hoods and levers."""
    metal, leather = [], []
    for low, high, d in ((0.4, 1.4, 4.8), (14.6, 16.0, 4.8)):
        p, q = along(CROWN, low), along(CROWN, high)
        metal.append(tube((p[0], 0, p[1]), (q[0], 0, q[1]), d, METAL, "headset cup"))
    p, q = along(CROWN, 15.5), along(CROWN, 21.0)
    clamp = (q[0] + 10.5, q[1] + 1.0)
    metal += [tube((p[0], 0, p[1]), (q[0], 0, q[1]), 2.6, METAL, "steerer"), ball(q[0], 0, q[1], (3.2, 3.2, 3.2), METAL, "stem corner"),
              tube((q[0], 0, q[1]), (clamp[0], 0, clamp[1]), 2.5, METAL, "stem"),
              across(clamp[0], 0, clamp[1], 3.4, 4.6, METAL, "bar clamp"), across(clamp[0], 0, clamp[1], 2.4, 41, METAL, "handlebar top")]
    reach, r, tail = 3.5, 5.6, 5.0
    long = reach + math.pi * r + tail
    for s in (-1, 1):
        y = 20.5 * s
        drop = project.add_shape("cylinder", diameter=2.9, height=long, segments=32, name="taped drop")
        project.bend(180, toward="right", axis="z", part=(reach / long, (reach + math.pi * r) / long), on=drop)
        project.rotate("y", 90, about="origin", on=drop)
        project.translate(x=clamp[0], y=y, z=clamp[1], on=drop)
        leather += [paint(drop, LEATHER), ball(clamp[0], y, clamp[1], (2.9, 2.9, 2.9), LEATHER, "bar corner"),
                    tube((clamp[0], y, clamp[1]), (clamp[0], y - 9 * s, clamp[1]), 2.8, LEATHER, "bar tape")]
        hx, hz = clamp[0] + reach + 1.0, clamp[1] - 0.2
        hood = project.add_shape("capsule", diameter=3.1, length=11, segments=32, name="brake hood")
        project.bend(48, toward="left", axis="z", part=(0.45, 1), on=hood)      # the tip turns up, for the thumbs
        project.rotate("y", 82, about="origin", on=hood)
        project.translate(x=hx - 1.5, y=y, z=hz + 0.1, on=hood)
        leather.append(paint(hood, LEATHER))
        lever = project.add_shape("capsule", diameter=1.3, length=13, segments=20, name="brake lever")
        project.bend(35, toward="right", axis="z", on=lever)
        project.rotate("y", 180, about="origin", on=lever)
        project.move_to(x=hx + 7.0, y=y, z=hz - 4.0, on=lever)
        metal.append(paint(lever, METAL))
    return {"metal": metal, "leather": leather}


def seat():
    """The saddle is one ball: stretched, tapered to the nose, trimmed flat underneath and bent along its length."""
    top = along(SEAT, 15.5, (-0.284, 0.959))
    metal = [tube((SEAT[0] + 0.5, 0, SEAT[1] - 2), (top[0], 0, top[1]), 2.4, METAL, "seat post"),
             tube((SEAT[0] + 0.1, 0, SEAT[1] - 0.8), (SEAT[0] - 0.4, 0, SEAT[1] + 0.9), 3.8, METAL, "seat clamp"),
             across(top[0], 0, top[1], 2.8, 4.6, METAL, "saddle clamp")]
    pad = project.add_shape("sphere", diameter=10, segments=64, name="saddle")
    project.resize_to(x=27, y=15, z=6.5, keep_proportions=False, on=pad)
    project.taper(0.24, axis="x", curve="smooth", on=pad)
    project.move_to(x=top[0] + 1.5, y=0, z=top[1] + 3.0, on=pad)
    under = project.add_shape("box", size=(60, 40, 20), name="trim")
    project.move_to(x=top[0], y=0, z=top[1] + 2.0 - 10, on=under)
    pad = project.boolean("difference", base=pad, on=[pad, under], name="saddle")
    project.rename(pad, "saddle")
    for s in (-1, 1):
        metal.append(tube((top[0] - 7, 1.7 * s, top[1] + 0.9), (top[0] + 9, 1.0 * s, top[1] + 0.9), 0.9, METAL, "saddle rail", segments=16))
        metal.append(tube((top[0] - 7, 1.7 * s, top[1] + 0.9), (top[0] - 9, 2.2 * s, top[1] + 2.8), 0.9, METAL, "saddle rail", segments=16))
        metal.append(tube((top[0] + 9, 1.0 * s, top[1] + 0.9), (top[0] + 11.5, 0.6 * s, top[1] + 2.8), 0.9, METAL, "saddle rail", segments=16))
    return {"metal": metal, "leather": [paint(pad, LEATHER)]}


def pedal(x, y, z, s):
    body = project.add_shape("box", size=(8.4, 8.6, 2.2), name="pedal")
    project.select_all_edges(body)
    project.fillet(0.7)
    project.move_to(x=x, y=y + 6.4 * s, z=z, on=body)
    return [paint(body, RUBBER)], [tube((x, y, z), (x, y + 3 * s, z), 1.3, METAL, "pedal axle")]


def drivetrain():
    R, r, d = 8.7, 3.5, math.hypot(BB[0] - REAR[0], BB[1] - REAR[1])
    tilt, slant = math.atan2(BB[1] - REAR[1], BB[0] - REAR[0]), math.asin((R - r) / d)
    y = CHAIN_Y
    metal = [ring("tube", BB[0], y, BB[1], METAL, "chainring", outer_diameter=2 * R - 0.6, inner_diameter=2 * R - 4.2, height=0.7, segments=84),
             across(BB[0], 0, BB[1], 2.6, 14.6, METAL, "crank spindle"), across(REAR[0], 0, REAR[1], 1.8, 14.6, METAL, "rear axle"),
             across(FRONT[0], 0, FRONT[1], 1.8, 11.4, METAL, "front axle"),
             across(REAR[0], y + 0.8, REAR[1], 3.0, 2.2, METAL, "freewheel")]
    metal.append(across(REAR[0], y, REAR[1], 2 * r - 0.6, 0.7, METAL, "sprocket"))
    arm = tube((BB[0], y, BB[1]), (BB[0], y, BB[1] + R - 1.6), 2.4, METAL, "chainring arm", end=1.5, segments=20)
    metal += [arm] + project.array_around(axis="y", count=5, about=(BB[0], 0, BB[1]), on=arm)
    turn = math.radians(-20)
    rubber = []
    for s, a in ((-1, turn), (1, turn + math.pi)):
        x, z = BB[0] + 17 * math.cos(a), BB[1] + 17 * math.sin(a)
        metal += [tube((BB[0], 6.6 * s, BB[1]), (x, 6.6 * s, z), 2.4, METAL, "crank", end=1.9),
                  across(BB[0], 6.6 * s, BB[1], 3.8, 2.8, METAL, "crank boss"), across(x, 6.6 * s, z, 2.8, 2.4, METAL, "crank end")]
        body, axle = pedal(x, 6.9 * s, z, s)
        rubber += body
        metal += axle
    # the chain: links set along the loop around both sprockets
    straight = d * math.cos(slant)
    big, small = R * (math.pi + 2 * slant), r * (math.pi - 2 * slant)
    total = 2 * straight + big + small
    count = 2 * round(total / 1.9 / 2)
    nt, nb = tilt + math.pi / 2 + slant, tilt - math.pi / 2 - slant
    chain = []
    for i in range(count):
        s = total * i / count
        if s < straight:
            c, rad, a, go = REAR, r, nt, s
        elif s < straight + big:
            c, rad, a, go = BB, R, nt - (s - straight) / R, 0
        elif s < 2 * straight + big:
            c, rad, a, go = BB, R, nb, s - straight - big
        else:
            c, rad, a, go = REAR, r, nb - (s - 2 * straight - big) / r, 0
        x = c[0] + rad * math.cos(a) + go * math.cos(a - math.pi / 2)
        z = c[1] + rad * math.sin(a) + go * math.sin(a - math.pi / 2)
        link = project.add_shape("box", size=(2.4, 1.5 if i % 2 else 0.9, 1.05 if i % 2 else 0.8), name="chain link")
        project.rotate("y", 90 - math.degrees(a), about="middle", on=link)
        project.move_to(x=x, y=y, z=z, on=link)
        chain.append(paint(link, STEEL))
    return {"metal": metal, "rubber": rubber, "steel": chain}


def lettering():
    b = along(CROWN, 3.8)
    x, z = BB[0] + 0.56 * (b[0] - BB[0]), BB[1] + 0.56 * (b[1] - BB[1])
    text = project.add_text("**MeshMaster**", size=2.1, depth=0.9, facing="front", position=(x, -1.35, z),
                            spin=math.degrees(math.atan2(b[1] - BB[1], b[0] - BB[0])), name="lettering")
    return paint(text, CREAM)


def everything(made):
    return [m for part in made.values() for m in part]


project.group(everything(wheel(REAR, "rear")), name="rear wheel")
project.group(everything(wheel(FRONT, "front")), name="front wheel")
project.group(frame() + [lettering()], name="frame")
project.group(everything(cockpit()), name="handlebars")
project.group(everything(seat()), name="saddle")
drive = everything(drivetrain())
project.group([m for m in drive if not m.name.startswith("pedal")], name="drivetrain")
project.group([m for m in drive if m.name.startswith("pedal")], name="pedals")
project.select([])
