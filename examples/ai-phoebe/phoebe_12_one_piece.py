# Step 12 of 15. The one piece: head, shirt, cardigan, hands and legs joined, to print in one color.
whole = project.duplicate("Phoebe shirt")[0]
for part in ("legs", "hands", "cardigan", "head"):
    whole = project.boolean("union", on=[whole, project.get("One piece " + part)])
project.rename(whole, "Phoebe one piece")
project.set_appearance(whole, color="#b9b4aa", visible=False)
project.select([])
