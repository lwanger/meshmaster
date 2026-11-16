# 10: Typed transforms and undo

**What to build:** Translate, rotate, and scale the selected models using typed numbers, with undo and redo.

**Blocked by:** 07

**Status:** done (every item built; closed 2026-11-16)

- [x] The GUI lists the relevant axis and takes a typed value for each. (Axis entry is GUI; the Project takes the values per axis.)
- [x] Rotation is around an axis through the center of the selection.
- [x] Scale is uniform by default, with a checkbox for non-uniform scale.
- [x] Undo and redo cover each transform while the project is open.
- [x] Undo history is cleared when the project closes.

The checkbox for non-uniform scale is GUI; the Project takes uniform or per-axis factors.
