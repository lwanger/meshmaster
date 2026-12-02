# 52: Curved text: a seam problem (details to confirm)

**What to build:** Fix a visible seam or join problem in curved text (ticket 39, slice 2: text bent around a cylinder with `smlibpy.bend`, and text placed on a round wall).

**Status:** needs-triage (added 2026-12-01). The original reproduction was not written down, so the exact symptom is unknown; the owner is asked to supply a picture or script that shows it.

## To do
- [ ] Get a reproduction (a script such as `project.add_text("...", radius=..., angle=...)` or text placed on a round wall) and say what the seam looks like and where it appears.
- [ ] Write a test that fails for it, then fix it.

## Related
Ticket 39 (text); commit 3f07337 (text on a round wall: the curve radius follows the wall); ticket 35 (non-affine transforms, which bend shares).
