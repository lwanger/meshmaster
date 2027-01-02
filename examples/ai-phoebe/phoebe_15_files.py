# Step 15 of 15. The files: one piece for one color, and the pieces in color.
whole = project.get("Phoebe one piece")
pieces = [m for m in project.find("model") if m.name != whole.name]
project.export_stl("phoebe.stl", on=whole)
project.export_3mf("phoebe.3mf", on=pieces)
project.select([])
for m in project.describe()["models"]:
    print(m["name"], m["size"], "closed" if m["closed"] else "NOT CLOSED", m["triangles"])
