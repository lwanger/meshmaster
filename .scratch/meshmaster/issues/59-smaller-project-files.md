# 59: Smaller project files: 32-bit vertices and delta-coded triangles

**What to build:** Save each model's vertices as 32-bit floats (today 64-bit) and its triangles delta-coded (each index stored as the difference from the one before, today the plain 64-bit index), still deflated in the zip. Files get 2 to 3 times smaller, and saving gets faster.

**Status:** needs-triage (added 2026-12-09).

## Decisions so far (Lendray, 2026-12-09)
- Do: 32-bit vertices plus delta-coded triangles.
- Don't: LZMA. Most files are small, and on big ones it is far too slow to save (34 s on 7O3W).
- Don't: store repeated shapes once (a sphere plus each atom's center). The protein is a corner case.

## What the file holds today
A zip of `project.json`, one NumPy `.npz` per model (vertices float64, triangles int64), deflated, and a `.brep` text file per model that has an exact solid.

## Measurements
Sizes come from re-encoding each model's geometry; `project.json` and `.brep` entries are counted at their size today. Save time covers only compressing the geometry.

**7O3W protein** (28 models, 1,799,070 vertices, 3,558,600 triangles)

| Option | Size | Time to save |
| --- | --- | --- |
| As it is | 24.7 MB | 1.3 s |
| 32-bit vertices | 19.9 MB | 1.2 s |
| 32-bit + delta-coded triangles | 8.0 MB | 0.4 s |
| LZMA alone | 11.8 MB | 33.9 s |
| All three | 4.5 MB | 5.7 s |

**Teardrops** (2 models, 708 vertices, 1,408 triangles)

| Option | Size | Time to save |
| --- | --- | --- |
| As it is | 11 KB | under 0.01 s |
| 32-bit vertices | 9 KB | under 0.01 s |
| 32-bit + delta-coded triangles | 5 KB | under 0.01 s |
| LZMA alone | 7 KB | 0.03 s |
| All three | 4 KB | 0.01 s |

Delta coding alone, keeping 64-bit vertices, is lossless and gives about 13 MB for 7O3W: its triangles go from 12.2 MB to 0.25 MB.

## Precision
- 3D printing is unaffected: STL stores vertices as 32-bit floats already, so a print never had more precision than this.
- Largest rounding from 64 to 32 bits: 7.6e-6 mm on 7O3W (largest coordinate 146 mm), 9.8e-8 mm on teardrops (2.6 mm).
- To check: after a save and reopen, vertices that were exactly equal could differ by that much. Test booleans, the watertight check, flat-face picking, and the mesh-to-solid matching (`solids.adopt`) on reopened files. The `.brep` exact solids are text and do not change.

## Notes
- Keep older files opening: bump FILE_FORMAT (2 to 3) and read both. Saving the same project twice must still give the same bytes.
- The ~20 s before the 7O3W window could be turned is mostly drawing 3.6 M triangles; opening the file took ~5 s off screen. A smaller file will not remove most of that wait.
