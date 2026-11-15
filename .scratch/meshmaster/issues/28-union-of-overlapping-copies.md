# 28: Union of overlapping copies is refused

**What to build:** A union of two overlapping copies of a model should work, the same as two separate copies.

**Blocked by:** None

**Status:** done for now (cause found; the repair is a separate, later decision)

**Found:** Two copies of `chindex_finger.stl` placed 20 cm apart (the part is 68 cm wide, so they overlap heavily) give "These models could not be combined cleanly" after 28 seconds. Copies placed 100 cm apart union correctly in 23 seconds.

- [x] Find out whether the finger itself has self-intersecting or flipped triangles that make the kernel refuse overlaps.

  **Answer:** yes. The finger file is two closed shells (a base and the finger body) that cross each other in a band about 0.2 cm tall. Any copy of it overlaps itself. Overlapping copies of clean models union fine: two overlapping teapots union in 0.7 s (tests/test_shells.py).
- [x] A union of two overlapping copies gives a closed model, or a clear message that says why it cannot.

  The finger copies now get the clear message in about 4 s: "is made of parts that cut through each other". A closed result needs a repair of the file (merging the two shells), which is a separate decision.

Note (2026-11-14): the teapot shape was removed in 0.2.0; import a teapot STL instead.
