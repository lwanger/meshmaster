# MeshMaster

A tool for editing STL meshes so they can be turned into printable models.

## Language

**Project**:
A saved, reloadable workspace that holds every **Model** and **Plane** in it, plus notes and an integer **Version** so its history can be seen. A new project is what the brief calls a "new environment."
_Avoid_: Environment, scene, workspace

**Version**:
A whole-number counter on a **Project** that increases by one on each save (e.g. v7 to v8). Each version keeps a note and save date, and optionally the geometry of the models at that point.
_Avoid_: Revision, build

**Model**:
A single STL mesh loaded into a **Project**. Its geometry is converted to the **Project's** **Units** on load, and it can be transformed and exported on its own. A model can be hidden without being removed.
_Avoid_: Mesh, object, part

**Selection**:
The set of **Models** that the next operation acts on. It can be one model, a subset, or all of them. Operations are disabled when the selection is empty. New shapes and arrays become the selection.
_Avoid_: Active, current, focus

**Shape**:
A built-in parametric model the app can create, sized by typed numbers. Shapes are ordinary **Models** once added. The standard set is box, sphere, three-sided pyramid, four-sided pyramid, cone, cylinder, and teapot.
_Avoid_: Primitive, preset

**Array**:
Copies of the selected **Models** laid out in a grid, set by a count and a gap along X, Y, and Z. Each copy is a separate **Model**.
_Avoid_: Pattern, repeat

**Boolean**:
Combining two or more **Models** by union, intersection, or difference. The inputs are replaced by the result unless "keep originals" is checked.
_Avoid_: Merge, combine

**Plane**:
A flat reference surface stored in a **Project**, used to split and mirror **Models**. It can be axis-aligned, translated, rotated, or placed parallel to a selected face.
_Avoid_: Cut plane, split plane

**Units**:
The length unit a **Project** works in: centimeter, millimeter, or inch. Every **Model** in a **Project** shares the project's unit. Changing a project's units rescales its models.
_Avoid_: Scale, dimension system

**Export**:
Writing selected **Models** to STL, in the **Project's** **Units**. Only selected **Models** are exported; visibility does not affect this.
_Avoid_: Save as, dump

**Measurement**:
A distance between two faces, shown on screen. Not stored in a **Project**.
_Avoid_: Dimension, annotation

**Script**:
A Python file stored in a **Project** that manipulates its **Models**. A script can also be saved as a standalone file. Scripts are not used to rebuild a **Project** on load.
_Avoid_: Macro, plugin
