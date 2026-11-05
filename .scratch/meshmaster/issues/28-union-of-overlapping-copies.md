# 28: Union of overlapping copies is refused

**What to build:** A union of two overlapping copies of a model should work, the same as two separate copies.

**Blocked by:** None

**Status:** needs-triage

**Found:** Two copies of `chindex_finger.stl` placed 20 cm apart (the part is 68 cm wide, so they overlap heavily) give "These models could not be combined cleanly" after 28 seconds. Copies placed 100 cm apart union correctly in 23 seconds.

- [ ] Find out whether the finger itself has self-intersecting or flipped triangles that make the kernel refuse overlaps.
- [ ] A union of two overlapping copies gives a closed model, or a clear message that says why it cannot.
