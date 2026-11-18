# A 40 x 20 x 20 mm block with an 8 mm hole through it.
# Import it from Scripts > Import script..., then Scripts > Run script.
project.set_unit("millimeter")
box = project.add_shape("box", size=(40, 20, 20))
hole = project.add_shape("cylinder", diameter=8, height=30)
project.move_to(x=0, y=0, z=10)          # through the middle of the box, poking out of both faces
project.select([box, hole])
project.boolean("difference")
