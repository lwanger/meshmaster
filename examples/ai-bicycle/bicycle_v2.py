# Version 2 (after "The seat and the pedals are blocky").
# A 1:10 road bicycle, built in millimeters. x runs front (+x) to back, y across, z up.
project.set_unit("millimeter")


def link(p1, p2, d, y=0.0, name=None):
    """A round tube between two points in the x-z plane at height y, a little long so joints overlap."""
    dx, dz = p2[0] - p1[0], p2[1] - p1[1]
    length = math.sqrt(dx * dx + dz * dz) + d * 0.6
    tube = project.add_shape("cylinder", diameter=d, height=length, segments=24, name=name or "tube")
    project.rotate("y", math.degrees(math.atan2(dx, dz)))
    project.move_to(x=(p1[0] + p2[0]) / 2, y=y, z=(p1[1] + p2[1]) / 2)
    return tube


def across(x, y, z, d, length, name=None):
    """A round bar running across the bike (along y) with its middle at (x, y, z)."""
    bar = project.add_shape("cylinder", diameter=d, height=length, segments=32, name=name or "bar")
    project.rotate("x", 90)
    project.move_to(x=x, y=y, z=z)
    return bar


def block(x, y, z, size, name=None):
    part = project.add_shape("box", size=size, name=name or "block")
    project.move_to(x=x, y=y, z=z)
    return part


def blob(x, y, z, length, width, height, name):
    """A smooth flattened egg (a sphere stretched to length x width x height) centered at (x, y, z)."""
    egg = project.add_shape("sphere", diameter=10, segments=32, name=name)
    project.resize_to(x=length, y=width, z=height, keep_proportions=False)
    project.move_to(x=x, y=y, z=z)
    return egg


def pedal(x, y, z, name="pedal"):
    """A platform pedal: a rounded block on its own axle."""
    body = block(x, y, z, (9, 5.0, 1.5), name)
    project.select_all_edges(body)
    project.fillet(0.6)
    axle = across(x, y, z, 1.4, 6.5, "pedal axle")
    return [body, axle]


def join(parts, name):
    project.select(parts)
    return project.boolean("union", name=name)


def wheel(cx, cz, name):
    tire = project.add_shape("tube", outer_diameter=70, inner_diameter=61, height=4.5, segments=72, name="tire")
    project.rotate("x", 90)
    project.move_to(x=cx, y=0, z=cz)
    rim = project.add_shape("tube", outer_diameter=62, inner_diameter=57.5, height=3, segments=72, name="rim")
    project.rotate("x", 90)
    project.move_to(x=cx, y=0, z=cz)
    hub = across(cx, 0, cz, 7, 7, "hub")
    spoke = project.add_shape("cylinder", diameter=0.9, height=26.5, segments=8, name="spoke")
    project.move_to(x=cx, y=0, z=cz + 3 + 13.25)
    copies = project.array_around(axis="y", count=18, about=(cx, 0, cz))
    return join([tire, rim, hub, spoke] + list(copies), name)


REAR, FRONT = (0.0, 35.0), (100.0, 35.0)
BB, SEAT_TOP = (42.0, 27.0), (30.0, 67.0)
HEAD_LOW, HEAD_TOP = (88.0, 58.0), (84.0, 69.0)

rear_wheel = wheel(REAR[0], REAR[1], "Rear wheel")
front_wheel = wheel(FRONT[0], FRONT[1], "Front wheel")

# frame: main triangle, head tube, stays
frame = [
    link(BB, SEAT_TOP, 3.2, name="seat tube"),
    link((31.5, 65.5), (85.5, 66.5), 2.8, name="top tube"),
    link(BB, HEAD_LOW, 3.6, name="down tube"),
    link(HEAD_LOW, HEAD_TOP, 4.2, name="head tube"),
    across(BB[0], 0, BB[1], 5, 7, "bottom bracket"),
]
for side in (-3.6, 3.6):
    frame.append(link(BB, REAR, 1.8, y=side, name="chain stay"))
    frame.append(link((31.2, 62.0), REAR, 1.5, y=side, name="seat stay"))
frame.append(across(REAR[0], 0, REAR[1], 2, 14, "rear axle"))
frame_model = join(frame, "Frame")

# fork, stem and handlebars
fork = [block(88.5, 0, 58, (3.4, 9.5, 2.2), "crown")]
for side in (-4.4, 4.4):
    fork.append(link((88.5, 58), FRONT, 2.0, y=side, name="fork blade"))
fork.append(across(FRONT[0], 0, FRONT[1], 2, 14, "front axle"))
fork.append(link((84.5, 66), (82.5, 76), 3.0, name="steerer"))
fork.append(link((82.5, 76), (89, 77), 2.6, name="stem"))
fork.append(across(89, 0, 77, 2.4, 40, "handlebar"))
for side in (-20, 20):
    fork.append(link((89, 77), (95, 70), 2.4, y=side, name="drop"))
    fork.append(link((95, 70), (91, 65), 2.4, y=side, name="drop end"))
fork_model = join(fork, "Fork and bars")

# saddle and seat post: a flattened cone tapering to the nose, a rounded rear, a rounded tip, two rails
def taper(x_back, x_front, width, height, name):
    """A cone lying along x (wide end at x_back, narrow end at x_front), flattened to width x height."""
    cone = project.add_shape("cone", diameter=10, height=x_front - x_back, segments=40, name=name)
    project.rotate("y", 90)
    project.resize_to(x=x_front - x_back, y=width, z=height, keep_proportions=False)
    project.move_to(x=(x_back + x_front) / 2, y=0, z=78.4)
    return cone


seat = [link((31, 66), (28.5, 76.2), 2.6, name="seat post"),
        taper(26.0, 41.5, 9.8, 3.0, "saddle body"),
        blob(26.0, 0, 78.4, 8.0, 9.8, 3.0, "saddle rear"),
        blob(40.0, 0, 78.4, 5.5, 2.4, 2.4, "saddle nose")]
for side in (-1.6, 1.6):
    seat.append(link((24.0, 77.0), (36.0, 77.0), 0.9, y=side, name="saddle rail"))
seat_model = join(seat, "Seat")

# drivetrain: chainring, cog, chain, cranks, pedals
drive = [across(BB[0], 5.8, BB[1], 18, 1.0, "chainring"),
         across(REAR[0], 5.8, REAR[1], 6, 1.0, "cog"),
         across(BB[0], 0, BB[1], 3, 17, "spindle"),
         link((0, 38), (42, 36), 1.0, y=5.8, name="chain top"),
         link((0, 32), (42, 18), 1.0, y=5.8, name="chain bottom")]
right_end, left_end = (47.8, 11.0), (36.2, 43.0)
drive.append(link(BB, right_end, 2.4, y=7.8, name="crank"))
drive.append(link(BB, left_end, 2.4, y=-7.8, name="crank"))
drive.extend(pedal(right_end[0], 10.6, right_end[1]))
drive.extend(pedal(left_end[0], -10.6, left_end[1]))
drive_model = join(drive, "Drivetrain")

project.render("v2-saddle.png", view="iso", size=(800, 500), models=["Seat"])
project.render("v2-drivetrain.png", view="iso", size=(800, 600), models=["Drivetrain"])

bicycle = join([rear_wheel, front_wheel, frame_model, fork_model, seat_model, drive_model], "Bicycle")
info = project.describe()["models"]
print([(m["name"], m["size"], m["closed"], m["volume"]) for m in info])
project.render("v2-iso.png", view="iso", size=(1000, 700))
project.render("v2-side.png", view="front", size=(1000, 600))
