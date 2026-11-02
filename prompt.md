# MeshMaster Application Design

I need to design a 3D model. I have an STL mesh that I want to use as the main portion, but need to make changes to it, such as clipping off part of the model, scaling it and adding a base. I want to write an application to help do this manipulation. Let's call it MeshMaster. There are several steps:

1) Define the requirements for the application. This includes the environment (e.g. cross platform) and the feature set.
2) Pick the technology stack to use. This includes the underlying 3D engine, the GUI and the language to code in.
3) Finalize the features
4) Implement and test
5) Iterate to refine

We'll want to do a grilling section on steps 1 through 3 before starting 4.

- Need to figure out 3D engine to use. Some 3D engine options:
	- Meshlib ([GitHub - MeshInspector/MeshLib: 3D geometry processing SDK: fast mesh boolean, mesh repair, decimation, remeshing, offset, point cloud triangulation and ICP registration. C++ with Python, C#, C and JavaScript bindings. · GitHub](https://github.com/MeshInspector/MeshLib), [MeshLib - 3D Mesh Processing Library C++, Python, C#, C, JavaScript](https://meshlib.io/))
	- Polydera trueform/meshlib ([Python Mesh Boolean Library Comparison and Benchmarks — 2026 · Polydera](https://polydera.com/algorithms/python-mesh-boolean-libraries-2026?utm_source=www.pythonweekly.com&utm_medium=newsletter&utm_campaign=python-weekly-issue-752-july-2-2026&_bhlid=e952ceaf33f6eb7d27789c1767a7d0c41972588b), [Polydera | Agentic Engineering in Production](https://polydera.com/))
	- SMLibPy ([GitHub - awv-informatik/smlibpy · GitHub](https://github.com/awv-informatik/smlibpy))
	- PyMesh ([GitHub - PyMesh/PyMesh: Geometry Processing Library for Python · GitHub](https://github.com/PyMesh/PyMesh))
	- Other suggestions?
	- Discuss pros/cons
- GUI: Which GUI technology to use?
	- would like to be cross platform
	- pyside
	- tkinter?
	- flet
- Features:
	- Load STL (into new environment or existing models), Export STL. STL load should have a checkbox for units used (e.g. whether the STL is in inches or cm.)
	- Pick from list of models on which model(s) to work on
	- On-screen virtual trackball to transform selected models -- translate, rotate, scale (unform/non-uniform). For each allow typing in numbers for amount of transform (eg. translate by 1 cm in X, or scale by 125%)
	- On-screen selection of faces to get measurement of distance between them
	- undo/redo
	- Boolean operations on selected STLs -- union/intersection/difference
	- Define a plane -- initially axis aligned, then allow transform (translate/rotate). Allow creation of a plane parallel to a selected face too.
	- Split model with a plane
	- Allow Python scripts to manipulate the model
	- Settings: set units cm vs inches?
	- Suggestions for other features?
