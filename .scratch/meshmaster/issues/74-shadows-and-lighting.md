# 74: Shadows, soft corner shading and lighting

**What to build:** Make any model look more solid and real on screen, without adding triangles to it.

**Blocked by:** None.

**Status:** needs-triage (added 2027-01-01; Lendray asked for it to go on the roadmap)

**Why:** In the Fallingwater example the undersides of the terraces had to be given darker colors by hand, because the view draws no shadows. With shading in the view, every model gets that depth for free.

- [ ] **Soft corner shading** (ambient occlusion): corners, gaps and undersides are a little darker.
- [ ] **Shadows** from one main light.
- [ ] **Lighting settings:** a few ready-made choices (such as studio, sunny, overcast and evening) before any sliders, then the direction and the strength of the light.
- [ ] How shiny a model is, perhaps, so that glass, water and metal look different from stone.
- [ ] The same in the window and in pictures made with `render`, so that an assistant sees what the person sees.
- [ ] Each can be turned off. Check the speed on a large model (Fallingwater version 1 has 600,000 triangles) and how it looks with see-through models.
- [ ] Only for the screen: it changes no model and no print file.

See also ticket 73 (texture maps) and ticket 75 (background).
