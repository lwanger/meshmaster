---
name: meshmaster
description: Make or change 3D models (STL meshes, .meshmaster projects) with MeshMaster from a shell. Use when asked to build, modify, check, repair or render a 3D-printable model, such as a box with a hole, a split with pegs, text on a part, or a spiral stair.
---

# Working with MeshMaster

MeshMaster is driven by a Python script that is given a variable called `project`. You write the script, run it from the command line, look at the picture it renders, and save.

## Before you build: ask about what is vague

Before writing any script, read the request for anything a maker would need that it leaves open, and ask the person about it first. Ask all your questions in one message, numbered, so they can answer in one reply. For each question, offer two or three concrete answers they could pick, with your recommendation first and why, so they see what a useful answer looks like. They can also answer in their own words or say "use your suggestions".

Things that are often left open, with the kinds of answers to offer:

- **A hole:** how big ("8 mm across, for an M8 bolt; or 22 mm, to hold a 608 bearing"), where ("in the middle of the top face; or 10 mm in from the left edge"), which face it goes into ("down from the top; or in from the front"), and whether it goes all the way through ("all the way through; or 15 mm deep, leaving a 5 mm floor").
- **A box or plate:** the overall size and the unit ("40 x 20 x 10 mm"), and whether edges are rounded ("1 mm fillet on every edge; or sharp").
- **Text:** the words, which face, how tall the letters are ("8 mm tall, about half the face"), raised or sunk ("sunk 0.6 mm, so it prints cleanly; or raised 1 mm"), and the font.
- **A split or joint:** where it divides the part, what kind of joint ("pegs; or a dovetail that slides together"), which way the pieces go together, and the clearance ("0.2 mm for a snug fit on most printers").
- **Anything that crosses another feature:** say what will happen ("the hole would cut into the dovetail") and ask which should move.
- **The printer:** the bed size, if the part might not fit, and whether parts print in separate colors.

Skip the questions when the request already says everything needed, or the person asks you not to ask. Then pick the plainest reading and say which you took. A vague value that is easy to change afterward, such as a fillet radius, can be picked and reported instead of asked. Never ask about something the request already answers. When you are working in the person's open window, ask in the conversation before changing anything. Once they answer, repeat back in one line what you will build, then build it.

## Before you build: find out where the person will see it

The person can only watch the work in their own MeshMaster window, and only when it is open with Tools > Let an assistant connect turned on. Before building, call the `session_info` tool if you have the MeshMaster tools (see "Use the MeshMaster tools when you have them" below), else run `meshmaster session list`:

- **A window is listed:** work in it with the `run_script` tool, or `meshmaster session run` without the tools, so the person sees each change as it happens (see "A session that stays open" below).
- **No window is listed, and you are on the person's own computer:** say so, and ask whether they want to open MeshMaster and turn on Tools > Let an assistant connect so they can watch, or have you build it separately and hand them the file.
- **You are not on the person's computer** (a cloud machine, a container, or a remote server; `session list` there never shows their window): say up front that you will build in a separate copy they will not see live, and hand over the `.meshmaster` file at the end. If your tools can run work on their computer instead, such as a Remote Control session, offer that as the way to watch it live.

Don't start a headless session or a `--run` command in place of their window without saying so. Skip this check inside the in-app Assistant panel: it already works in the window the person is looking at. Tell the person which way you chose in the same message as your questions about the request.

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
   project.render("look.png", view="iso")   # then look at the picture: also "front", "top", "right"
   ```
   Check the sizes against the request, and that every model you mean to print is `closed`.
4. Report: what was made, its size, the file written, anything that differs from the request.

Start the loop only after the questions above are answered, or there were none to ask.

## Use the MeshMaster tools when you have them

If your tools include MeshMaster's own (`run_script`, `describe_project`, `render_view`, `session_info` and the rest, from the `meshmaster` MCP server; some clients list them as `mcp__meshmaster__run_script` and load them on request), use them for all work in a session or in the person's window, and do not run `meshmaster session` commands. A tool call is answered in a fraction of a second. Each `meshmaster session` command starts the whole program again first, which takes several seconds every time.

| Instead of | Call |
| --- | --- |
| `meshmaster session list` | `session_info` (says whether it is the person's window, and the models in it) |
| `meshmaster session run work.py` | `run_script` with the code |
| `meshmaster session eval` | `evaluate` |
| `meshmaster session describe` | `describe_project` |
| `meshmaster session render` | `render_view` (the picture comes back to you) |
| `meshmaster session help fillet` | `script_reference` with the search |
| `meshmaster session undo`, `redo`, `save` | `undo`, `redo`, `save_project` |

With either, keep the number of round trips small:

- Put the whole step in one script: select, change, then `print(project.describe()["models"])`. One `run_script` then does the work and reports it. Look at a picture once, at the end.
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

## Rules

- Calls that make a model also select it, so `project.rotate(...)` or `project.move_to(...)` straight after `add_shape` acts on that new model. Rotating takes `about=(x, y, z)`.
- A line such as `bad X server connection` from the renderer is expected with no display; the picture is still written.
- If a detail is still ambiguous after asking (where a step starts, what a pitch measures), or the person said not to ask, pick the plainest reading and say which you took.
- A shape from `add_shape` is centered on x and y with its bottom on z=0. `project.split` names its pieces `<name> low` and `<name> high` and replaces the original.
- `project.move_to(x=, y=, z=)` puts the middle of the selection's bounding box there, not its bottom: to stand a 30 mm tall model on a surface at z=40, use z=55.
- Pick a face with `project.select_face_toward(model, "top")` (or "bottom", "front", "back", "left", "right", or an (x, y, z) direction); all edges with `project.select_all_edges(model)`.
- All sizes in `describe()` are in the project's unit (volume in unit³: mm³ for millimeter, so cm³ is mm³ / 1000). Read `describe()["models"][i]["size"]` to check a part against a print bed.
- Edges: `project.select_edges_of_face(model, "top", outer_only=True)` takes the rim of a face (the outer top edge of a tube, leaving its bore), then `project.chamfer(1)` or `project.fillet(1)`.
- A loop of edges anywhere, such as the rim of a hole or the edge around its floor: `project.select_edge_loop(model, near=(x, y, z))` with a point on the loop (for a hole, its middle moved out by its radius), then `project.chamfer(0.5)`. When you do not know where the loops are, `project.edge_loops(model)` lists each with its `center`, `diameter` and an `edge` number to give as `select_edge_loop(model, edge=...)`. Never work out edge numbers from the mesh. A round hole is a polygon (a cylinder with `segments=96` has 96 short sides), so a fillet on its rim can be no bigger than about half a side, and it may be refused at any size (ticket 55). A small chamfer on the same rim often works: offer that instead.
- A new model's name gets a number when taken, even by the inputs of the Boolean making it (`ring` becomes `ring 2`); use `project.rename(model, "ring")` afterward.
- Shapes stand along z. For a horizontal cylinder, `project.rotate("y", 90)` straight after `add_shape`.
- `project.array_around(axis="z", count=8, about="origin")` makes `count - 1` new copies and keeps the original; without `about` it turns around the middle of the selection.
- A Boolean can fail with "surfaces almost touch" when two surfaces are tangent or flush. Make a cutter overshoot (a hole cylinder taller than the part, a groove axis 0.2 mm off the face) rather than end exactly on a surface, and cut before joining the next part.
- `project.split(..., joints={"kind": "pegs", "count": 2})` chooses small pegs from the cut (about 1.6 mm across on a 10 mm part). Give `"diameter"` and `"length"` for sturdy ones, and look at where they land: a cut through the middle can cross holes.
- Curved text follows the surface it sits on: its width is an arc, so check it. Text of width `w` on radius `r` spans `w / r` radians; keep it under about 2 radians (115°) or letters wrap out of sight. Make `describe()` or the render confirm it.
- Engrave text with `add_text(..., on_face=face, offset=-0.6, depth=0.6, operation="cut")` (letters sunk 0.6 mm, flush) and do it after fillets and chamfers: the text is placed on the middle of the face's extent. `project.describe()["faces"]` gives the selected faces' center, normal, area and size, to check which face you picked. With `facing=` and `position=` instead, `position` is the middle across and up, but the back of the letters in the direction they stand out.
- Rotating about x by a positive angle tips the top toward -y (a negative one toward +y); about y tips it toward +x; about z turns counterclockwise seen from above. A rotated model moves its bounding box: read `describe()` for where it ended up.
- Renders are in perspective, so parallel edges look converging in top and front views; trust `describe()` for dimensions, or draw without it: `project.render("look.png", view="front", perspective=False)` (the `render_view` tool takes `perspective` too).
- Curved and tapered parts (an arm, a sleeve, a horn): make a straight one, then `project.taper(0.6, on=arm)` and `project.bend(45, toward="right", on=arm)`. `project.taper(0.5, curve="bulge", on=body)` rounds the sides out (`"hollow"` and `"smooth"` too), and `hold="middle"` tapers both ends. Taper before bending: both work along a straight axis, by default the longest. `part=(0.5, 1)` acts on only part of the length, so two bends make an S. Do push or pull and fillets first when you can: a bent side is many small faces.
- Working from a photo: `project.add_photo("front.jpg", view="front", height=120)` puts it on a plane behind the model. Then render from that view with `perspective=False` and compare. When the real distance between two things in it is known, `project.resize_photo(plane, a, b, distance)` sizes it. Photos are stored in the project file, so tell the person that sharing the project shares the photo; `project.remove_photo(plane)` takes it out.
- A script is stopped after 30 seconds (the person can change this in Preferences) and then changes nothing. Joining dozens of overlapping models in one `boolean` can take minutes: join 5 to 10 at a time, in several scripts if needed, then join the results. Fewer `segments` on small round parts helps most.
- Scripts run in a locked-down Python: no `import` (`math` is already there), no names or attributes starting with an underscore, no `open`/`exec`/`eval`/`getattr`, no classes. Files (`project.save`, `export_stl`, `load_stl`, `render`) only inside the folder the command was run from. A script that breaks these is refused whole, before anything runs, with the line. Do not try to get around it; do the job with the documented calls.
- Always write a new file (`result.meshmaster`, `result.stl`). Never overwrite the user's own file.
- Every length is in the project's unit. Angles are in degrees.
- Most calls act on the selection: `project.select([a, b])` then call. Calls that make something return it; keep it in a variable. A Boolean replaces its inputs, so use the model it returns, not the old variables.
- A call that cannot be done raises `ValueError` in plain words and changes nothing. A failed `--run` saves nothing.
- Opening a project never runs its stored scripts.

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
