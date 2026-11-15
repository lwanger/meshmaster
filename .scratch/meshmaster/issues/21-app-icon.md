# 21: App icon

**What to build:** A MeshMaster icon for the window, the taskbar, and the About box. It should read well at 16 px and at 256 px.

**Blocked by:** 03

**Status:** done, pending a look at the Windows taskbar on victus

- [x] The window and taskbar show the icon (window, application and About box; tests/test_icon.py). On Windows the app sets its own taskbar id so the icon is not replaced by Python's; that line cannot run in the development environment and needs a look on victus.
- [x] The icon is legible at 16 px (tests/test_icon.py).
- [x] The icon is included in the Windows build: meshmaster/meshmaster.ico, written by icon.write_ico(), holds 16, 24, 32, 48, 64 and 256 px.

## Open

- Design direction (for example, a teapot-like or cube-like mark, or lettering).
- File formats needed for Windows (ICO) and any other platforms.

## Decided (2026-11-15)

- Design: a letter M built from eight triangles in shades of orange, on a dark rounded tile. Chosen by Len from four drawings in the improvement plan.
- Drawn in code (meshmaster/icon.py), so there is no artwork file to keep in step; the .ico is generated from the same drawing.
