# Step 3 of 3: from the overlapping parts, make one solid piece and a set of color pieces that fit together.
names = ["Louie " + n for n in ("coat", "collar", "eyes", "tongue", "pupils", "glints")]
coat, collar, eyes, tongue, pupils, glints = names
# In one color the pupils are hollows, so the eyes still show without paint.
whole = project.boolean("union", keep_originals=True, name="whole", color_from=coat, on=[coat, collar, eyes, tongue])
hollows = project.duplicate(pupils)
project.boolean("difference", base=whole, name="Louie one piece", on=[whole] + hollows)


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
project.export_stl("louie.stl", on="Louie one piece")
project.set_appearance("Louie one piece", visible=False)     # so the colored pieces show
