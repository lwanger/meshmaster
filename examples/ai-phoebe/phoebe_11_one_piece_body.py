# Step 11 of 15. The legs, the cardigan and the hands, each as one solid.
def work(kind, whole, part):
    """Joins a copy of a part to the whole, or cuts it out. A hair to the side if surfaces almost touch."""
    for shift in (0, .011, -.017, .029):
        copy = project.duplicate("Phoebe " + part)[0]
        project.translate(x=shift, y=-shift, z=shift, on=copy)
        try:
            return project.boolean(kind, base=whole, on=[whole, copy]) if kind == "difference" else project.boolean(kind, on=[whole, copy])
        except ValueError:
            project.delete(on=copy)
    print("could not", kind, part)
    return whole


for first, others, name in (("base", ["shoes", "pants"], "legs"), ("cardigan", ["buttons", "sleeve right", "sleeve left"], "cardigan"),
                            ("orange", ["orange piece", "hands"], "hands")):
    whole = project.duplicate("Phoebe " + first)[0]
    for part in others:
        whole = work("union", whole, part)
    project.rename(whole, "One piece " + name)
