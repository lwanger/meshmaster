# 75: Background color and sky

**What to build:** Choose what is behind the models: a color, a blend of two colors, or a sky.

**Blocked by:** None.

**Status:** needs-triage (added 2027-01-01; Lendray asked for it to go on the roadmap)

**Why:** Pictures made with `render` are always on white, which makes a building or a landscape look cut out.

- [ ] A plain color, and a blend from top to bottom.
- [ ] A sky that stays behind the models from every side.
- [ ] The same in the window and in `render`, kept in the project file.
- [ ] Never part of an export, and not counted when the view zooms to fit.

**Until then:** a picture of a sky on a plane behind the model (`project.add_photo`) works from the sides it faces. Fallingwater version 3 does this.
