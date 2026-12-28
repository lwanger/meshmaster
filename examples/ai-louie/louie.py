# Step 1 of 4: shape and color the parts. Then louie_join.py, louie_one_piece.py and louie_pieces.py.
# Louie, a cartoon black Lab sitting with his head to one side. Millimeters.
# He faces -y (the front view); x is across, z is up.
project.set_unit("millimeter")
SEG = 56
COAT, BLACK, AMBER, WHITE = "#3f3f49", "#121215", "#c07a22", "#ffffff"
MOUTH, TONGUE, BLUE, SILVER = "#5c1f2a", "#ec7f92", "#1e88d8", "#c9ccd2"


def egg(at, size, color, name, rx=0, ry=0, rz=0, taper=None, seg=SEG):
    """A sphere stretched to `size`, reshaped by `taper` (factor, axis, hold, curve), turned, middle at `at`."""
    shape = project.add_shape("sphere", diameter=10, segments=seg, name=name)
    project.resize_to(x=size[0], y=size[1], z=size[2], keep_proportions=False, on=shape)
    if taper:
        project.taper(taper[0], axis=taper[1], hold=taper[2], curve=taper[3], on=shape)
    for axis, angle in (("x", rx), ("y", ry), ("z", rz)):
        if angle:
            project.rotate(axis, angle, on=shape)
    project.move_to(x=at[0], y=at[1], z=at[2], on=shape)
    project.set_appearance(shape, color=color)
    return shape


def limb(a, b, thick, thin, color, name):
    """A round-ended limb from a to b, `thick` at a and `thin` at b."""
    v = [b[k] - a[k] for k in range(3)]
    long = math.sqrt(sum(c * c for c in v))
    shape = project.add_shape("capsule", diameter=thick, length=long + thick, segments=48, name=name)
    project.move_to(x=0, y=0, z=long / 2, on=shape)
    project.taper(thin / thick, axis="z", curve="smooth", on=shape)
    project.rotate("y", math.degrees(math.acos(v[2] / long)), about="origin", on=shape)
    project.rotate("z", math.degrees(math.atan2(v[1], v[0])), about="origin", on=shape)
    project.translate(x=a[0], y=a[1], z=a[2], on=shape)
    project.set_appearance(shape, color=color)
    return shape

middle = project.add_plane("x", 0, name="middle")
# --- head ---
skull = egg((0, 0, 62), (41, 38, 36), COAT, "skull")
cheeks = egg((0, -4, 54.5), (34, 32, 25), COAT, "cheeks")
bridge = egg((0, -16, 58.5), (18, 33, 15), COAT, "bridge of the muzzle", rx=9, taper=(0.9, "y", "end", "bulge"))
lip = egg((5.5, -17, 53.6), (15.5, 27, 15.5), COAT, "lip", rz=-4)
nose = egg((0, -31, 59.4), (12.5, 8.5, 8.6), BLACK, "nose", taper=(0.72, "z", "end", "bulge"))
nostril = egg((2.9, -33.1, 58.8), (3.0, 2.6, 3.0), BLACK, "nostril", rz=28, seg=24)
# open, happy mouth
jaw = egg((0, -13.5, 43.8), (18.5, 30, 8), COAT, "lower jaw", rx=11)
inside = egg((0, -12, 47.5), (16.5, 27, 8), MOUTH, "mouth", rx=9)
tongue = project.add_shape("capsule", diameter=10, length=33, segments=48, name="tongue")
project.resize_to(x=11, y=3.6, z=33, keep_proportions=False, on=tongue)
project.bend(80, toward="front", axis="z", hold="start", part=(0.5, 1), on=tongue)
project.rotate("x", 98, on=tongue)
project.set_appearance(tongue, color=TONGUE)
project.move_to(x=0, y=-21, z=45.6, on=tongue)
# eyes: amber, under a soft lid
ex, ey, ez = 9.4, -15.4, 66
eye = egg((ex, ey, ez), (9.2, 7.6, 10), AMBER, "eye", rz=22)
pupil = egg((ex + 0.35, ey - 1.3, ez + 0.1), (6.8, 5.6, 7.6), BLACK, "pupil", rz=22)
# inside the eye: the floor of the pupil when he is printed in one color, 1.2 mm deep
inner = egg((ex, ey, ez), (6.8, 5.2, 7.6), AMBER, "inner eye", rz=22)
glint = egg((ex - 0.2, ey - 3.0, ez + 2.1), (2.5, 2.6, 2.7), WHITE, "glint", rz=22, seg=24)
spark = egg((ex + 1.9, ey - 2.15, ez - 1.6), (1.4, 3, 1.4), WHITE, "glint", rz=22, seg=24)
lid = egg((ex, ey + 3.0, ez + 3.2), (11.6, 10.6, 9.4), COAT, "eyelid", ry=4, rz=22)
# ear: set high, folding over and hanging, with a rounded tip
ear = project.add_shape("sphere", diameter=10, segments=SEG, name="ear")
project.resize_to(x=6.5, y=21, z=33, keep_proportions=False, on=ear)
project.taper(0.8, axis="z", hold="end", curve="smooth", on=ear)
project.bend(50, toward="left", axis="z", hold="start", on=ear)
project.set_appearance(ear, color=COAT)
project.rotate("y", 2, on=ear)
project.rotate("z", -22, on=ear)
project.move_to(x=20.5, y=1, z=60, on=ear)
project.mirror(plane=middle, on=[lip, nostril, eye, pupil, inner, lid, ear])
for g in (glint, spark):      # the light comes from one side, so the glints are copied, not mirrored
    c = project.duplicate(g)[0]
    project.translate(x=-2 * ex, on=c)
# looking up, with his head to one side
head = project.find()
NECK = (0, 4, 48)
project.rotate("x", -7, about=NECK, on=head)
project.rotate("y", 7, about=NECK, on=head)
project.rotate("z", 7, about=NECK, on=head)
project.translate(z=3, on=head)

# --- body, sitting up straight ---
neck = limb((0, 3, 30), (0, 0.5, 56), 32, 26, COAT, "neck")
chest = egg((0, -2, 28), (31, 27, 37), COAT, "chest", taper=(0.9, "z", "end", "bulge"))
body = egg((0, 7, 21), (35, 34, 46), COAT, "body", rx=14, taper=(0.8, "z", "start", "smooth"))
leg = limb((8.4, -6.5, 27), (9.2, -13, 6), 14, 10.5, COAT, "front leg")
thigh = egg((14.5, 8, 11.5), (15, 28, 24), COAT, "thigh", rz=8)


def paw(at, size, turn, name):
    """A paw with two toe lines cut into it."""
    base = egg(at, size, COAT, name)
    lines = []
    for d in (-0.17, 0.17):
        lines.append(egg((at[0] + d * size[0], at[1] - 0.46 * size[1], at[2] + 0.1), (0.9, 7.5, 8), BLACK, "toe line", seg=24))
    base = project.boolean("difference", base=base, on=[base] + lines, name=name)
    project.rotate("z", turn, about=at, on=base)
    return base


front = paw((9.6, -16, 4.2), (12.5, 16, 9.4), 6, "front paw")
back = paw((18, -6, 3.9), (11, 18, 8.4), 17, "back foot")
project.mirror(plane=middle, on=[leg, thigh, front, back])
tail = project.add_shape("capsule", diameter=8.6, length=42, segments=48, name="tail")
project.taper(0.5, axis="z", hold="start", curve="smooth", on=tail)
project.bend(80, toward="right", axis="z", hold="start", on=tail)
project.rotate("y", 28, on=tail)
project.rotate("z", 30, on=tail)
project.set_appearance(tail, color=COAT)
project.move_to(x=17, y=23, z=13.5, on=tail)

# --- a flat collar with a black buckle ---
CZ, TILT = 40, 8
collar = project.add_shape("tube", outer_diameter=32, inner_diameter=24, height=5.6, segments=96, name="collar")
project.move_to(x=0, y=0, z=0, on=collar)
project.set_appearance(collar, color=BLUE)
buckle = project.add_shape("tube", outer_diameter=33.8, inner_diameter=22, height=6.8, segments=96, name="buckle")
project.move_to(x=0, y=0, z=0, on=buckle)
bite = project.add_shape("box", size=(9.5, 12, 9))
project.move_to(x=0, y=-15, z=0, on=bite)
buckle = project.boolean("intersection", on=[buckle, bite], name="buckle")
project.rotate("z", 48, about="origin", on=buckle)
project.set_appearance(buckle, color=BLACK)
project.rotate("x", TILT, about="origin", on=[collar, buckle])
project.translate(y=1.2, z=CZ, on=[collar, buckle])
# --- bone tag with his name ---
bone = project.add_shape("box", size=(11, 2, 5.6))
project.move_to(x=0, y=0, z=0, on=bone)
knobs = []
for s in (-1, 1):
    for t in (-1, 1):
        k = project.add_shape("cylinder", diameter=5.6, height=2, segments=48)
        project.rotate("x", 90, on=k)
        project.move_to(x=s * 5.8, y=0, z=t * 2.3, on=k)
        knobs.append(k)
bone = project.boolean("union", on=[bone] + knobs, name="bone tag")
project.set_appearance(bone, color=BLUE)
word = project.add_text("**LOUIE**", size=2.9, depth=0.9, facing="front", name="name on tag")
project.move_to(x=0, y=-1.15, z=0, on=word)
project.set_appearance(word, color=WHITE)
loop = project.add_shape("torus", ring_diameter=4.4, thickness=1.5, segments=40, name="tag ring")
project.rotate("y", 90, on=loop)
project.move_to(x=0, y=0.4, z=5, on=loop)
project.set_appearance(loop, color=SILVER)
tag = [bone, word, loop]
project.rotate("x", -5, about="origin", on=tag)
project.rotate("y", 5, about="origin", on=tag)
project.translate(x=0, y=-16.3, z=30.4, on=tag)

# --- one group for each part he is made of, for louie_join.py ---
project.delete(middle)
first_words = {"coat": ("skull", "cheeks", "bridge", "lip", "lower", "eyelid", "ear", "neck", "chest", "body", "front", "thigh", "back", "tail"),
               "nose": ("nose",), "nostrils": ("nostril",), "mouth": ("mouth",), "tongue": ("tongue",), "eyes": ("eye",),
               "pupils": ("pupil",), "inner eyes": ("inner",), "glints": ("glint",), "collar": ("collar",), "buckle": ("buckle",),
               "tag": ("bone",), "name": ("name",), "ring": ("tag",)}
shapes = project.find()
for part, words in first_words.items():
    project.group([m for m in shapes if m.name.split()[0] in words], name=part + " parts")
