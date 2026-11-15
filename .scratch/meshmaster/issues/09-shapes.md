# 09: Shapes

**What to build:** Add a box, sphere, three-sided pyramid, four-sided pyramid, cone, cylinder, or teapot, sized by typed numbers.

**Blocked by:** 07

**Status:** done

- [x] Each shape can be added from the Shapes menu (tests/test_shapes_menu.py).
- [x] Sizes are typed numbers in the project's unit.
- [x] A new box defaults to 1 by 1 by 1.
- [x] The new shape becomes the selection.
- [x] The teapot is added from the bundled Utah teapot STL (`assets/teapot.stl`), scaled so its largest dimension equals the typed size.

## Open

- Teapot: built from `assets/teapot.stl` (binary, 17,382 triangles, from https://users.cs.utah.edu/~dejohnso/models/teapot.stl). The source page states no license; resolve before publishing the repo publicly.
- Box, cylinder, cone, pyramid, sphere, and teapot are built; each sits on the build plate and is centred on x and y.

Note (2026-11-14): the teapot shape was removed in 0.2.0; import a teapot STL instead.
