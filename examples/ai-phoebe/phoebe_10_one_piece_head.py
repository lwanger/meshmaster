# Step 10 of 15. The head as one solid, to print in one color. The pupils and the line of the smile are hollows, so they still show.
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


whole = project.duplicate("Phoebe skin")[0]
for part in ['eyes', 'iris', 'lips', 'lashes', 'brows', 'glasses', 'hair']:
    whole = work("union", whole, part)
for part in ['pupils', 'smile']:
    whole = work("difference", whole, part)
project.rename(whole, "One piece head")
