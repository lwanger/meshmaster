# AM/PM block: 3 x 2 x 1.5 inch, with a round hole in the top and sunk "AM" and "PM" lettering, split front/back
# with two short dovetails so the halves print in two colors. The three parts below are the scripts the
# assistant ran, one for each prompt (see docs/ai_example_am_pm.md).
# X is width (left/right), Y is depth (front is -Y), Z is height.

# ---- Prompt 1 and the answers to the questions: the block, the hole and the text ----

project.set_unit("inch")

W, D, H = 3.0, 2.0, 1.5
HOLE_D = 1.5                     # round hole, down from the top
HOLE_DEPTH = 1.0                 # 2/3 of the height, leaving a 0.5 inch floor
HOLE_X = -W / 2 + W / 3 + HOLE_D / 2   # the hole's left side is 1/3 of the way (1 inch) from the left edge
TEXT_SIZE, TEXT_DEPTH = 0.8, 0.06

block = project.add_shape("box", size=(W, D, H), name="block")
hole = project.add_shape("cylinder", diameter=HOLE_D, height=HOLE_DEPTH + 0.5, segments=96)
project.move_to(x=HOLE_X, y=0, z=H - HOLE_DEPTH + (HOLE_DEPTH + 0.5) / 2, on=hole)
project.select([block, hole])
part = project.boolean("difference", base=block)
project.rename(part, "AM/PM block")

project.select_face_toward("AM/PM block", "front")
project.add_text("**AM**", size=TEXT_SIZE, depth=TEXT_DEPTH, on_face=project.face_selection[0],
                 offset=-TEXT_DEPTH, operation="cut")
project.select_face_toward("AM/PM block", "back")
project.add_text("**PM**", size=TEXT_SIZE, depth=TEXT_DEPTH, on_face=project.face_selection[0],
                 offset=-TEXT_DEPTH, operation="cut")
project.select(None)
project.set_view("fit")
print(project.describe())
project.render("block-iso.png", view="iso")
project.render("block-top.png", view="top")
project.render("block-back.png", view="back")

# ---- Prompt 2: split into AM and PM halves with dovetails as high as the floor under the hole ----

JOINT_H = H - HOLE_DEPTH         # the floor under the hole: the dovetails are only this high
DT_COUNT, DT_WIDTH, DT_DEPTH = 2, 0.5, 0.3
TALL = 8.0                       # the blank is tall so the dovetails run up and down

# A blank the same width and depth as the block, split front/back with two dovetails that run top to bottom.
seam = project.add_plane("y", 0, name="seam")
blank = project.add_shape("box", size=(W, D, TALL), name="blank")
am_blank, pm_blank = project.split(seam, on=blank,
                                   joints={"kind": "dovetail", "count": DT_COUNT, "width": DT_WIDTH, "depth": DT_DEPTH})

# Each half's shape: the dovetailed blank up to JOINT_H, and a plain half above it, where the halves just meet flat.
shapes = []
for piece, y in [(am_blank, -D / 4), (pm_blank, D / 4)]:
    low = project.add_shape("box", size=(W + 0.2, D + 0.2, JOINT_H))
    project.select([piece, low])
    joint = project.boolean("intersection")
    top = project.add_shape("box", size=(W, D / 2, H - JOINT_H))
    project.translate(y=y, z=JOINT_H, on=top)
    shapes.append(project.boolean("union", on=[joint, top]))

# Cut the finished block (hole and text included) to each shape.
copy = project.duplicate("AM/PM block")[0]
project.select(["AM/PM block", shapes[0]])
am = project.boolean("intersection")
project.rename(am, "AM half")
project.select([copy, shapes[1]])
pm = project.boolean("intersection")
project.rename(pm, "PM half")

project.delete(["seam"])
project.select(None)
project.set_view("fit")
print(project.describe())
project.render("halves-iso.png", view="iso")
project.render("halves-bottom.png", view="bottom")
project.render("pm-half.png", view="iso", models=["PM half"])

# ---- Prompt 3: save each half as its own file to print ----

# One STL per half, in millimeters (what slicers expect). Each half already sits flat on its bottom.
project.export_stl("am_half.stl", unit="millimeter", on="AM half")
project.export_stl("pm_half.stl", unit="millimeter", on="PM half")
