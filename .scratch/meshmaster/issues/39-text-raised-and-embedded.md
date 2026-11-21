# 39: Text: a stand-alone shape, flat or curved

**What to build:** Text as a model of its own, not tied to a face. The text is made, placed, and then joined to a model or cut from it with the existing Boolean tools: union for raised text, difference for embedded (recessed) text. No special "put it on a face" step is needed.

**Blocked by:** None. Uses the Boolean tools, the Add tool panel, and the shapes.

**Status:** done (slices 1-3). Slice 1 done: flat text, 7 bundled font families (real bold/italic files) plus font file, Add > Text, tool page with preview, multi-line text, left/center/right alignment, **bold**/*italic* markup, facing (Front by default), position, spin, `project.add_text`. Slice 2 done: curved text (radius or angle, outward/inward, true wrap with smlibpy.bend). Slice 3 done: Place on face (offset, shift, spin; join or cut keeps the model) and an Installed fonts list.
(Added 2026-11-18.) Known limit: the kernel cannot mesh some glyphs (script font's %; some fonts with overlapping contours, e.g. Work Sans g), so fonts were chosen that mesh every ASCII character; a bad glyph gives a clear error.

- [ ] **Add > Text** (and an Add tool page): type the text, choose a font, a size (letter height) and a thickness (how far the letters stand out). It becomes a model in the project, like Add > Box.
- [ ] **Flat:** the letters lie in a plane, one face toward the viewer; thickness is the depth. Placed at the origin, then moved and turned like any model.
- [ ] **Curved:** the text bends around an axis. Two numbers: the **radius** it follows and the **angle** it covers (so it wraps a cylinder, a ring or a part of one). Curving outward or inward (for text on the outside or the inside of a ring).
- [ ] The text is a real closed solid, so Boolean union (raised) and difference (embedded) work on it. Letters with holes (O, A, B) and separate pieces (i, j, a word) come out correct.
- [ ] A preview of the letters in the view before it is added.
- [ ] Works in scripts: `project.add_text(text, font=None, size=..., thickness=..., radius=None, angle=None)`, documented in `docs/scripts.md`.

**To settle:**
- **Fonts:** the system's installed fonts, or a few bundled ones with open licenses. Bundled ones make files the same on every machine.
- **How to make the letters:** outlines from a font library (fontTools or the Qt font engine give them as curves), flattened to polygons, extruded exactly with smlibpy's sketch tools, then bent for the curved case. Curving is a non-affine transform, so it may share work with ticket 35 (bend); another way is to build the curved letters directly on a cylinder.
- **Place on face (wanted, not optional):** lying the text flat on a face is easy, but then moving it along the face's normal to sink it in is awkward by hand. So the Text tool gets a **Place on face** step: pick a face, and the text is turned to lie on it, reading the right way up, with fields for **offset along the face's normal** (negative sinks the text into the model, positive raises it), plus a spin on the face and a shift across it. Raised and embedded text are then two numbers on one page: `offset` and `thickness`, followed by a Boolean union or difference (the page can offer "Join" or "Cut" and do both steps).
