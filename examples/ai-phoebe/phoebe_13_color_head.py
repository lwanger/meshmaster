# Step 13 of 15. The color pieces of the head: where two parts share space, one is cut to fit the other, so each place has one color.
def cut_away(part, others):
    part = "Phoebe " + part
    for other in others:
        for shift in (0, .011, -.017, .029):                       # a hair to the side if surfaces almost touch
            cutter = project.duplicate("Phoebe " + other)[0]
            project.translate(x=shift, y=-shift, z=shift, on=cutter)
            try:
                project.rename(project.boolean("difference", base=part, on=[part, cutter]), part)
                break
            except ValueError:
                project.delete(on=cutter)
        else:
            print("could not cut", other, "out of", part)


cut_away("skin", ["eyes", "iris", "glasses", "lips", "smile", "brows", "lashes", "shirt", "hair"])
cut_away("eyes", ["iris", "pupils", "glints", "lashes"])
cut_away("iris", ["pupils", "glints", "lashes"])
cut_away("pupils", ["glints"])
cut_away("lips", ["smile"])
cut_away("hair", ["glasses", "shirt"])
print("closed:", all([m["closed"] for m in project.describe()["models"]]))
