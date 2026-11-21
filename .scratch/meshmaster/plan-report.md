# MeshMaster plan report

Status at version 0.2.2. This compares the specification (`spec.md`) with what is built,
lists the open tickets, and names the decisions still to make.

## What is built

| Area | Stories in spec.md | State |
|------|--------------------|-------|
| Projects, save and open, versions and notes | 1-9 | Built. Undo and redo work while a project is open and are cleared on close. |
| Units | 10-14 | Built (centimeter, millimeter, inch; per-model conversion; project unit change rescales). |
| STL load and export | 15-24 | Built. Export selection, export each separately, binary or text STL, project unit. |
| Transforms | 25-32 | Built: view snapping, trackball move, rotate and scale, typed values, all undoable. |
| Shapes | 33-36 | Built: box, sphere, cylinder, cone, pyramid (three and four sides). |
| Measurements | 37-38 | Built: distance between two faces or planes. Cleared on close. |
| Planes | 39-42 | Built: axis planes, translate and rotate, parallel to a face, saved in the project. |
| Split and mirror | 43-46 | Built. Split replaces the model with its halves. |
| Booleans | 47-52 | Built: union, intersection, difference; inputs replaced by default, "keep originals" option. |
| Arrays | 53-56 | Built: linear and around an axis; copies are separate models; gap of 0 makes them touch. |
| Hide and show | 57-59 | Built. Hidden state is saved. |
| Printability checks | 60-63 | Partly built. Watertight check and polygon counts (per model and total) exist. A touch or overlap check (story 61) was not found. |
| Scripts | 64-69 | Built and documented: a Python script per project, saved in the project, export and import, one undo step per run, the full call set (see `docs/scripts.md`). |
| About box | 70 | Built. |
| Platforms and window | 71-72 | Native PySide6 window. Tested on Linux; the user checks on Windows. |
| Selection | 73-81 | Built: list with selection, click, Ctrl-click, Ctrl-A, Ctrl-I, greyed operations, auto-select of new models and array copies. |

## Where the built app differs from spec.md

spec.md was written before building started, so some items are out of date:

- **Lay flat** is built (`lay_flat`, Tools and Edit menus). spec.md lists lay-flat orientation as out of scope.
- **Decimation** is out of scope in spec.md, but ticket 45 (reduce polygons) is now written as a planned change.
- **Scripting help** went beyond spec.md: a Scripting guide in the Help menu, a help tree of calls, objects and data
  members, and the `on` rule for what a call acts on.
- **Undo history** is not kept across sessions, as spec.md says.

spec.md has now been updated to match these (see its "Built beyond the original spec" section).

## Open tickets

Done or resolved (not listed): 01-25, 27-30, 32, 44. See the ticket files for detail.

| Ticket | Title | State |
|--------|-------|-------|
| 26 | Performance with large models | Waiting for the boolean timing on victus. |
| 31 | Scripts: save, run, document | Phase 1 built. Waiting for a check on victus. Phase 2 open. |
| 33 | Union depends on order | Documented, not fixed. Not planned now. |
| 34 | Documentation | Needs triage. Part of it is now done (README, scripting guide, scripts reference). |
| 35 | Non-affine transforms | Needs triage. |
| 36 | Slow startup | Deferred. |
| 37 | Push and pull on round surfaces | Needs triage. Deferred. |
| 38 | AI can drive MeshMaster | Needs triage. Not to start yet. |
| 39 | Text, raised and embedded | Needs triage. Not to start yet. |
| 40 | Script API returns, queries, names | Done (with ticket 44, version 0.2.1). |
| 41 | Command-line scripts | Needs triage. |
| 42 | Array into a new group | Done (version 0.2.2). |
| 43 | Script buttons | Needs triage ("once scripts get good"). |
| 45 | Reduce polygons | Done (version 0.2.2): Reduce tool after Array, percentage or total count, optional distance limit, change info, preview. Unlike ticket 26's lower-detail display, it changes the model. |
| 46 | Reduce in a background thread | Possible future task. Not scheduled. |

## Decisions still open

- Whether the touch or overlap check (story 61) is built, and in what form.
- Whether decimation (ticket 45) joins the next version or waits.
- Whether undo and redo belong under Project and files in the scripting reference (assumed; not confirmed).
- Ticket 31 phase 2 and ticket 26 depend on results from the Windows laptop.

## Suggested order

1. Update spec.md to match what is built (the differences above).
2. (Done) Ticket 42, array into a group.
3. Tutorials for basic geometry, more involved operations, and scripting.
4. Ticket 41 (command-line scripts), then 43 (script buttons in Preferences), then 39 (text).
5. Ticket 45 (reduce polygons), after a decision on whether it is in the next version.
