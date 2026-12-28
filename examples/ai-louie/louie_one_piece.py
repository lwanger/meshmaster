# Step 3 of 4: join copies of all the parts into one solid, for printing in one color.
def copies(parts):
    return [project.duplicate("Louie " + part)[0] for part in parts]


coat = project.boolean("union", on=copies(["coat", "nose", "mouth", "tongue"]))
collar = project.boolean("union", on=copies(["collar", "buckle", "ring"]))
tag = project.boolean("union", on=copies(["tag", "name"]))
whole = project.boolean("union", on=[coat, collar, copies(["eyes"])[0]])
# the pupils are dents 1.2 mm deep with raised highlights, so the eyes still show without paint
whole = project.boolean("difference", base=whole, on=[whole] + copies(["pupils"]))
whole = project.boolean("union", on=[whole, tag] + copies(["inner eyes", "glints"]))
project.rename(whole, "Louie one piece")
project.delete("Louie inner eyes")
project.set_appearance(whole, color="#3f3f49")
project.export_stl("louie.stl", on=whole)
project.set_appearance(whole, visible=False)     # so the colored pieces show
