# 33: Mesh union and intersection depend on the order of the operands (smlibpy)

**Status:** documented; not fixed. Not planned for now. Reproduce with `33-repro_union_order.py`.

**Summary:** For the same two closed meshes, smlibpy's mesh union can give different results depending on which mesh is first. Either the result is refused, or it is wrong with a plausible-looking volume.

**Reproduction (simple):** a teapot (closed, one shell, 17,414 triangles) and a copy moved 0.5 along x.
- `teapot + moved`: union volume 0.180078.
- `moved + teapot`: refused with `ModelingError: ... returned a volume of 0, where 0.0939281 to 0.187856 is possible`.

**Finger case (larger):** two copies of a finger model (two closed shells in each, 409,110 triangles each, slightly rotated and moved).
- Union with the first finger first: only about 25% of the first finger's surface lies inside the result, and the volume is 43.37. Wrong.
- Union with the copy first: about 98% of the first finger's surface and 99.99% of the copy's lie inside, volume 63.90. Looks correct to the user.
- Intersection with the first finger first: about 24% of the result's surface lies inside the second finger. Wrong.
- Intersection with the copy first: about 96% inside each input. Closer.

**What was checked:**
- Simple shapes (box, sphere, cylinder, cone, pyramid), translated and rotated: same result in either order. No problem found.
- The kernel's volume check (between the larger input's volume and the sum) does not catch the wrong finger union, because its volume falls inside that range.

**Library notes (smlibpy 0.6.2):**
- `Mesh` booleans call the kernel's mesh Boolean. The library's own comment says these "often return open or wrong meshes".
- The refusal message suggests `(part_a + part_b).mesh()`, the exact-part route (`Part`, OpenCASCADE). This would need a triangle mesh converted to exact faces first, which is a bigger change. Not tried.

**Impact on MeshMaster:** the Boolean panel uses the order of selection (model list order). A user cannot choose the order directly, so a union can come out wrong with no warning. Mitigation for now: check results by sampling surface points, and retry in the other order (not built).

**Next steps (for the issue):**
- Send the reproduction to the smlibpy project.
- Decide later whether to try the exact-part route or add the sampling check.

**Where the cause sits:** The smlibpy Python wrapper (`mesh.py`, `_bool`) builds a kernel mesh from each operand with the same code, then calls `k.poly_boolean(a, b, op)`. That call is in the compiled `_core` library (about 20 MB), which has no source in the package. So the order-dependence is inside the kernel, not the Python layer. Not debugged further here; to be reported to the smlibpy maintainers with the reproduction.

**Additional kernel failure (victus, Windows):** on dos_fingers_repaired (two models of about 409,000 triangles each), the worker process crashed with an access violation (exit code 3221225477) in both orders, for both union and intersection, within about 20 seconds. This is a crash, not a wrong result, so it's a separate report from the order issue above.

**Smallest reproduction of the segfault (reproduced on Windows):** kernel_crash_repro.meshmaster, two closed pieces of the finger model (19,882 and 18,542 triangles). Select both models and run Union with the copy first. The kernel exits with an access violation (Windows) or a segmentation fault (Linux). The pieces are made with the plane split (commit 969f507): cut at x median, then y median, then z median minus 0.25, then x low at its median, then z high at its median.
