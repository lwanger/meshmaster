# 62: Rounder spheres

**What to build:** A sphere's **Segments** should make it rounder from top to bottom, not only around.

**Blocked by:** None.

**Status:** done (added and built 2026-12-22)

**Why:** A sphere always had 16 bands from top to bottom, whatever number of segments was asked for, so a large sphere showed flat rings.

- [x] The bands are half the segments, and at least the 16 there were, so a sphere with few segments is the same as before. There are never more than 128, past which only the file gets bigger.

## Notes
- A sphere with many segments has more triangles than it used to (96 segments: about 3 times as many), so joining many of them takes longer.
