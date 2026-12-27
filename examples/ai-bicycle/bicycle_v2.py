# Version 2 (after "The seat and the pedals are blocky"): a new saddle and new pedals, the rest is left alone.
# Run it on version 1: meshmaster bicycle_v1.meshmaster --run bicycle_v2.py --save bicycle_v2.meshmaster --quit
METAL, RUBBER, LEATHER, AMBER = "#c4cad1", "#26262a", "#8f4f26", "#ef8a17"
BB, SEAT = (40.4, 27.0), (25.5, 77.5)      # (x, z) of the bottom bracket and the seat cluster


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


def ball(x, y, z, size, color, name, segments=32):
    part = project.add_shape("sphere", diameter=10, segments=segments, name=name)
    project.resize_to(x=size[0], y=size[1], z=size[2], keep_proportions=False, on=part)
    project.move_to(x=x, y=y, z=z, on=part)
    return paint(part, color)


def saddle():
    """A capsule: tapered to a long slim nose, flattened, trimmed underneath, given a dip and a groove."""
    top = (SEAT[0] - 0.284 * 15.5, SEAT[1] + 0.959 * 15.5)       # the top of the seat post
    x, z = top[0] + 1.5, top[1]
    pad = project.add_shape("capsule", diameter=15.5, length=28, segments=72, name="saddle")
    project.rotate("y", 90, on=pad)
    project.taper(0.3, axis="x", part=(0.12, 0.78), on=pad)
    project.resize_to(z=6.6, keep_proportions=False, on=pad)
    project.bend(13, toward="top", axis="x", hold="middle", on=pad)
    project.move_to(x=x, y=0, z=z + 3.2, on=pad)
    under = project.add_shape("box", size=(70, 40, 20), name="trim")          # tilted, so the nose keeps its depth
    project.move_to(x=x, y=0, z=z + 1.9 - 10, on=under)
    project.rotate("y", 3, about=(x, 0, z + 1.9), on=under)
    groove = ball(x - 2.0, 0, z + 5.6, (19, 2.4, 2.2), LEATHER, "groove", segments=48)
    return paint(project.boolean("difference", base=pad, on=[pad, under, groove], name="saddle"), LEATHER)


def pedal(s):
    """An open cage: toothed plates front and back, rods at the ends, a tapered barrel on the axle and amber reflectors."""
    a = math.radians(-20) + (0 if s < 0 else math.pi)
    x, y, z = BB[0] + 17 * math.cos(a), 13.5 * s, BB[1] + 17 * math.sin(a)
    made = []
    for f in (-1, 1):
        plate = project.add_shape("box", size=(0.9, 8.6, 1.9), name="pedal cage")
        project.select_all_edges(plate)
        project.fillet(0.3)
        project.move_to(x=x + 4.0 * f, y=y, z=z, on=plate)
        end = tube((x - 4.0, y + 3.7 * f, z), (x + 4.0, y + 3.7 * f, z), 1.3, METAL, "pedal cage")
        made += [paint(plate, METAL), end]
        for up in (-1, 1):
            for k in range(5):
                tooth = project.add_shape("cone", diameter=0.7, height=0.8, segments=16, name="pedal tooth")
                if up < 0:
                    project.rotate("x", 180, on=tooth)
                project.move_to(x=x + 4.0 * f, y=y + (k - 2) * 1.7, z=z + 1.05 * up, on=tooth)
                made.append(paint(tooth, METAL))
        amber = project.add_shape("box", size=(0.8, 4.4, 1.2), name="pedal reflector")
        project.move_to(x=x + 4.5 * f, y=y, z=z, on=amber)
        made.append(paint(amber, AMBER))
    made.append(tube((x, y - 3.9 * s, z), (x, y + 3.9 * s, z), 3.2, RUBBER, "pedal barrel", end=2.2))
    made.append(tube((x, 6.9 * s, z), (x, y - 3 * s, z), 1.5, METAL, "pedal axle"))
    return made


old = [m for m in project.models if m.name == "saddle"][0]
new = saddle()
project.move_to_group(new, project.group_of(old))
project.delete(old)
project.rename(new, "saddle")

project.delete([m for m in project.models if m.name.startswith("pedal")])
project.group(pedal(-1) + pedal(1), name="pedals")
project.select([])
