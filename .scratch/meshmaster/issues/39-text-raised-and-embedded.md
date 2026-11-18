# 39: Text: a stand-alone shape, flat or curved

**What to build:** Text as a model of its own, not tied to a face. The text is made, placed, and then joined to a model or cut from it with the existing Boolean tools: union for raised text, difference for embedded (recessed) text. No special "put it on a face" step is needed.

**Blocked by:** None. Uses the Boolean tools, the Add tool panel, and the shapes.

**Status:** needs-triage (added 2026-11-18, changed the same day after the user's idea; not to start yet)

- [ ] **Add > Text** (and an Add tool page): type the text, choose a font, a size (letter height) and a thickness (how far the letters stand out). It becomes a model in the project, like Add > Box.
- [ ] **Flat:** the letters lie in a plane, one face toward the viewer; thickness is the depth. Placed at the origin, then moved and turned like any model.
- [ ] **Curved:** the text bends around an axis. Two numbers: the **radius** it follows and the **angle** it covers (so it wraps a cylinder, a ring or a part of one). Curving outward or inward (for text on the outside or the inside of a ring).
- [ ] The text is a real closed solid, so Boolean union (raised) and difference (embedded) work on it. Letters with holes (O, A, B) and separate pieces (i, j, a word) come out correct.
- [ ] A preview of the letters in the view before it is added.
- [ ] Works in scripts: `project.add_text(text, font=None, size=..., thickness=..., radius=None, angle=None)`, documented in `docs/scripts.md`.

**To settle:**
- **Fonts:** the system's installed fonts, or a few bundled ones with open licenses. Bundled ones make files the same on every machine.
- **How to make the letters:** outlines from a font library (fontTools or the Qt font engine give them as curves), flattened to polygons, extruded exactly with smlibpy's sketch tools, then bent for the curved case. Curving is a non-affine transform, so it may share work with ticket 35 (bend); another way is to build the curved letters directly on a cylinder.
- **Alignment helpers:** a way to put text onto a chosen face (for example "Place on face": move and turn the text to lie on it). Not needed for a first version, since move, rotate and the plane tools can do it.
