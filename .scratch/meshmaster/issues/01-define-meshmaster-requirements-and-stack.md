# Define MeshMaster requirements, technology stack, and feature set

Status: resolved
Category: enhancement
Type: task
Source: prompt.md

## Goal

Design MeshMaster, a desktop application for editing STL meshes. The main use case: take an existing STL, clip off part of it, scale it, and add a base to make a printable 3D model.

## Plan (from prompt.md)

1. Define the requirements: environment (e.g. cross platform) and feature set.
2. Pick the technology stack: 3D engine, GUI toolkit, and language.
3. Finalize the features.
4. Implement and test.
5. Iterate to refine.

Grilling covers steps 1 through 3 before any implementation (step 4).

## Open questions to resolve

### 3D engine

Candidates from the brief, with pros and cons still to be discussed:
- MeshLib
- Polydera trueform / meshlib
- SMLibPy
- PyMesh
- Other suggestions welcome

### GUI

Candidates: PySide, tkinter, flet. Cross-platform is required.

### Features

- Load STL into a new environment or an existing model. Export STL. STL load has a units checkbox (inches or cm).
- Pick from a list of models to work on.
- On-screen virtual trackball to transform the selected models: translate, rotate, scale (uniform and non-uniform). Each transform accepts typed numeric values (e.g. translate 1 cm in X, scale by 125%).
- On-screen face selection to measure the distance between faces.
- Undo / redo.
- Boolean operations on selected STLs: union, intersection, difference.
- Define a plane: axis-aligned at first, then translatable and rotatable. Create a plane parallel to a selected face.
- Split a model with a plane.
- Python scripts can manipulate the model.
- Settings: units (cm vs inches).
- Suggestions for other features are welcome.
