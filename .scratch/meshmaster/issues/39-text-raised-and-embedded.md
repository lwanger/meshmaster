# 39: Text: raised and embedded (engraved)

**What to build:** Add text to a model. Raised text stands out of a face; embedded text is cut into it. The text is a real shape of the model, so it can be moved, split, saved and exported like any other part.

**Blocked by:** None. Uses push or pull's exact solids (step 5); a face to put the text on is picked as for Split a face.

**Status:** needs-triage (added 2026-11-18; not to start yet)

- [ ] A Text tool: type the text, pick a font, a size and a height or depth, and pick a face to put it on.
- [ ] Raised: the letters are joined to the model, standing out by the height.
- [ ] Embedded: the letters are cut into the model, to the depth.
- [ ] The text lies on the picked face, readable from outside, with a rotation and an offset on the face.
- [ ] A preview in the view before it is applied.
- [ ] Text on a curved face (wrapping): later.
- [ ] Works in scripts (`project.add_text(...)`).

**To settle:** which fonts (the system's, or a few bundled ones with open licenses); how the kernel makes letter outlines (smlibpy may have text; otherwise outlines from a font library, extruded and fused or cut).
