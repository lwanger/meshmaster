# Version 3 (after "The front of the seat is too pointed"): only the saddle is made again.
# Run it on version 2: meshmaster bicycle_v2.meshmaster --run bicycle_v3.py --save bicycle_v3.meshmaster --quit
LEATHER = "#8f4f26"
SEAT = (25.5, 77.5)      # (x, z) of the seat cluster


def paint(part, color):
    project.set_appearance(part, color=color)
    return part


def ball(x, y, z, size, color, name, segments=32):
    part = project.add_shape("sphere", diameter=10, segments=segments, name=name)
    project.resize_to(x=size[0], y=size[1], z=size[2], keep_proportions=False, on=part)
    project.move_to(x=x, y=y, z=z, on=part)
    return paint(part, color)


def saddle():
    """A capsule: tapered to a slim nose with a round end, flattened, trimmed underneath, given a dip and a groove."""
    top = (SEAT[0] - 0.284 * 15.5, SEAT[1] + 0.959 * 15.5)       # the top of the seat post
    x, z = top[0] + 1.5, top[1]
    pad = project.add_shape("capsule", diameter=8, length=27, segments=72, name="saddle")
    project.rotate("y", 90, on=pad)
    project.taper(0.4, axis="x", part=(0.1, 0.75), on=pad)
    project.resize_to(y=15.5, z=7.0, keep_proportions=False, on=pad)
    project.bend(13, toward="top", axis="x", hold="middle", on=pad)
    project.move_to(x=x, y=0, z=z + 3.2, on=pad)
    under = project.add_shape("box", size=(70, 40, 20), name="trim")          # tilted, so the nose keeps its depth
    project.move_to(x=x, y=0, z=z + 1.9 - 10, on=under)
    project.rotate("y", 3, about=(x, 0, z + 1.9), on=under)
    groove = ball(x - 2.0, 0, z + 5.6, (19, 2.4, 2.2), LEATHER, "groove", segments=48)
    return paint(project.boolean("difference", base=pad, on=[pad, under, groove], name="saddle"), LEATHER)


old = [m for m in project.models if m.name == "saddle"][0]
new = saddle()
project.move_to_group(new, project.group_of(old))
project.delete(old)
project.rename(new, "saddle")
project.select([])
