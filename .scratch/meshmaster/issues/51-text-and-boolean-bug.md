# 51: Text and Boolean: a bug seen while testing text (details to confirm)

**What to build:** Fix a bug where a Boolean with text goes wrong. It was noted during the text work (ticket 39) and kept for later.

**Status:** needs-triage (added 2026-12-01). The original reproduction was not written down, so the exact symptom is unknown; the owner is asked to supply the project or script that shows it.

## To do
- [ ] Get a reproduction (a script or a `.meshmaster` file) and write down what happens and what should happen.
- [ ] Write a test that fails for it, then fix it.

## Known related limits (from ticket 39)
The kernel cannot mesh some glyphs (the script font's `%`, fonts with overlapping contours such as Work Sans `g`); a bad glyph gives a clear error. Text join and cut use exact solids (commit 32008c3).
