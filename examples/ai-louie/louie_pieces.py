# Step 3 of 3: from the overlapping parts, make one solid piece and a set of color pieces that fit together.
names = ["Louie " + n for n in ("coat", "collar", "eyes", "tongue", "pupils", "glints")]
coat, collar, eyes, tongue, pupils, glints = names
# In one color the pupils are dents 0.8 mm deep with a raised highlight, so the eyes still show without paint:
# hollow each pupil, then fill it again with a copy of the eye that is 0.8 mm smaller all round.
whole = project.boolean("union", keep_originals=True, name="whole", color_from=coat, on=[coat, collar, eyes, tongue])
whole = project.boolean("difference", base=whole, name="whole", on=[whole] + project.duplicate(pupils))
fill = []
for s in (-1, 1):
    eye = (18, s * 10, 62.8)
    # the smaller eye, then the highlight, which ends level with the front of the eye
    for size, at in (((5.9, 8.4, 9.4), eye), ((3, 2.4, 2.4), (20.1, s * 9.67 + 1, 64.5))):
        egg = project.add_shape("sphere", diameter=10, segments=40)
        project.resize_to(x=size[0], y=size[1], z=size[2], keep_proportions=False)
        project.move_to(x=at[0], y=at[1], z=at[2])
        project.rotate("z", s * 24, about=eye)
        fill.append(egg)
project.boolean("union", name="Louie one piece", color_from=whole, on=[whole] + fill)


def cut_away(base, cutters):
    """Remove copies of the cutters from `base`; the cutters stay."""
    copies = []
    for c in cutters:
        copies += project.duplicate(c)
    cut = project.boolean("difference", base=base, on=[base] + copies)
    project.rename(cut, base)


cut_away(coat, [collar, eyes, tongue, pupils])
cut_away(eyes, [pupils, glints])
cut_away(pupils, [glints])
for m in project.describe()["models"]:
    print(m["name"], m["size"], m["closed"], m["volume"])
project.group(names, name="Louie in color")     # a group arrives in the slicer as one object
project.select(names)
project.export_3mf("louie.3mf")
project.export_stl("louie.stl", on="Louie one piece")
project.set_appearance("Louie one piece", visible=False)     # so the colored pieces show
