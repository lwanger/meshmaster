# 66: Export 3MF with colors

**What to build:** Export the selected models to one 3MF file that keeps each model's color and name, so a color printer's software opens them already colored and lined up.

**Blocked by:** None.

**Status:** needs-triage (added 2026-12-22; a proposed idea). The spec lists 3MF as out of scope, so building this means changing that decision first.

**Why:** STL carries no color. The color version of Louie and a later cartoon figure both had to be exported as one STL per color, then put together and colored again in the slicer.

## Proposal
- [ ] Export dialog: a 3MF choice beside STL. `project.export_3mf(path)` in scripts.
- [ ] Each model becomes an object in the file with its name, in its place, with its color. Groups stay together.
- [ ] The file says its unit, so it opens at the right size with no question (STL cannot say).
- [ ] Opacity is left out: printers have no use for it.

## Notes
- A 3MF file is a zip with XML inside, so it can be written with Python's own library.
- To check before starting: which way of storing color the common slicers read (Bambu Studio, OrcaSlicer, PrusaSlicer, Cura). They do not all read the same parts of the format, so test with files opened in each.
- Importing 3MF is a separate question.
- `CONTEXT.md` (**Model**, **Export**) says no export carries color; change it if this is built.
