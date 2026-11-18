# A spiral stair: 16 steps, once around, each step 2 mm higher than the last.
project.set_unit("millimeter")
step = project.add_shape("box", size=(30, 8, 2))
project.move_to(x=20, y=0, z=1)          # 5 mm from the axis to the far end, 35 mm out
project.array_around(axis="z", count=16, angle=360, rise=2, about="origin")
