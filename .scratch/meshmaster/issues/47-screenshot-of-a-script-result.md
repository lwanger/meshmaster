# 47: Show the result of a script as a picture

**What to build:** An easy way to show what a script made, for a person or an assistant.

**Status:** built 2026-12-01: `--render FILE.png` with `--view`/`--size`, the `sheet` contact-sheet view, and File > Save picture... Not built: `project.screenshot(path)` from a script, and the window's colors, sections and selection highlights in off-screen pictures.

## Ideas
- `--render FILE.png` (with `--view NAME`, `--size WxH`) on the command line, after the scripts: one command from script to picture, no code in the script.
- A "Save picture..." item in the window that saves the 3D view as it is now (same camera, colors, selection highlights), and `project.screenshot(path)` for scripts run in the window.
- Several views in one image (iso, front, top, right) as a contact sheet, so one picture checks the whole part.
- Colors, sections and wireframe as the window shows them (the off-screen render uses plain colors per model).

## Open questions
- Window screenshot versus off-screen render: the off-screen one works headless; the window one shows exactly what the person sees. Probably both.
