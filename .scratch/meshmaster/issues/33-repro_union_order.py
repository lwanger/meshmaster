"""Reproduces: smlibpy mesh union gives different results depending on the order of the operands.

Setup: a teapot (a closed, single-shell model, in 33-teapot-closed.stl beside this script) and a copy of it
moved 0.5 along x.
Expected: the union works in either order and both orders give the same result.
Observed: teapot + moved works, moved + teapot raises ModelingError.

Requires: smlibpy 0.6.2. MeshMaster is not needed.
Run: python 33-repro_union_order.py
"""
from pathlib import Path

import numpy as np
from smlibpy import Mesh, import_stl

teapot = import_stl(str(Path(__file__).with_name("33-teapot-closed.stl")))
moved = Mesh(np.asarray(teapot.vertices) + [0.5, 0.0, 0.0], np.asarray(teapot.triangles))
print("teapot volume:", round(float(teapot.volume), 6), "closed:", teapot.is_closed())

for label, first, second in (("teapot + moved", teapot, moved), ("moved + teapot", moved, teapot)):
    try:
        result = first + second
        print(f"{label}: union volume {float(result.volume):.6f}")
    except Exception as error:  # the kernel's refusal is ModelingError
        print(f"{label}: refused: {type(error).__name__}: {str(error)[:150]}")
