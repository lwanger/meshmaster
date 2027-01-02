# Step 14 of 15. The color pieces of the body: where two parts share space, one is cut to fit the other, so each place has one color.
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


cut_away("shirt", ["pants", "cardigan", "sleeve right", "sleeve left"])
cut_away("cardigan", ["buttons", "pants"])
cut_away("sleeve right", ["cardigan", "hands"])
cut_away("sleeve left", ["cardigan", "hands"])
cut_away("pants", ["shoes"])
cut_away("base", ["shoes"])
cut_away("orange", ["orange piece"])
cut_away("hands", ["orange", "orange piece"])
print("closed:", all([m["closed"] for m in project.describe()["models"]]))
