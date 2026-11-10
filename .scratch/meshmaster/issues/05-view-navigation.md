# 05: View navigation and standard views

**What to build:** Rotate, pan, and zoom the camera, and snap to standard views. This is view control only; it does not transform models.

**Blocked by:** 04

**Status:** done

- [x] Left-drag rotates the view, right-drag pans, and the scroll wheel zooms (tests/test_viewport.py).
- [x] Arrow keys turn the view; Shift with an arrow key pans; = (or +) zooms in and - zooms out (tests/test_viewport_keys.py).
- [x] A View menu snaps to top, bottom, front, back, left, and right.
- [x] Standard views are reachable by keys T, B, F, K, L, and R (tests/test_viewport.py).
