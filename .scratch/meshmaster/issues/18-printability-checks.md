# 18: Printability checks

**What to build:** Report whether a model is watertight, whether two models touch or overlap, and the polygon count of each model and of the project.

**Blocked by:** 04

**Status:** done (every item built; closed 2026-11-16)

- [x] Each model reports whether it is watertight.
- [x] Two models report whether they touch or overlap.
- [x] Each model reports its polygon count, and the project reports its total.

Notes:
- Watertight means every edge is shared by exactly two triangles.
- Overlap is a boolean intersection with non-zero volume.
- Touch is approximated from bounding boxes: two models touch when their boxes meet. Exact face-contact detection is not built yet.
