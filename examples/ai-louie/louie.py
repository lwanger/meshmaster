# Louie, a cartoon sitting black lab, in millimeters. He faces +x; y is across, z is up.
project.set_unit("millimeter")


def blob(x, y, z, length, width, height, name, tilt_y=0, tilt_x=0):
    """A smooth egg (a sphere stretched to length x width x height) centered at (x, y, z)."""
    egg = project.add_shape("sphere", diameter=10, segments=40, name=name)
    project.resize_to(x=length, y=width, z=height, keep_proportions=False)
    if tilt_y:
        project.rotate("y", tilt_y)
    if tilt_x:
        project.rotate("x", tilt_x)
    project.move_to(x=x, y=y, z=z)
    return egg


def join(parts, name):
    project.select(parts)
    return project.boolean("union", name=name)


parts = []
# flat base so he stands on the print bed
base = project.add_shape("cylinder", diameter=52, height=3, segments=64, name="base")
project.resize_to(x=56, y=44, z=3, keep_proportions=False)
project.move_to(x=1, y=0, z=1.5)
parts.append(base)

# body, chest, tail
parts += [blob(-4, 0, 19, 32, 28, 32, "body"),
          blob(5, 0, 26, 24, 24, 26, "chest"),
          blob(-19, 0, 6, 16, 6, 6, "tail", tilt_y=-20)]
# head: big and round, with a broad lab muzzle and a dark nose
parts += [blob(5, 0, 46, 38, 37, 33, "head"),
          blob(22, 0, 41, 21, 21, 15, "muzzle"),
          blob(31.5, 0, 43.5, 7, 11, 7.5, "nose")]
for s in (-1, 1):
    parts += [blob(-6, s * 12, 9, 22, 11, 17, "haunch"),                    # back legs
              blob(11, s * 7.5, 13, 9, 9, 22, "front leg"),
              blob(14.5, s * 7.5, 4.5, 14, 10, 6, "paw"),
              blob(19.5, s * 10.5, 51, 7, 5.5, 8, "eye"),               # big friendly eyes
              blob(1, s * 19.5, 41, 14, 5.5, 26, "ear", tilt_x=s * 14)]       # floppy ears
# collar and a bone-shaped tag
collar = project.add_shape("tube", outer_diameter=26, inner_diameter=18, height=4.5, segments=48, name="collar")
project.resize_to(x=27, y=25, z=4.5, keep_proportions=False)
project.move_to(x=5, y=0, z=30.5)
parts.append(collar)
parts += [blob(17.5, 0, 25.5, 3.4, 9, 9, "tag")]

louie = join(parts, "Louie")
info = project.describe()["models"]
print([(m["name"], m["size"], m["closed"], m["volume"]) for m in info])
for v in ("iso", "front", "back", "left", "right", "top"):
    project.render(v + ".png", view=v, size=(700, 600))
