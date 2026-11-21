# 45 Reduce the number of polygons (decimate)

Status: done for the first version (2026-11-20). Decided: a tool on the rail after Array, with a right panel like Array's and a wireframe preview; percentage or triangle count. Not built: a distance tolerance (percentage and count only), and the exact-solid warning (the app has no exact-solid record yet, so nothing needs the warning). Not the same as ticket 26's lower-detail display while moving (on hold): this changes the model.

## What
A tool and a script call that make a model with fewer triangles while keeping its shape: for dense scans and
over-tessellated imports that are slow to move, boolean or export.

## Behavior
- Choose a target: a percent to keep (50%), or a triangle count; show the current and resulting count before applying.
- Works on the selected models (several at once), one undo step.
- Keeps the model closed (watertight); refuses, with a reason, when the reduction would open it or flip it inside out.
- Keeps sharp edges and flat faces as well as it can (quadric error decimation, for example the pyvista/VTK or
  fast-simplification routine) and does not move the outline more than a stated tolerance, if one is given.
- The result is a plain mesh: the exact-solid record of a model (used by chamfer, fillet, push/pull) is dropped, and the
  page says so. A model already built from exact faces warns before it is reduced.
- Script call: `project.reduce_polygons(on=None, keep=0.5, count=None)`, returns the models; `polygon_count` already
  reads the result. (Uses `on=`, as every call that acts on models does since ticket 44.)

## Open questions
- Is it a tool on the tool rail, or a command only (Edit or Tools menu, and a script call)? Repair is a command
  run on the selection, not a tool with its own panel today; decimation needs a target, so it probably needs a panel
  like the Array page. Leaning: a tool on the rail, next to Repair's place in the menus, with a key chosen later.
- Where in the tool rail (with Repair?) and its key.
- Whether to offer a preview in the viewport (wireframe of the reduced model) like the array preview.
- Tolerance as a distance in the project unit, or only a percentage at first.

## Tests (first)
Fewer triangles by about the asked ratio; volume within a few percent; still closed; undo restores the same mesh; a
sphere keeps its roundness; a box with 10 000 triangles on flat faces drops to 12 without changing shape.
