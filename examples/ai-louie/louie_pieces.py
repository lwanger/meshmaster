# Step 4 of 4: cut the overlapping parts so that the color pieces fit together, and write them to one 3MF.
def cut_away(part, cutters):
    """Take the space of the cutters out of a part; the cutters stay."""
    part = "Louie " + part
    copies = [project.duplicate("Louie " + c)[0] for c in cutters]
    project.rename(project.boolean("difference", base=part, on=[part] + copies), part)


cut_away("coat", ["nose", "mouth", "tongue", "eyes", "pupils"])
cut_away("coat", ["collar", "buckle", "ring", "tag"])
cut_away("eyes", ["pupils", "glints"])
cut_away("pupils", ["glints"])
cut_away("mouth", ["tongue"])
cut_away("collar", ["buckle", "ring"])
cut_away("tag", ["name", "ring"])
parts = ["Louie " + p for p in ("coat", "nose", "mouth", "tongue", "eyes", "pupils", "glints", "collar", "buckle", "tag", "name", "ring")]
project.group(parts, name="Louie in color")     # a group arrives in the slicer as one object
project.export_3mf("louie.3mf", on=parts)
for m in project.describe()["models"]:
    print(m["name"], m["size"], m["closed"], m["volume"])
