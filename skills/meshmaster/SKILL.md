---
name: meshmaster
description: Make or change 3D models (STL meshes, .meshmaster projects) with MeshMaster from a shell. Use when asked to build, modify, check, repair or render a 3D-printable model, such as a box with a hole, a split with pegs, text on a part, or a spiral stair.
---

# Working with MeshMaster

MeshMaster is driven by a Python script that is given a variable called `project`. You write the script, run it from the command line, look at the picture it renders, and save.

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

## Rules

- Calls that make a model also select it, so `project.rotate(...)` or `project.move_to(...)` straight after `add_shape` acts on that new model. Rotating takes `about=(x, y, z)`.
- A line such as `bad X server connection` from the renderer is expected with no display; the picture is still written.
- If the request is ambiguous (where a step starts, what a pitch measures), pick the plainest reading and say which you took.
- A shape from `add_shape` is centered on x and y with its bottom on z=0. `project.split` names its pieces `<name> low` and `<name> high` and replaces the original.
- `project.move_to(x=, y=, z=)` puts the middle of the selection's bounding box there, not its bottom: to stand a 30 mm tall model on a surface at z=40, use z=55.
- Pick a face with `project.select_face_toward(model, "top")` (or "bottom", "front", "back", "left", "right", or an (x, y, z) direction); all edges with `project.select_all_edges(model)`.
- Always write a new file (`result.meshmaster`, `result.stl`). Never overwrite the user's own file.
- Every length is in the project's unit. Angles are in degrees.
- Most calls act on the selection: `project.select([a, b])` then call. Calls that make something return it; keep it in a variable. A Boolean replaces its inputs, so use the model it returns, not the old variables.
- A call that cannot be done raises `ValueError` in plain words and changes nothing. A failed `--run` saves nothing.
- Opening a project never runs its stored scripts.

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

See also `examples/scripts/pegged_split.py` and `examples/scripts/spiral_stair.py`. For curved text on a round wall, the radius is taken from the wall when the face is picked in the window; in a script pass `radius=` and `curve="outward"`.
