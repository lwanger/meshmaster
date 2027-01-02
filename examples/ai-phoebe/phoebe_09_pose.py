# Step 9 of 15. The pose: the head turns a little toward the orange and tips to one side. Then everything goes into one group.
head = ["Phoebe " + n for n in ("skin", "hair", "glasses", "lips", "smile", "brows", "lashes", "eyes", "iris", "pupils", "glints", "teeth")]
head = [m for m in project.find("model") if m.name in head]
project.rotate("y", 3.5, about=(0, 0, 64), on=head)
project.rotate("z", 5, about=(0, 0, 64), on=head)
for name, keep in (("hair", .35), ("skin", .45), ("cardigan", .5), ("shirt", .3), ("pants", .3), ("shoes", .5), ("hands", .6)):
    project.reduce_polygons(on="Phoebe " + name, keep=keep)       # fewer triangles where the shape does not need them
project.translate(z=1.25, on=project.find("model"))               # the stand on the floor
sleeves = project.find("model", name="Phoebe sleeve*")
for n, sleeve in enumerate(sleeves):
    project.rename(sleeve, "Phoebe sleeve " + ("right", "left")[n])
project.group(project.find("model"), name="Phoebe")
project.select([])
