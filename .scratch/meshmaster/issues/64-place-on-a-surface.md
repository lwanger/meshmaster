# 64: Place or draw on a model's surface

**What to build:** Put a shape, a line or a piece of text on the surface of a model by saying roughly where, and have MeshMaster work out exactly where the surface is and which way it faces.

**Blocked by:** None.

**Status:** needs-triage (added 2026-12-22; a proposed idea, to discuss further, not to start yet)

**Why:** Found while building a cartoon figure with scripts. Every eyebrow, line and lip on the face needed its own calculation of where the curved surface was at that spot, and a small change to the head meant doing them all again.

## Proposal
- [ ] **Find the surface (scripts first):** a call that takes a model and a direction to look from (for example "from the front, at x = 5, z = 40") and gives back the point on the surface and the way it faces there.
- [ ] **Place on the surface:** put a model so it sits on that point, turned to match the surface, and sunk in by a chosen depth. In the window: pick a shape, then click where it goes.
- [ ] **Draw on the surface:** a raised or sunk line of a chosen width that follows the surface through a few clicked points.

## Notes
- `project.add_text(on_face=...)` already lays text on a flat face; this is the same idea for curved surfaces.
- The 3D view already finds the point under the pointer (`Viewport._cast`), which is most of what a click-to-place tool needs.
- Drawing on a surface needs a round line through points, which ticket 65 also needs.

## To discuss
- Whether placed things should stay separate models (easy to move again) or be joined at once.
- Whether they should follow when the model under them is changed. MeshMaster stores geometry and not the steps that made it (ADR 0001), so probably not.

## Comments

**2026-12-22: "Stick on", the version for novices.** Lendray likes this for the roadmap: drag a shape onto a model and it slides along the surface, always facing outward, with a live preview while dragging. Plain names, and the numbers tucked away. It would be the window's side of "Place on the surface" above.
