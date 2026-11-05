# 26: Speed with large models

**What to build:** Operations on large models should feel immediate. Reported on victus with a copy of `chindex_finger.stl` (178,600 polygons): a boolean takes several seconds and a rotate takes about a second. That is slow on a machine with a GPU.

**Blocked by:** None

**Status:** needs-triage

**Likely causes to check first:** every change calls `show_project`, which rebuilds every actor and recomputes normals for every model, even when only one model changed or only the selection changed. Measure before changing anything.

- [ ] Measure where the time goes for a rotate, a boolean and a selection click on a 178k-polygon model.
- [ ] A rotate or move of one model redraws only that model.
- [ ] Clicking to select does not rebuild the meshes.
- [ ] A boolean on two large models finishes in a time the user accepts (target: under a second on victus, to be agreed).
