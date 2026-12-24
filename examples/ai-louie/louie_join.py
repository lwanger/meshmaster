# Step 2 of 3: join the shapes of each part, and cut the coat flat underneath and between the toes.
def join(shapes):
    """Join shapes three at a time, then the results, which is quicker than one long chain."""
    while len(shapes) > 1:
        threes = [shapes[i:i + 3] for i in range(0, len(shapes), 3)]
        shapes = [project.boolean("union", on=few) if len(few) > 1 else few[0] for few in threes]
    return shapes[0]


for part in ("coat", "collar", "eyes", "tongue", "pupils", "glints"):
    shapes = list(project.get(part).members)
    project.ungroup(part)
    project.rename(join(shapes), "Louie " + part)
floor = project.add_shape("box", size=(200, 200, 40), name="floor")
project.move_to(x=0, y=0, z=-20)
toes = list(project.get("toe lines").members)
cut = project.boolean("difference", base="Louie coat", on=["Louie coat", floor] + toes)
project.rename(cut, "Louie coat")
