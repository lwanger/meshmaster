# Step 1 of 2 (then run louie_pieces.py).
# Louie, a cartoon black Lab sitting with a happy open mouth. Millimeters. He faces +x; y is across, z is up.
project.set_unit("millimeter")
SEG = 64
BLACK, BLUE, AMBER, PINK, WHITE = "#3c3c45", "#1e88d8", "#b8691c", "#e8788a", "#f5f5f5"
parts = {"coat": [], "collar": [], "eyes": [], "tongue": [], "pupils": [], "glints": []}
colors = {"coat": BLACK, "collar": BLUE, "eyes": AMBER, "tongue": PINK, "pupils": "#111114", "glints": WHITE}


def put(shape, part):
    project.set_appearance(shape, color=colors[part])
    parts[part].append(shape)
    return shape


def blob(part, pos, size, ry=0, rx=0, rz=0):
    """A sphere stretched to `size`, tilted (about x, then y, then z), centered at `pos`."""
    egg = project.add_shape("sphere", diameter=10, segments=SEG)
    project.resize_to(x=size[0], y=size[1], z=size[2], keep_proportions=False)
    for axis, angle in (("x", rx), ("y", ry), ("z", rz)):
        if angle:
            project.rotate(axis, angle)
    project.move_to(x=pos[0], y=pos[1], z=pos[2])
    return put(egg, part)


# --- body ---
blob("coat", (-7, 0, 17), (38, 36, 38))                    # rump
blob("coat", (3, 0, 25), (29, 31, 40), ry=12)              # chest
blob("coat", (3, 0, 40), (26, 27, 22))                     # neck
for s in (-1, 1):
    blob("coat", (-7, s * 14, 12.5), (30, 15, 27))         # thigh
    blob("coat", (7, s * 18, 3.6), (19, 10.5, 9), rz=s * 12)   # back foot
    blob("coat", (12, s * 8, 17), (12, 12, 36), ry=-4)     # front leg
    blob("coat", (17, s * 8.5, 4), (16, 13, 10))           # front paw
# tail, lying on the ground and curling round to his left
curl = project.add_shape("torus", ring_diameter=45, thickness=7.6, segments=SEG)
project.move_to(x=-3, y=0, z=3.4)
corner = project.add_shape("box", size=(40, 40, 20))
project.move_to(x=-23, y=20, z=3.4)
put(project.boolean("intersection", on=[curl, corner]), "coat")
blob("coat", (-21, 0.5, 4.6), (17, 9.5, 9.5), ry=-14)    # root, joined to the rump
blob("coat", (-3, 22.5, 3.4), (9, 8.1, 8.1))

# --- head ---
blob("coat", (2, 0, 60), (40, 43, 36))                     # skull
blob("coat", (8, 0, 53), (32, 38, 26))                     # cheeks
blob("coat", (18, 0, 56.5), (31, 21, 16), ry=8)            # bridge of the muzzle
for s in (-1, 1):
    blob("coat", (20.5, s * 6.5, 52), (26, 19, 17))        # upper lips, wide and blocky
    blob("coat", (15.6, s * 9.8, 68.6), (8, 12, 4.2), rx=-s * 8, ry=38)  # brow
    blob("coat", (-1, s * 18.5, 66), (19, 14, 8), rx=-s * 42)      # ear fold
    blob("coat", (0, s * 23.8, 55), (20, 7.5, 33), rx=s * 11)      # ear flap
blob("coat", (17, 0, 43.5), (27, 20, 8.5), ry=14)          # lower jaw
blob("coat", (32.5, 0, 57.8), (9, 14, 9.5))                # nose
blob("tongue", (23, 0, 44.8), (24, 12, 5), ry=17)
for s in (-1, 1):
    blob("eyes", (18, s * 10, 62.8), (7.5, 10, 11), rz=s * 24)
    blob("pupils", (20.6, s * 10.8, 62.8), (4, 7, 8), rz=s * 24)
    blob("glints", (21.7, s * 10.7 + 1.4, 64.8), (2, 2.4, 2.4), rz=s * 24)

# --- collar and bone tag ---
band = project.add_shape("torus", ring_diameter=26, thickness=4.6, segments=SEG)
project.resize_to(x=31, y=32, z=5.5, keep_proportions=False)
project.rotate("y", 10)
project.move_to(x=4, y=0, z=37)
put(band, "collar")
TX, TZ = 18.6, 27.5
ring = project.add_shape("torus", ring_diameter=4, thickness=1.6, segments=24)
project.rotate("y", 90)
project.move_to(x=TX, y=0, z=TZ + 4.2)
put(ring, "collar")
bar = project.add_shape("box", size=(5, 9, 4.4))
project.move_to(x=TX, y=0, z=TZ)
put(bar, "collar")
for s in (-1, 1):
    for t in (-1, 1):
        k = project.add_shape("cylinder", diameter=5, height=5, segments=32)
        project.rotate("y", 90)
        project.move_to(x=TX, y=s * 4.8, z=TZ + t * 2)
        put(k, "collar")

# --- toe lines, cut into the front paws ---
toes = []
for s in (-1, 1):
    for t in (-1, 1):
        cut = project.add_shape("sphere", diameter=10, segments=24)
        project.resize_to(x=9, y=1.3, z=9, keep_proportions=False)
        project.move_to(x=25, y=s * 8.5 + t * 2.3, z=5)
        project.set_appearance(cut, color="#111114")
        toes.append(cut)

for part, shapes in parts.items():
    if len(shapes) > 1:
        project.boolean("union", name="Louie " + part, on=shapes)
    else:
        project.rename(shapes[0], "Louie " + part)
floor = project.add_shape("box", size=(200, 200, 40), name="floor")
project.move_to(x=0, y=0, z=-20)
cut = project.boolean("difference", base="Louie coat", on=["Louie coat", floor] + toes)
project.rename(cut, "Louie coat")
