# 26: Speed with large models

**What to build:** Operations on large models should feel immediate.

**Blocked by:** None

**Status:** waiting for the victus boolean timing

**Measured (sandbox CPU, chindex_finger.stl, 415,192 triangles, 68 x 43 x 79 cm):**

| Operation | Time | Where the time goes |
|---|---|---|
| Rotate one model | 17 ms | fast |
| Selection click (refresh) | about 2.0 s | 1.0 s the watertight check for the status bar, run on every model every refresh; 0.4 s recalculating normals for every model on every refresh |
| Union of two copies placed apart | 23 s | boolean kernel |
| Union of two overlapping copies | refused after 28 s | see ticket 28 |

A generated 178,800-triangle sphere refreshed in about 0.1 s, so timing depends on the model. The finger's refresh cost is mostly our own Python code, not the GPU.

**Done:**

- The watertight check is no longer run on every refresh. It is a Tools > Check watertight menu item that reports the selection (or every model when nothing is selected).
- Drawn meshes (with normals) are cached per model and reused while the mesh object is unchanged.
- A geometry change reuses the old normals only when the change is a similarity: translation, rotation, uniform scale (any sign), or a mirror (scale factors of -1 or 1 on each axis, so the sizes stay equal). Those keep every angle between neighbouring faces, so the 30 degree splits stay the same and the normals just move with the surface. Mirrors also reverse the drawn faces.
- Non-uniform scales (e.g. x 2 alone, or x -1 with y 2) change face angles and can change the splits, so their normals are recalculated. Booleans and any change in vertex count are recalculated too.

Tests in `tests/test_display_normals.py` compare the reused drawing with a fresh one for each kind of move.

**Measured after the change (sandbox CPU, chindex_finger.stl):**

| Operation | Before | After |
|---|---|---|
| Selection click (refresh) | about 2.0 s | 8 ms |
| Rotate one model (refresh) | about 2.0 s | 63 ms, normals reused |
| Mirror (scale x -1) | about 2.0 s | 85 ms, normals reused |
| Non-uniform scale (x 1.1) | about 2.0 s | 541 ms, normals recalculated |

**Open:**

- [x] A selection click on the finger takes under 0.2 s.
- [x] Rotating one model redraws only that model.
- [x] The Check watertight item reports the right state after an edit. (tests/test_status.py: after a move, a scale and a boolean)
- [ ] A boolean on two large models is measured on victus and the time recorded. (still open: needs the time from victus)

**Decision (later):** a decimated display while moving is on hold. The caching and on-demand watertight check made the window responsive enough. Reopen this as a new ticket only if moving large models becomes laggy again.

**Victus attempt (dos_fingers_repaired, two models of about 409,000 triangles each):** no time recorded. The worker process crashed in the kernel (Windows exit code 3221225477, an access violation). All four runs crashed within about 20 seconds or less:

- Union, copy first: crashed
- Union, copy second: crashed
- Intersection, copy first: crashed
- Intersection, copy second: crashed

The crash is a native failure in the kernel, not a Python error, so the boolean timing stays open. Related: ticket 33 (kernel order dependence). The Python side now reports a dead worker as an error (commit 15126a9).

**Reference timing on victus (fine spheres, not the finger model):** fine_spheres.meshmaster, two spheres of 199,200 triangles each, offset 0.5. Measured by the user on victus:

- Union: 4.63 s
- Intersection: 3.71 s
- Subtraction: 4.17 s

These show the boolean time for large models on victus. The finger model is still open: its union and intersection crash in the kernel (see the notes above).
