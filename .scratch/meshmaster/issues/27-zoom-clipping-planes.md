# 27: Models disappear when zooming in or out

**What to build:** Models stay visible while zooming with the scroll wheel. The clipping planes follow the camera, so nothing is cut away at any zoom level.

**Blocked by:** None

**Status:** needs-triage

**Cause (confirmed):** `zoom_by` moves the camera closer or further away, but the clipping range is set once and never updated. In a test, after 12 wheel steps in, the camera was 0.005 from the focus point while the clipping range stayed at 13.7 to 31.1. Anything nearer than 13.7 is cut away, and zooming out past 31.1 cuts the far side the same way. The model comes back after a click because the window redraws and resets the range.

- [ ] Zooming in does not make a model disappear.
- [ ] Zooming out far enough does not make a model disappear.
- [ ] Pan and standard views also keep the models visible.
- [ ] A test zooms in and out and checks that every visible model is between the near and far planes.
