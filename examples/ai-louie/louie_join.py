# Step 2 of 4: join the shapes of each part, cut him flat underneath and hollow the nostrils.
def join(shapes):
    """Join shapes three at a time, then the results, which is quicker than one long chain."""
    while len(shapes) > 1:
        threes = [shapes[i:i + 3] for i in range(0, len(shapes), 3)]
        shapes = [project.boolean("union", on=few) if len(few) > 1 else few[0] for few in threes]
    return shapes[0]


for part in ("coat", "nose", "nostrils", "mouth", "tongue", "eyes", "pupils", "inner eyes", "glints", "collar", "buckle", "tag", "name", "ring"):
    shapes = list(project.get(part + " parts").members)
    project.ungroup(part + " parts")
    project.rename(join(shapes), "Louie " + part)
floor = project.add_shape("box", size=(200, 200, 40), name="floor")
project.move_to(x=0, y=0, z=-20)
for part, cutter in (("Louie coat", "floor"), ("Louie nose", "Louie nostrils")):
    project.rename(project.boolean("difference", base=part, on=[part, cutter]), part)
