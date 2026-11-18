# A block cut in half across the middle, with round pegs and holes so the two halves line up again.
project.set_unit("millimeter")
block = project.add_shape("box", size=(40, 20, 20))
middle = project.add_plane("x", 0)
project.select([block])
project.split(middle, keep="both", joints={"kind": "pegs"})
