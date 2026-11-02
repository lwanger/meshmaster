# SMLibPy is the mesh engine

MeshMaster uses SMLibPy for booleans, repair, decimation, and STL input and output. It is MIT-licensed with no restriction on personal, shared, or commercial use. The alternatives were MeshLib and trueform, which are free only for non-commercial use and need a paid license for commercial use, and PyMesh, whose Python 3.14 support I could not verify. The trade-off is that SMLibPy has a single maintainer account on PyPI, so its recent activity should be checked before committing, and switching engines later would mean rewriting the mesh-operation layer.
