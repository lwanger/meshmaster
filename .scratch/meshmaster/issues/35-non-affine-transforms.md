# 35: Non-affine transforms: bend, twist, curl, taper

**What to build:** Transforms that change a model's shape smoothly along an axis, beyond what a 4 x 4 matrix can do: bend, twist, curl and taper.

**Blocked by:** None. Best after the new window (step 3), so each gets a tool panel and on-screen handles.

**Status:** needs-triage (added 2026-11-15; not to start yet)

- [ ] **Taper:** scale the cross-section along an axis, from one factor at one end to another at the other.
- [ ] **Twist:** turn the cross-section about an axis, by an angle that grows along it.
- [ ] **Bend:** curve the model around an axis, so a straight bar becomes an arc of a chosen angle.
- [ ] **Curl:** roll the model up along an axis, like a bend whose angle keeps growing (a spiral).
- [ ] Each is one undo step, works on the selection, and has a preview while its values are changed.

## Notes

- These move each vertex by its own amount, so they cannot be shown by a matrix the way move, rotate and scale are during a drag (see geometry.py). The preview will need to move the drawn points themselves.
- A model with long, flat triangles bends badly, because only the corners move. Each transform should offer to subdivide first, splitting triangles until no edge is longer than a set length.
- Decide the pivot and the extent along the axis: the selection's bounding box by default, with the pivot choices agreed for rotate and scale (middle, origin, a picked point).
