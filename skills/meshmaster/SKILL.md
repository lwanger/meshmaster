---
name: meshmaster
description: Make or change 3D models (STL meshes, .meshmaster projects) with MeshMaster. Use when asked to build, modify, check, repair, color or render a 3D-printable model, such as a box with a hole, a split with pegs, text on a part, a spiral stair, or a figure or animal made from photos.
---

# Working with MeshMaster

MeshMaster is driven by a Python script that is given a variable called `project`. You write the script, run it, look at the picture it renders, and save.

## Before you build: ask about what is vague

Read the request for anything a maker would need that it leaves open, and ask about it before changing anything. Ask everything in one message, as a numbered list. Give each question two or three concrete answers to pick from, your recommendation first and why. The person can answer by number, in their own words, or with "use your suggestions".

Things that are often left open, with the kinds of answers to offer:

- **A hole:** how big ("8 mm across, for an M8 bolt; or 22 mm, to hold a 608 bearing"), where, which face it goes into, and whether it goes all the way through ("all the way through; or 15 mm deep, leaving a 5 mm floor").
- **A box or plate:** the overall size and the unit, and whether edges are rounded ("1 mm fillet on every edge; or sharp").
- **Text:** the words, which face, how tall the letters are, raised or sunk ("sunk 0.6 mm, so it prints cleanly; or raised 1 mm"), and the font.
- **A split or joint:** where it divides the part, what kind of joint ("pegs; or a dovetail that slides together"), which way the pieces go together, and the clearance ("0.2 mm for a snug fit on most printers").
- **Anything that crosses another feature:** say what will happen ("the hole would cut into the dovetail") and ask which should move.
- **A figure, an animal or a likeness:** the pose, the height, and one color or separate color pieces. Ask only about those: the person will mostly steer by reacting to pictures (see "Figures, animals and likenesses").
- **The printer:** the bed size, if the part might not fit.

Skip the questions when the request already says what is needed, or the person asks you not to ask: pick the plainest reading and say which you took. Do the same for a value that is easy to change afterward, such as a fillet radius, and for anything still open after they answer. Then say in one line what you will build, and build it.

## Before you build: find out where the person will see it

Skip this inside MeshMaster's own Assistant panel, which already works in the window the person is looking at.

The person can watch the work only in their own MeshMaster window, with Tools > Let an assistant connect turned on. Call the `session_info` tool if you have the MeshMaster tools, else run `meshmaster session list`, and say which of these you chose in the same message as your questions:

- **A window is listed:** work in it, so the person sees each change as it happens.
- **No window is listed, and you are on the person's own computer:** say so, and ask whether they want to open one and turn that on, or have you build separately and hand them the file.
- **You are not on the person's computer** (a cloud machine, a container, a remote server): say up front that you will build a copy they will not see live, and hand over the `.meshmaster` file at the end. If your tools can run work on their computer instead, offer that.

Don't start a headless session or a `--run` command in place of their window without saying so.

## The loop

1. Write `work.py` (the calls are listed in `docs/scripts.md` in the MeshMaster repo; `project.set_unit("millimeter")` first).
2. Run it:
   ```
   meshmaster base.meshmaster --run work.py --save result.meshmaster --quit
   ```
   Leave out the file to start from an empty project. The program opens only `.meshmaster` files: to start from an STL, call `project.load_stl(path, unit)` in the script and `project.select([model])` if the next call needs it. STL files carry no unit, so say which one you assumed. `--save result.stl` writes all models as one STL. `--run` and `--save` can each be repeated (`--save a.meshmaster --save a.stl`). Output ends with exit code 0, or 1 with the file, line and reason on stderr, and nothing is saved on a failure.
3. Check what you made. End the script with:
   ```python
   print(project.describe())          # sizes, volume, closed or not, groups, planes
   project.render("look.png", view="sheet")   # iso, front, top and right in one picture: look at it
   ```
   Check the sizes against the request, and that every model you mean to print is `closed`.
4. Report: what was made, its size, the file written, anything that differs from the request.

## Look as you go

- Render after each stage that changes how the model looks, and compare it with the request or the photo before adding detail. A wrong proportion is cheap to fix before the details sit on it.
- `view="sheet"` shows four views at once. Single views are "iso", "front", "back", "left", "right", "top" and "bottom"; `models=[...]` draws only those, and a larger `size` shows small features.
- Renders are in perspective, so parallel edges look converging. Trust `describe()` for dimensions, or draw with `perspective=False`.
- Look for what numbers miss: a part hidden inside another, a feature floating off the surface, a piece facing the wrong way.

## Use the MeshMaster tools when you have them

If your tools include MeshMaster's own (`run_script`, `describe_project`, `render_view`, `session_info` and the rest, from the `meshmaster` MCP server; some clients list them as `mcp__meshmaster__run_script` and load them on request), use them for all work in a session or in the person's window, and do not run `meshmaster session` commands. A tool call is answered in a fraction of a second. Each `meshmaster session` command starts the whole program again first, which takes several seconds every time.

| Instead of | Call |
| --- | --- |
| `meshmaster session list` | `session_info` (says whether it is the person's window, and the models in it) |
| `meshmaster session run work.py` | `run_script` with the code |
| `meshmaster session eval` | `evaluate` |
| `meshmaster session describe` | `describe_project` |
| `meshmaster session render` | `render_view` (the picture comes back to you) |
| `meshmaster session marks folder` | `look_at_marks` (what the person drew on their view, as pictures and data) |
| `meshmaster session help fillet` | `script_reference` with the search |
| `meshmaster session undo`, `redo`, `save` | `undo`, `redo`, `save_project` |

With either, keep the number of round trips small:

- Put the whole step in one script: select, change, then `print(project.describe()["models"])`. One `run_script` then does the work and reports it. For a simple edit (a hole, a chamfer) one picture at the end is enough. For anything judged by eye, look after each stage: see "Look as you go".
- Look a call up with `script_reference` (or `meshmaster session help`) before reading MeshMaster's source.
- Never find something by trying candidates one call at a time (one edge per call, one size per call). Loop inside one script, and use `try` / `except ValueError` there to test what the kernel accepts.
- If the shell is all you have, start commands with `uv run --no-sync meshmaster ...` in a checkout, not plain `uv run`, which first re-checks the installation.

## A session that stays open

For a longer job, or to work on the project the person has open in the window, use a session instead of rerunning a whole script each time:

```
meshmaster session list                          # what is running: a window (Tools > Let an assistant connect) or a headless one
meshmaster session serve &                       # start a headless one if none is (a .meshmaster file argument opens it)
meshmaster session run work.py                   # or -c 'code'; one undo step; the same calls as a script
meshmaster session render look.png --view front  # then look at the picture
meshmaster session describe                      # JSON: sizes, volumes, closed or not
meshmaster session undo                          # takes back a whole run
meshmaster session save result.meshmaster        # or .stl; then: meshmaster session stop (headless only)
```

A failed `run` changes nothing and says the line. If the person's window is the session, they see every change and can press Ctrl+Z: say what you are about to do, make small steps, and never `new` or `open` with `--force` in their window. If `session list` shows no window, follow "Before you build: find out where the person will see it" above. A test or check that succeeds in their window changes their model: undo it unless they asked for the change.

## When the person draws on the view

In their window the person can circle a part, point an arrow at it and add a note (**Mark up** in the Assistant panel). When they say "look at my marks", "this bit" or "here", read the marks before you ask what they mean: `look_at_marks`, or `meshmaster session --session window marks folder` and then look at the pictures it wrote.

- Work on the model each mark names with `in_front` true. One with `in_front` false is hidden behind it there, and is probably not meant.
- `points` are places on the surface, in project units: use them to find the face, edge or end that is meant.
- After the change, draw the same view again with that view's `camera` (`render_view(camera=...)`, or `session render again.png --camera 'JSON'`) and compare it with the picture without marks.
- If describing the place is what makes a request hard to follow, suggest that they draw it.

## Figures, animals and likenesses

- **Measure the photos first.** Note proportions as fractions of one length (face width, eye height and mouth width against the length of the face; the head against the whole figure) and build to those. Judging by eye costs several rounds of correction. `project.add_photo("front.jpg", view="front", height=120)` puts a photo on a plane behind the model; render that view with `perspective=False` and compare. When a real distance in it is known, `project.resize_photo(plane, a, b, distance)` sizes it. Photos are stored in the project file, so tell the person that sharing the project shares the photo; `project.remove_photo(plane)` takes it out.
- **Start with the head, and spend most of the work on the head and face.** People are far more sensitive to how a head and face look than to any other part: a small error in the eyes, the muzzle or the mouth spoils a figure whose body is right, and a plain body under a good face is fine. After each change to the head, draw it close up from the front, the side and three-quarters, compare it with the photos, and fix the worst thing you see. Expect several rounds, and do not go on to the body while something in the face still looks wrong. If steps are limited, simplify the body, not the face. The likeness is in the outline of the head and hair, then the few features that make this one recognizable (glasses, ears, a collar). Exaggerate those and leave the rest plain. Stop there and show front, side and back.
- **Offer choices early.** For a face, show two or three expressions side by side from the same angle and let the person pick, before finishing the body or making print files.
- **Build from few, large, overlapping shapes:** spheres stretched with `resize_to(..., keep_proportions=False)`, capsules for limbs, tapered and bent. Overlap them deeply. A crease shows where two meet. Fill it with `project.decrease(blend=2, on=[parts])`, which makes one smooth model of parts of one color; it also fills gaps narrower than twice the blend, so add eyes, toes and mouth lines afterward. If that call does not exist (an older MeshMaster), put joins where a real edge belongs (a hairline, a collar, a cuff), and make a face from one shape.
- **Make one side and mirror it:** `middle = project.add_plane("x", 0)`, then `project.mirror(plane=middle, on=[eye])`. `project.mirror("x")` alone mirrors across the middle of the selection, not across x=0. Then break the symmetry a little (a head tilt, one brow higher).
- **Set features on the surface by working out where it is.** On an ellipsoid centered at (cx, cy, cz) with half sizes a, b, c, the front (-y side) is at `cy - b * math.sqrt(1 - ((x - cx) / a) ** 2 - ((z - cz) / c) ** 2)`. Sink each feature in a little so it joins. Keep lines shallow: they look much stronger than their depth suggests.
- **Color each part as you build it** with `project.set_appearance(part, color="#8e1b3a")`, and join by color.
- When the person says what is wrong, change that and keep what they liked. Save each round under a new name so they can go back.

```python
def blob(at, size, color, tilt=0):
    """A sphere stretched to `size`, tipped about y, with its middle at `at`."""
    shape = project.add_shape("sphere", diameter=10, segments=48)
    project.resize_to(x=size[0], y=size[1], z=size[2], keep_proportions=False)
    project.rotate("y", tilt)
    project.move_to(x=at[0], y=at[1], z=at[2])
    project.set_appearance(shape, color=color)
    return shape

def limb(a, b, thick, thin, color):
    """A round-ended limb from point a to point b, `thick` at a and `thin` at b."""
    v = [b[k] - a[k] for k in range(3)]
    long = math.sqrt(sum(c * c for c in v))
    shape = project.add_shape("capsule", diameter=thick, length=long + thick, segments=32)
    project.move_to(x=0, y=0, z=long / 2)
    project.taper(thin / thick, axis="z", on=shape)
    project.rotate("y", math.degrees(math.acos(v[2] / long)), about="origin", on=shape)
    project.rotate("z", math.degrees(math.atan2(v[1], v[0])), about="origin", on=shape)
    project.translate(x=a[0], y=a[1], z=a[2], on=shape)
    project.set_appearance(shape, color=color)
    return shape

COAT = "#3c3c45"
middle = project.add_plane("x", 0)
eye = blob((5, -11.5, 42), (4, 4, 5), "#b8691c")
leg = limb((5, 0, 18), (8, -2, 2), 10, 7, COAT)
eyes = [eye] + project.mirror(plane=middle, on=[eye])
legs = [leg] + project.mirror(plane=middle, on=[leg])
coat = [blob((0, 0, 22), (24, 20, 26), COAT), blob((0, 0, 40), (26, 26, 24), COAT)] + legs
body = project.boolean("union", on=coat, name="coat")
eyes = project.boolean("union", on=eyes, name="eyes")
floor = project.add_shape("box", size=(100, 100, 40))      # trim the feet flat, so it stands
project.move_to(x=0, y=0, z=-19)
body = project.boolean("difference", base=body, on=[body, floor], name="body")
```

## Files for printing

- **One color:** one closed solid. Join copies of the parts (`keep_originals=True`), and sink or raise what only color showed: pupils cut in as hollows still read.
- **Several colors:** make one closed piece per color and set each piece's color. Parts that overlap must not share space, so cut each part with copies of the ones that show through it. Group the pieces of one figure and write them all to one 3MF (`project.export_3mf("figure.3mf", on=pieces)`), which keeps the names, the colors and the places. It is made for Bambu Studio, where the person matches each color to a filament (`docs/color-printing.md`). For a slicer that ignores 3MF colors, write each piece to its own STL (`project.export_stl("eyes.stl", on=eyes)`) and tell the person to load them together as one object so they stay lined up. Pieces cut this way have no clearance: they suit multi-color printing, not gluing.
- **Thin parts:** a wire or rim under about 1 mm is likely to break, and one under about 0.4 mm may not print. Thicken those in the print files and say so.
- **Standing up:** trim the bottom flat with a box, or `project.select_face_toward(model, "front")` then `project.lay_flat()` to turn that face down. Name the overhangs that need supports. Say that you have not sliced or printed it.
- **To show, not print:** `project.export_glb("figure.glb")` keeps colors and opacity.
- **Bed size:** read `describe()["models"][i]["size"]`.

```python
def cut_away(base, others):
    """Take the space of the others out of base; the others stay."""
    name, copies = base.name, []
    for other in others:
        copies += project.duplicate(other)
    result = project.boolean("difference", base=base, on=[base] + copies)
    project.rename(result, name)
    return result

whole = project.boolean("union", keep_originals=True, on=[body, eyes], name="one piece")
body = cut_away(body, [eyes])
```

## Rules

**Safety and files**
- Always write a new file (`result.meshmaster`, `result.stl`). Never overwrite the user's own file.
- Scripts run in a locked-down Python: no `import` (`math` is already there), no names or attributes starting with an underscore, no `open`/`exec`/`eval`/`getattr`, no classes. Files (`project.save`, `export_stl`, `export_3mf`, `export_glb`, `load_stl`, `add_photo`, `render`) only inside the folder the command was run from. A script that breaks these is refused whole, before anything runs, with the line. Do not try to get around it; do the job with the documented calls.
- A script is stopped after 60 seconds (30 in older versions; the person can change this in Preferences), even in the middle of a join, and then changes nothing. Joining dozens of overlapping models in one `boolean` can take minutes: join 5 to 10 at a time, in several scripts if needed, then join the results. Fewer `segments` on small round parts helps most. For lettering, let `add_text(..., on_face=face, operation="join")` do the join: joining separate lettering afterward with `boolean` takes several times as long.
- Opening a project never runs its stored scripts.
- The person's window may be running an older MeshMaster than this guide. If a call here does not exist there, say so and suggest a restart instead of working around it.

**Selecting and naming**
- Most calls act on the selection: `project.select([a, b])` then call, or pass `on=[a, b]`. Calls that make a model return it and select it, so `project.rotate(...)` or `project.move_to(...)` straight after `add_shape` acts on that new model. A Boolean replaces its inputs, so use the model it returns, not the old variables.
- A new model's name gets a number when taken, even by the inputs of the Boolean making it (`ring` becomes `ring 2`); use `project.rename(model, "ring")` afterward.
- Pick a face with `project.select_face_toward(model, "top")` (or "bottom", "front", "back", "left", "right", or an (x, y, z) direction); `project.describe()["faces"]` gives the selected faces' center, normal, area and size, to check which you picked.
- Edges: `project.select_all_edges(model)`, or `project.select_edges_of_face(model, "top", outer_only=True)` for the rim of a face (the outer top edge of a tube, leaving its bore), then `project.chamfer(1)` or `project.fillet(1)`.
- A loop of edges anywhere, such as the rim of a hole or the edge around its floor: `project.select_edge_loop(model, near=(x, y, z))` with a point on the loop (for a hole, its middle moved out by its radius). When you do not know where the loops are, `project.edge_loops(model)` lists each with its `center`, `diameter` and an `edge` number to give as `select_edge_loop(model, edge=...)`. Never work out edge numbers from the mesh.
- A round hole is a polygon (a cylinder with `segments=96` has 96 short sides), so a fillet on its rim can be no bigger than about half a side, and it may be refused at any size. A small chamfer on the same rim often works: offer that instead.

**Placing**
- Every length is in the project's unit (volume in unit³, so cm³ is mm³ / 1000). Angles are in degrees.
- A shape from `add_shape` stands along z, centered on x and y with its bottom on z=0. For a horizontal cylinder, `project.rotate("y", 90)` straight after.
- `project.move_to(x=, y=, z=)` puts the middle of the selection's bounding box there, not its bottom: to stand a 30 mm tall model on a surface at z=40, use z=55.
- Rotating about x by a positive angle tips the top toward -y; about y tips it toward +x; about z turns counterclockwise seen from above. It turns about the selection's middle unless you give `about=(x, y, z)`. A rotated model moves its bounding box: read `describe()` for where it ended up.
- `project.array_around(axis="z", count=8, about="origin")` makes `count - 1` new copies and keeps the original; without `about` it turns around the middle of the selection. `project.array(count=(3, 2, 1), gap=(5, 5, 0))` makes a grid.

**Shaping**
- Parts that will be joined into one piece must overlap, not just touch: let each run about 2 mm into the next (less on small parts), and do not leave their outer sides exactly in line. A chair whose seat only rested on its legs and rails was refused; with the seat 2 mm lower and 2 mm in from the sides, and the back 2 mm into the top rail, it joined. Plan this into the sizes from the start, and tell the person if it changes a size they gave.
- A Boolean can fail with "surfaces almost touch" when two surfaces are tangent or flush. Make a cutter overshoot (a hole cylinder taller than the part, a groove axis 0.2 mm off the face) rather than end exactly on a surface, and cut before joining the next part. A result takes the color of the piece kept, or the first model selected; `color_from=` chooses another.
- Curved and tapered parts (an arm, a sleeve, a horn): make a straight one, then `project.taper(0.6, on=arm)` and `project.bend(45, toward="right", on=arm)`. `project.taper(0.5, curve="bulge", on=body)` rounds the sides out (`"hollow"` and `"smooth"` too), and `hold="middle"` tapers both ends. `project.twist(90, on=post)` turns one end against the other. All work along a straight axis, by default the longest, so taper before bending. `part=(0.5, 1)` acts on only part of the length, so two bends make an S.
- `project.push_pull(project.face_selection[0], 2)` moves a selected flat face out 2 mm (negative pushes it in). Do this and fillets before bending: a bent side is many small faces.
- `project.reduce_polygons(on=model, keep=0.5, tolerance=0.1)` thins out a heavy mesh. Do it last: it drops the exact faces that fillets and push or pull need.
- `project.split` names its pieces `<name> low` and `<name> high` and replaces the original. `joints={"kind": "pegs", "count": 2}` chooses small pegs from the cut (about 1.6 mm across on a 10 mm part): give `"diameter"` and `"length"` for sturdy ones, and look at where they land, since a cut through the middle can cross holes. `{"kind": "dovetail", "count": 2}` makes a joint that slides together.

**Text**
- Engrave with `add_text(..., on_face=face, offset=-0.6, depth=0.6, operation="cut")` (letters sunk 0.6 mm, flush), after fillets and chamfers: the text is placed on the middle of the face's extent. With `facing=` and `position=` instead, `position` is the middle across and up, but the back of the letters in the direction they stand out.
- Curved text follows the surface it sits on: its width is an arc, so check it. Text of width `w` on radius `r` spans `w / r` radians; keep it under about 2 radians (115°) or letters wrap out of sight.

**Other**
- A line such as `bad X server connection` from the renderer is expected with no display; the picture is still written.
- A call that cannot be done raises `ValueError` in plain words and changes nothing. A failed `--run` saves nothing.

## When the request cannot be met as written

Some requests contradict themselves (a 6 mm groove in front of cups that leave only 4 mm; a rounded 3 mm groove in a 3 mm plate). Do not quietly bend them: build the closest sensible version, say plainly which parts of the request could not be met and what you changed, and ask before treating it as done. Say honestly when a part will not fit what the user said (a half still 120 mm long does not fit a 70 mm bed) and suggest what would.

## When the kernel refuses

A fillet that is too big, a push through the whole model, a Boolean the kernel cannot do: read the reason, then try up to 3 *different* ways (a smaller value, another order of steps, a different method). Not the same call again. When the reason states a limit ("largest possible setback here: 1"), use a value a little under it as one of the tries. If none works, stop with the project as it was before the failed step, and report what was asked, what you tried, and each reason you were given. Suggest a changed request that might work ("a 0.5 mm fillet instead of 1 mm") for the user to approve. Report any difference from the request even on success ("used 0.5 mm because 1 mm was refused"). When the value that worked is far from what was asked (5 mm asked, 0.9 mm possible), save it under a name that says so (`plate_fillet_0.9.stl`, not `plate.stl`) and ask before treating it as done.

## Examples

A block with a hole (`examples/scripts/box_with_hole.py`):

```python
project.set_unit("millimeter")
box = project.add_shape("box", size=(40, 20, 20))
hole = project.add_shape("cylinder", diameter=8, height=30)
project.move_to(x=0, y=0, z=10)      # through the middle, poking out of both faces
project.select([box, hole])
part = project.boolean("difference")   # gives back the result; the two inputs are replaced by it
```

Text sunk into the top face (pick the face first):

```python
project.select_face_toward(part, "top")      # the largest face pointing up
project.add_text("No. 7", size=5, depth=1, on_face=project.face_selection[0], offset=-1, operation="cut")
```

Rounding all 12 edges of a box (the reason comes back in the error if the radius is too big):

```python
part = project.add_shape("box", size=(20, 20, 6))
project.select_all_edges(part)
project.fillet(0.9)
```

See also `examples/scripts/pegged_split.py` and `examples/scripts/spiral_stair.py`. Curved text raised on the -y side of a tube whose outer radius is 25 (use the real radius). Join it to the tube in the same step, and sink the letters' backs 0.3 mm (`offset=-0.3`): flush on a faceted wall can leave an open seam.

```python
project.select_face_toward(ring, "front")
project.add_text("WELCOME", size=5, depth=1.5, radius=25, curve="outward",
                 on_face=project.face_selection[0], offset=-0.3, operation="join")
```

In the window, picking a face on a round wall fills in its radius.
