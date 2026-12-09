# 59: Smaller project files for big meshes

**What to build:** Make .meshmaster files of big meshes much smaller without slowing saving and opening.

**Status:** needs-triage (added 2026-12-09).

## What the file holds today
A zip of `project.json` plus one NumPy `.npz` per model (binary, deflated): vertices as float64, triangles as int64. The 7O3W protein (28 models, 1.8 M vertices, 3.56 M triangles) is 128.6 MB raw and 24.8 MB in the zip: 12.5 MB of vertices and 12.2 MB of triangles.

## Measured on 7O3W
| Change | Size | Lossless? |
| --- | --- | --- |
| Today | 24.8 MB | yes |
| Triangles delta-coded (each index minus the one before), then deflated | ~12.8 MB (triangles 12.2 MB to 0.25 MB) | yes |
| Plus float32 vertices | ~8.0 MB (0.4 s to compress) | no: ~7 significant digits |
| Plus LZMA instead of deflate | ~4.5 MB (6 s to compress) | as above |
| Repeated shapes stored once (a sphere, plus each atom's center) | ~0.1 MB | yes, but a new kind of model |

## Notes
- Delta-coded triangles are the cheap win: lossless, fast, and they halve this file. Most meshes list their triangles in order, so other projects should gain too.
- float32 vertices: check what the exact solids, booleans and watertight checks need before giving up float64.
- Keep older files opening: bump FILE_FORMAT and read both.
- The ~20 s before the 7O3W window responded is mostly drawing 3.6 M triangles, not reading the file (opening took ~5 s off screen), so a smaller file alone won't fix that.
