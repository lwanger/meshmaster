# MeshMaster specification

Status: ready-for-agent
Category: enhancement
Source: issues/01-define-meshmaster-requirements-and-stack.md, CONTEXT.md, docs/adr/0001 to 0003

## Problem Statement

I have an STL mesh that I want to use as the main part of a printable model. I need to clip off part of it, scale it, and add a base, and I want to do that in one application I control, rather than in several tools or by hand. Existing tools either don't do the whole job or don't let me script it.

## Solution

MeshMaster is a desktop application for editing STL meshes in a **Project**. A project holds one or more **Models**, **Planes**, notes, and an integer **Version**. Models are transformed, combined, split, mirrored, arrayed, and exported from a 3D view. Every operation can also be done from a **Script** stored in the project, and the results are the same whichever way it is done.

## User Stories

### Projects and versions

1. As a maker, I want to create a new project, so that I can start a design from scratch.
2. As a maker, I want to save a project to a file, so that I can come back to it later.
3. As a maker, I want to reopen a saved project, so that I can continue where I left off.
4. As a maker, I want each save to increase the project's version number by one, so that I can see its history.
5. As a maker, I want to add a note when I save, so that I can remember what changed in that version.
6. As a maker, I want to see the project's notes and version number, so that I know which version I'm working on.
7. As a maker, I want the project file to contain the models, planes, notes, and version, so that nothing is lost when I save.
8. As a maker, I want undo and redo to work while a project is open, so that I can back out of mistakes during a session.
9. As a maker, I want undo history to be cleared when I close a project, so that the project file stays small.

### Units

10. As a maker, I want to choose a project unit of centimeter, millimeter, or inch, so that all my models use the same unit.
11. As a maker, I want each model loaded into the project to be converted to the project's unit, so that its size is consistent with the rest.
12. As a maker, I want to tell the app what unit an STL was in when I load it, so that the conversion is correct.
13. As a maker, I want to change a model's unit conversion after loading, so that I can fix a wrong unit without reloading the file.
14. As a maker, I want to change the project's unit later, so that every model is rescaled and the project stays consistent.

### Loading and exporting STL

15. As a maker, I want to load an STL file into the current project, so that I can work on it.
16. As a maker, I want to load an STL file as a new project, so that I can start separately.
17. As a maker, I want to see every model in the project in a list, with the selected ones marked, so that I can see what an operation will act on.
18. As a maker, I want to select several models at once, so that one operation can act on all of them.
19. As a maker, I want to export selected models to STL, so that I can take them to my slicer.
20. As a maker, I want exports to be in the project's unit, so that the print is the right size.
21. As a maker, I want to export each selected model to its own file, so that I can print them separately.
22. As a maker, I want to export the selected models as one combined file, so that I can print them together.
23. As a maker, I want to choose binary or text STL on export, with binary as the default, so that the file works in my slicer.
24. As a maker, I want exports to include only the models I selected, so that work-in-progress models don't end up in the print.

### Transforming models

25. As a maker, I want to rotate the view by dragging, so that I can see the model from any side.
26. As a maker, I want to snap the view to top, bottom, front, back, left, or right, so that I can check alignment quickly.
27. As a maker, I want to move the selected models with an on-screen trackball, so that I can place them visually.
28. As a maker, I want to rotate the selected models with an on-screen trackball, so that I can orient them visually.
29. As a maker, I want to scale the selected models uniformly with an on-screen control, so that I can resize them visually.
30. As a maker, I want to scale the selected models non-uniformly with an on-screen control, so that I can stretch them along one axis.
31. As a maker, I want to type exact numbers for translation, rotation, and scale, so that I can make precise changes (e.g. translate 1 cm in X, or scale by 125%).
32. As a maker, I want transforms to be undoable, so that I can correct a change.

### Shapes

33. As a maker, I want to add a box, sphere, three-sided pyramid, four-sided pyramid, cone, or cylinder to the project, so that I can build parts without a separate file.
34. As a maker, I want to set each shape's size by typing numbers in the project's units, so that its dimensions are exact.
35. As a maker, I want a new box to default to 1 by 1 by 1 in the project's unit, so that there's a sensible starting size.
36. As a maker, I want a shape I add to behave like any other model, so that I can transform, combine, and export it the same way.

### Measurements

37. As a maker, I want to select two faces and see the distance between them, so that I can check dimensions.
38. As a maker, I want measurements to disappear when I close the project, so that they don't clutter the saved file.

### Planes

39. As a maker, I want to define a plane that starts axis-aligned, so that I have a reference surface to start from.
40. As a maker, I want to translate and rotate a plane, so that I can position it where I need.
41. As a maker, I want to create a plane parallel to a selected face, so that I can cut or mirror along that face.
42. As a maker, I want planes to be saved in the project, so that I can reuse them.

### Splitting and mirroring

43. As a maker, I want to split the selected models with a plane, so that I can cut off part of them.
44. As a maker, I want a split to replace the original model with the two halves, so that the project doesn't end up with duplicates.
45. As a maker, I want to mirror selected models across one of the X, Y, or Z axes through the model's center, so that I can make symmetric halves.
46. As a maker, I want to mirror selected models across a plane in the project, so that I can reflect parts to a chosen position.

### Booleans

47. As a maker, I want to union selected models, so that I can join parts.
48. As a maker, I want to intersect selected models, so that I can keep only the overlapping volume.
49. As a maker, I want to subtract one model from another, so that I can cut holes or remove material.
50. As a maker, I want the result of a boolean to replace its inputs by default, so that the project stays tidy.
51. As a maker, I want a "keep originals" checkbox on booleans, so that I can keep the inputs when I want them.
52. As a maker, I want to add a base by combining a shape with a model using a boolean union, so that a base is an ordinary model operation.

### Arrays

53. As a maker, I want to make an array of selected models, set by a count along X, Y, and Z, so that I can lay out many copies.
54. As a maker, I want to set the gap between copies along X, Y, and Z, so that I can pack parts closely or leave space between them.
55. As a maker, I want each copy in an array to be a separate model, so that I can edit each one.
56. As a maker, I want a gap of zero to make copies touch, so that I can tell at a glance when they're packed.

### Hiding models

57. As a maker, I want to hide and show each model, so that I can work on one part at a time.
58. As a maker, I want hidden state to be saved in the project, so that the view I left is the view I get back.
59. As a maker, I want hiding a model not to change its geometry, so that hiding is only a view setting.

### Printability checks

60. As a maker, I want to check whether a model is watertight, so that I know it will print.
61. As a maker, I want to check whether two models touch or overlap, so that I know whether they'll print as one piece.
62. As a maker, I want to see each model's polygon count, so that I know how heavy it is.
63. As a maker, I want to see the total polygon count for the project, so that I know how heavy it is overall.

### Scripts

64. As a maker, I want to write Python scripts that manipulate the models in a project, so that I can automate repeated work.
65. As a maker, I want scripts to be stored in the project, so that they travel with it.
66. As a maker, I want to save a script as a standalone file, so that I can reuse it in another project.
67. As a maker, I want running the same script on the same project to produce the same result, so that I can trust its output.
68. As a maker, I want a script to be able to do anything an on-screen operation can do, so that I'm never limited to the GUI.
69. As a maker, I want scripts not to rebuild the project when it's opened, so that loading is reliable even if a script changes.

### Help and information

70. As a maker, I want an about box with the app's name, version, and license, so that I can see what I'm running.

### Application and window

71. As a maker, I want MeshMaster to run on Windows, macOS, and Linux, so that I can use it on any of my machines.
72. As a maker, I want the app to be a native desktop window, so that it runs without a browser or server.

### Selection

73. As a maker, I want the selected models to be the target of every operation, whether that's one model, a subset, or all of them, so that I control exactly what changes.
74. As a maker, I want a list of all models in the project, with the selected ones highlighted, so that I can see my selection at a glance.
75. As a maker, I want to click a model in the list to select only that model, so that I can work on it alone.
76. As a maker, I want to add or remove models from the selection with the keyboard or mouse, so that I can build up a subset.
77. As a maker, I want Ctrl-A to select all models, so that I can act on the whole project quickly.
78. As a maker, I want Ctrl-I to invert the selection, so that I can switch to the other models quickly.
79. As a maker, I want operations to be greyed out when nothing is selected, so that I can't act on the wrong models by accident.
80. As a maker, I want a model I've just created to be selected automatically, so that I can act on it straight away.
81. As a maker, I want a new array's copies to be selected automatically, so that I can act on the whole array.

## Implementation Decisions

### Modules

- **Project** (the deep module, and the single seam): holds models, planes, notes, version, unit, and hidden state. Exposes every user operation: load and export, unit change and conversion, transform, shape creation, boolean, array, split, mirror, plane operations, measurements, hide and show, printability checks, script running, and save and reopen. It is the only interface the GUI and scripts use.
- **Mesh engine adapter**: the thin layer over SMLibPy. It converts between the engine's mesh representation and the project's model representation, and implements booleans, repair, decimation, and STL input and output. It is the only place that imports the engine.
- **Project file store**: reads and writes the saved project file. It writes geometry and transforms, not operation history (ADR 0001).
- **Undo manager**: holds in-session history of Project operations. It is not persisted.
- **Script runner**: runs a script against a Project through the Project interface, and gives every run a fresh, identical starting state.
- **GUI shell** (PySide6): the 3D view, trackball, model list, and dialogs. It holds no geometry logic of its own; it calls the Project interface.

### Interfaces

- Operations on the Project interface return the resulting models or errors. They don't depend on the GUI.
- Units: the project's unit is set in one place. Each model records the unit it was loaded in, and conversion factors are applied through the Project interface.
- Versions: each save increments an integer version and may attach a note. Versions are not restored by undo.
- Hidden state, planes, selection, notes, version, and unit are project properties. Measurements and undo history are not.

### Schema

- The project file stores: version, notes, unit, models (geometry, per-model transforms, per-model load unit, hidden flag), planes, and the current selection.
- The project file does not store operations, undo history, or measurements.
- Scripts are stored inside the project file. A script can be exported as a standalone file.

### Behavioural decisions

- Booleans replace inputs unless "keep originals" is set.
- Splits replace the original with two halves.
- Arrays create separate models; spacing is the gap between copies' edges.
- Export is by selection, in the project's unit, binary by default.
- Every operation acts on the current selection: one model, a subset, or all models.
- Operations are disabled when the selection is empty.
- New shapes and arrays become the selection.
- Splits cut every selected model with the same plane, and each selected model is replaced by its two halves.
- Changing the project's unit rescales every model.
- Scripts produce the same result from the same project state.

## Testing Decisions

- Good tests check the external behaviour of the Project interface, not how it's built. A test should load STL fixtures, perform an operation, and check the resulting models: bounding boxes, volumes, counts, units, transforms, and saved file contents.
- The seam is the Project interface. Tests call it directly, headless, with no GUI.
- Modules tested through the seam: Project, Mesh engine adapter (via the Project), Project file store (round-trip save and reopen), Undo manager (undo and redo while open, and cleared on close), Script runner (same script on same state gives same output).
- The GUI gets a small smoke-test layer: open a project, select models, run an export, and check the file. Interaction feel (dragging and trackball) is tested by hand.
- Prior art: none. The repository has no code yet, so the first tests set the pattern.
- Fixtures: small STL files with known geometry, such as a unit cube, a sphere, and a pair of overlapping boxes, plus one STL in inches and one in centimeters to test conversion.

## Out of Scope

- Wall-thickness check (a later addition, to be specified separately).
- Importing formats besides STL, and exporting any besides STL, 3MF and GLB. (3MF and GLB exports were added with ticket 66 on 2026-12-24; OBJ and STEP were considered there and left out.)
- Support generation (done in the slicer). Lay-flat orientation is in scope and built (Lay flat, Edit menu).
- A browser-based or hosted version.
- Persisting undo history across sessions.
- Persisting measurements.

## Built beyond the original spec

- Reduce polygons (ticket 45): the Reduce tool keeps a percentage or a number of triangles, with a preview.
- Repair: merges overlapping parts of a model into one solid (repair.py).
- Lay flat: turns a model so a chosen face lies flat.
- Scripting: a Python script per project, a run is one undo step, a help tree of calls and data, a filter over the help text, and a scripting guide and tutorials under Help. See docs/scripting.md, docs/scripts.md and docs/tutorials.
- Groups: an array can put its originals and copies into one new group (ticket 42).
- Rebuilding a project by replaying its operations.
- Commercial distribution.

## Further Notes

- The seam is the Project interface, which is consistent with the ADRs: geometry is stored rather than replayed (0001), the GUI is a native PySide6 window (0002), and SMLibPy is the engine (0003).
- Engine maintenance: SMLibPy has a single maintainer account on PyPI. Check its activity before committing; the adapter layer keeps a swap to MeshLib or trueform possible, at the cost of licensing limits (MeshLib and trueform are non-commercial).
- Story 63 (total polygon count) and 62 (per-model count) are informational only.
