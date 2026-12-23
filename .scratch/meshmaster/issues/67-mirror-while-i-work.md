# 67: Mirror while I work

**What to build:** Two models kept as mirror images while either one is changed: move one eye, and the other follows.

**Blocked by:** None.

**Status:** needs-triage (added 2026-12-22; on the roadmap, Lendray likes the idea and it is not to start yet)

**Why:** Faces, animals and vehicles are mostly the same on both sides. Today Mirror makes a copy once; after that every change has to be made twice. One of the ideas for making MeshMaster usable by novices, children included.

## Proposal
- [ ] A switch, "Mirror while I work", with the middle plane shown in the view. A shape added or moved on one side appears on the other.
- [ ] Drag handles as usual, with both sides moving live during the drag.
- [ ] One undo step takes back both sides.
- [ ] Switching it off leaves two ordinary models.

## To discuss
- What happens to a shape that crosses the middle.
- Which changes carry over: moves, turns, sizes and color surely; Booleans and shaping are harder.
- This needs the project to remember that two models are a pair, and the file to store it. MeshMaster otherwise stores geometry only (ADR 0001).
