# MeshMaster

A general tool for viewing and editing STL meshes: placing, combining, cutting and measuring them.

## Language

**Project**:
A saved, reloadable workspace that holds every **Model**, **Group** and **Plane** in it, its **Units** and its **Scripts**. A new project is what the brief calls a "new environment." Undo history is not saved with it.
_Avoid_: Environment, scene, workspace

**Model**:
A single mesh in a **Project**, loaded from STL or made as a **Shape**. Its geometry is in the **Project's** **Units**. It can be transformed and exported on its own, shown as a wireframe, or hidden without being removed.
_Avoid_: Mesh, object, part

**Group**:
**Models** kept together under one name: selecting the group selects them all, and a transform moves them as one. A model is in at most one group. A group left with no models goes away.
_Avoid_: Assembly, folder, layer

**Plane**:
A flat reference surface stored in a **Project**, used to split and mirror **Models** and to measure against. It can be across X, Y or Z at an offset, moved, turned, or placed parallel to a **Face** or another plane.
_Avoid_: Cut plane, split plane

**Face**:
A flat face of a **Model**: the connected triangles that lie in one plane, picked as one. Picked to measure, or to place a **Plane** parallel to it.
_Avoid_: Polygon, facet

**Vertex**:
A corner of a **Model's** mesh, picked on its own. Shown to people as a "corner."
_Avoid_: Point, node

**Selection**:
What the next operation acts on: **Models**, **Planes**, **Faces** and **Vertices**, in any mix. Models and planes keep the order of the **Project**; faces and vertices keep the order they were picked. Operations that cannot act on the selection are disabled. New shapes and arrays become the selection.
_Avoid_: Active, current, focus

**Pick filter**:
What a click in the 3D view picks: any (whatever is in front), only models, only faces, only vertices, or only planes.
_Avoid_: Selection mode, snap

**Tool**:
One way of working, of which exactly one is active: Select, Move, Rotate, Scale, Add shape, Add plane, Boolean, Split, Mirror, Array or Measure. The active tool decides what the right panel shows and whether **Handles** are drawn.
_Avoid_: Mode, command

**Handle**:
An on-screen control drawn on the **Selection** by the Move, Rotate and Scale **Tools**: an arrow, ring, arm or square to drag, or the center.
_Avoid_: Gizmo, widget, manipulator

**Lock**:
The axis, or the plane across an axis, that a drag of a **Handle** is kept to. Set by tapping X, Y or Z; released by tapping again or by changing **Tool**.
_Avoid_: Constraint, snap

**Shape**:
A built-in model the app can make, sized by typed numbers. Shapes are ordinary **Models** once added. The set is box, sphere, cylinder, cone, and three- and four-sided pyramids.
_Avoid_: Primitive, preset

**Array**:
Copies of the selected **Models** laid out in a grid, set by a count and a gap along X, Y and Z. Each copy is a separate **Model**.
_Avoid_: Pattern, repeat

**Boolean**:
Combining two or more **Models** by union, intersection or difference (subtract). In a difference one model or **Group** is the base, which is kept with the others cut away from it; unless chosen, it is the first selected in **Project** order. The inputs are replaced by the result unless "keep originals" is checked.
_Avoid_: Merge, combine

**Units**:
The length unit a **Project** works in: millimeter, centimeter or inch. Every **Model** in a **Project** shares it. Changing a project's units keeps every model's real size, so the numbers change.
_Avoid_: Scale, dimension system

**Import**:
Adding **Models** from STL files. An STL file carries no unit, so each import says which unit its numbers are in; they are converted to the **Project's** **Units**.
_Avoid_: Load, open (Open is for projects)

**Export**:
Writing the selected **Models** to STL, as one file or a file for each (a **Group** can stay one file), in a chosen unit. Only selected models are exported; visibility does not affect this.
_Avoid_: Save as, dump

**Measurement**:
The angle and distances between two **Faces**, a face and a **Plane**, or two planes, shown on screen while they are selected. Not stored in a **Project**.
_Avoid_: Dimension, annotation

**Script**:
A Python file stored in a **Project** that manipulates its **Models**. A script can also be saved as a standalone file. Scripts are not used to rebuild a **Project** on load.
_Avoid_: Macro, plugin

**Preferences**:
The person's own choices, kept outside any **Project**: theme, default units, what import and export ask, warning sizes, key steps and the like.
_Avoid_: Options, settings (in what people read)
