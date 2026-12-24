# MeshMaster

A general tool for viewing and editing STL meshes: placing, combining, cutting, shaping and measuring them.

## Language

**Project**:
A saved, reloadable workspace that holds every **Model**, **Group** and **Plane** in it, its **Units** and its **Scripts**. A new project is what the brief calls a "new environment." Undo history is not saved with it.
_Avoid_: Environment, scene, workspace

**Model**:
A single mesh in a **Project**, loaded from STL or made as a **Shape**. Its geometry is in the **Project's** **Units**. It can be transformed and exported on its own, shown as a wireframe, given its own color (which 3MF and GLB exports carry) and opacity (which only GLB carries), or hidden without being removed.
_Avoid_: Mesh, object, part

**Group**:
**Models** kept together under one name: selecting the group selects them all, and a transform moves them as one. A model is in at most one group. A group left with no models goes away.
_Avoid_: Assembly, folder, layer

**Plane**:
A flat reference surface stored in a **Project**, used to split and mirror **Models** and to measure against. It can be across X, Y or Z at an offset, moved, turned, or placed parallel to a **Face** or another plane.
_Avoid_: Cut plane, split plane

**Photo**:
A picture on a **Plane**, shown as a backdrop to model against. It has a size, a turn and an opacity, keeps its proportions unless it is stretched on purpose, and can be locked so that it is not moved by accident. Its middle is the plane's origin, so moving the plane moves the photo. It is saved in the **Project** file and never exported.
_Avoid_: Decal, reference image, texture

**Face**:
A face of a **Model**, picked as one: the connected triangles that lie in one plane, or, once the model has been shaped, a face of its **Solid** (a rounded edge is one face; half of a split face is a face). Picked to measure, to place a **Plane** parallel to it, or to push or pull.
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
One way of working, of which exactly one is active: Select, Move, Rotate, Scale, Push or pull, Add shape, Plane, Boolean, Split, Mirror, Array or Measure. The active tool decides what the right panel shows and whether **Handles** are drawn.
_Avoid_: Mode, command

**Handle**:
An on-screen control drawn on the **Selection** by the Move, Rotate and Scale **Tools** (an arrow, ring, arm or square to drag, or the center), or on the one picked **Face** by Push or pull (an arrow along its outward normal).
_Avoid_: Gizmo, widget, manipulator

**Lock**:
The axis, or the plane across an axis, that a drag of a **Handle** is kept to. Set by tapping X, Y or Z; released by tapping again or by changing **Tool**.
_Avoid_: Constraint, snap

**Shape**:
A built-in model the app can make, sized by typed numbers. Shapes are ordinary **Models** once added. The set is box, sphere, cylinder, cone, tube, torus, capsule, and three- and four-sided pyramids; round ones take a number of sides.
_Avoid_: Primitive, preset

**Array**:
Copies of the selected **Models**, laid out in a grid (a count and a gap along X, Y and Z) or around an axis (a count and a total angle, at a distance from the axis, optionally rising along it per copy: a helix). The count includes the original. Each copy is a separate **Model**.
_Avoid_: Pattern, repeat

**Boolean**:
Combining two or more **Models** by union, intersection or difference (subtract). In a difference one model or **Group** is the base, which is kept with the others cut away from it; unless chosen, it is the first selected in **Project** order. The inputs are replaced by the result unless "keep originals" is checked.
_Avoid_: Merge, combine

**Solid**:
The exact shape behind a **Model** while it is being shaped (pushing or pulling a face, splitting a face, chamfers and fillets). Made from the model's mesh the first time, and kept while the model is shaped, so a split face stays split and a rounded edge stays round. A move, a boolean or anything else that changes the mesh another way starts again from the mesh. Only a closed model made of a limited number of flat faces can be shaped.
_Avoid_: Part, body, B-rep

**Split**:
Cutting **Models** with a **Plane**, keeping both pieces as separate models, or only the piece above or below the plane (trim). Above is the side the plane's normal points to. Keeping both pieces can add **Joints** so they line up when put back together.
_Avoid_: Cut, slice

**Reshape**:
A bend, a taper or a twist of the selected **Models** along one axis, together, as one step. One end (or the middle) stays still. Only the resulting geometry is kept, so a reshape cannot be edited afterward, only undone.
_Avoid_: Deform, warp, non-affine transform

**Joints**:
Round pegs with matching holes, or a dovetail tab and slot, added to a **Split** that keeps both pieces. Pegs and the tab are on the piece above the plane; a clearance leaves room around them for the fit. Made on the pieces' **Solids**, and refused when they do not fit the cut.
_Avoid_: Connectors, dowels

**Units**:
The length unit a **Project** works in: millimeter, centimeter or inch. Every **Model** in a **Project** shares it. Changing a project's units keeps every model's real size, so the numbers change.
_Avoid_: Scale, dimension system

**Import**:
Adding **Models** from STL files. An STL file carries no unit, so each import says which unit its numbers are in; they are converted to the **Project's** **Units**.
_Avoid_: Load, open (Open is for projects)

**Export**:
Writing the selected **Models** to STL (no color, in a chosen unit), 3MF (names and colors, to print) or GLB (names, colors and opacity, to look at), as one file or a file for each (a **Group** can stay one file). In a 3MF each **Group** is one object whose models are its parts, unless the parts are asked to be separate. Only selected models are exported; visibility does not affect this.
_Avoid_: Save as, dump

**Measurement**:
The angle and distances between two **Faces**, a face and a **Plane**, or two planes, shown on screen while they are selected. Not stored in a **Project**.
_Avoid_: Dimension, annotation

**Mark**:
Something drawn flat over the 3D view (a pen line, a circle or an arrow, with an optional note) to show an assistant what is meant. It belongs to the direction the camera looked in when it was drawn: it follows a zoom or a slide, and hides when the view turns. It is not a **Model**: it is not saved in the **Project**, not exported and not a step in undo.
_Avoid_: Annotation, markup, sketch

**Script**:
A Python file stored in a **Project** that manipulates its **Models**. A script can also be saved as a standalone file. Scripts are not used to rebuild a **Project** on load.
_Avoid_: Macro, plugin

**Preferences**:
The person's own choices, kept outside any **Project**: theme, default units, what import and export ask, warning sizes, key steps and the like.
_Avoid_: Options, settings (in what people read)
