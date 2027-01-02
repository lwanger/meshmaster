# 73: Texture maps

**What to build:** Put a picture on the surface of a model (stone, wood, water, leaves), so that a simple shape with few triangles looks detailed on screen.

**Blocked by:** None.

**Status:** needs-triage (added 2027-01-01; Lendray asked for it to go on the roadmap)

**Why:** The Fallingwater example needed about 600,000 triangles because every stone is its own block. With a stone picture on plain walls, a few thousand would look as good or better.

- [ ] Give a model a picture, from a file or from a few that come with MeshMaster (stone, wood, concrete, water, grass), and set its real size, turn and position.
- [ ] Wrap it without the person having to think about it: flat walls by the way they face, round parts around their axis.
- [ ] See it in the window and in pictures made with `render`.
- [ ] See-through parts of a picture (leaves on a flat card), so that a tree can be a few triangles.
- [ ] Perhaps also a bump picture, so that light catches the joints between stones.
- [ ] Kept in the `.meshmaster` file and written to GLB. STL cannot hold it.
- [ ] A script call and an assistant tool for it, as for colors.
- [ ] **Printing:** textures are for the screen and are left out of ordinary print files; say so when exporting. Full-color printers (such as the Stratasys Objet line) can print them, so look at writing them to 3MF or to OBJ for those.
