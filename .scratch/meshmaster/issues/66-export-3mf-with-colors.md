# 66: Export 3MF with colors

**What to build:** Export the selected models to one 3MF file that keeps each model's color and name, so a color printer's software opens them already colored and lined up.

**Blocked by:** None.

**Status:** done (added 2026-12-22; designed with Lendray and built 2026-12-24)

**Why:** STL carries no color. The color version of Louie and a later cartoon figure both had to be exported as one STL per color, then put together and colored again in the slicer.

## Proposal
- [x] Export dialog: a 3MF choice beside STL. `project.export_3mf(path)` in scripts.
- [x] Each model becomes an object in the file with its name, in its place, with its color. Groups stay together.
- [x] The file says its unit, so it opens at the right size with no question (STL cannot say).
- [x] Opacity is left out: printers have no use for it.

## Notes
- A 3MF file is a zip with XML inside, so it can be written with Python's own library.
- To check before starting: which way of storing color the common slicers read (Bambu Studio, OrcaSlicer, PrusaSlicer, Cura). They do not all read the same parts of the format, so test with files opened in each.
- Importing 3MF is a separate question.
- `CONTEXT.md` (**Model**, **Export**) says no export carries color; change it if this is built.

## Decisions (Lendray, 2026-12-24)
- Formats: 3MF and GLB. OBJ is left out because 3MF carries color to a slicer better, and STEP because models are triangles.
- 3MF is made for Bambu Studio first, and documented in `docs/color-printing.md`. Lendray has no color printer.
- Today's Export box stays; the format picked changes the options below it. It starts on STL, then on the last choice, and says so when STL would drop colors.
- One file: each group is one object with its models as parts, and the models in no group are one more. A checkbox makes every model separate.
- A model without a color is written light gray (#D3D3D3). Left out, it would take the slicer's first filament.
- Scripts, the assistant and `--save` write both formats. GLB keeps opacity, 3MF does not.
- Opening 3MF or GLB files is left for later.

## What was checked
- Bambu Studio 2.9.2 on Windows opened a 3MF of two groups and a loose stand: 3 objects, 5 colors, right places and height, and it sliced. Not printed.
- Read in the source, not tried: OrcaSlicer takes one color per color group (so each color has its own group) and only on whole objects; PrusaSlicer 2.9.4 and Cura ignore 3MF colors.
