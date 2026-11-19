# A block cut in half across the middle, with round pegs and holes so the two halves line up again.
# split gives back the two pieces: they are grouped, then a copy of the pair is set beside them.
project.set_unit("millimeter")
block = project.add_shape("box", size=(40, 20, 20), name="block")
middle = project.add_plane("x", 0, name="middle")
pieces = project.split(middle, models=block, joints={"kind": "pegs"})
halves = project.group(pieces, name="halves")
copies = project.duplicate(pieces, name="spare")
project.translate(y=30, on=copies)
project.set_view("fit")
