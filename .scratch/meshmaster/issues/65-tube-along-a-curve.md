# 65: Tapered tubes that follow a curve (arms, tails, stems)

**What to build:** An easy way to make a bent, tapering round shape such as an arm, a sleeve, a tail or a stem.

**Blocked by:** 35 (bend, twist, curl and taper), if that is the way chosen.

**Status:** needs-triage (added 2026-12-22; being discussed with ticket 35, not to start yet)

**Why:** Found while building a cartoon figure with scripts. Each sleeve was made of 19 overlapping balls of shrinking size, because no shape bends and tapers.

## Ways to do it
- **Bend and taper an ordinary shape (ticket 35).** Add a cylinder or capsule, taper it, then bend it, with a preview while the values change. Lendray does not want a 2D sketch feature, and suggested this instead on 2026-12-22. It has no new kind of thing to learn, and works on any model.
- **A tube through points, for scripts only.** A call that takes a list of points and a thickness at each. More exact for an assistant, but not something to draw by hand.

## Notes
- One bend makes a simple arc. An S-shaped tail needs two bends in different places, so ticket 35 should let a bend act on part of the length.
- Bending needs enough triangles along the length: a plain cylinder has none between its ends. Ticket 35 already says to offer splitting the long triangles first.
