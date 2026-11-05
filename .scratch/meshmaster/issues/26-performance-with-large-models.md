# 26: Speed with large models

**What to build:** Operations on large models should feel immediate.

**Blocked by:** None

**Status:** needs-triage

**Measured (sandbox CPU, chindex_finger.stl, 415,192 triangles, 68 x 43 x 79 cm):**

| Operation | Time | Where the time goes |
|---|---|---|
| Rotate one model | 17 ms | fast |
| Selection click (refresh) | about 2.0 s | 1.0 s the watertight check for the status bar, run on every model every refresh; 0.4 s recalculating normals for every model on every refresh |
| Union of two copies placed apart | 23 s | boolean kernel |
| Union of two overlapping copies | refused after 28 s | see ticket 28 |

A generated 178,800-triangle sphere refreshed in about 0.1 s, so timing depends on the model. The finger's refresh cost is mostly our own Python code, not the GPU.

**Plan:** cache the watertight result and the normals per mesh, and recompute them only when that model's mesh changes. Then measure again. Decimated display (ticket to follow) only matters once the rendering cost is measured.

- [ ] A selection click on the finger takes under 0.2 s.
- [ ] Rotating one model redraws only that model.
- [ ] The status bar still shows the right watertight state after an edit.
- [ ] A boolean on two large models is measured on victus and the time recorded.
