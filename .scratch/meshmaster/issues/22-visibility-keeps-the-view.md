# 22: Visibility keeps the view

**What to build:** The viewport camera changes only on initial load and on mouse view commands (pan, rotate, zoom). Showing, hiding, or selecting models does not move the camera.

**Blocked by:** 05

**Status:** resolved

- [x] Opening a project sets the camera once, to fit the visible models.
- [x] Hiding or showing a model leaves the camera where it is.
- [x] Selecting or deselecting models leaves the camera where it is.
- [x] Pan, rotate and zoom (mouse or keyboard) are the only things that move the camera after load.
- [x] A test covers hiding every model, then showing one, and checks the camera is unchanged.

## Open

- Decided: a standard view command (T, B, F, K, L, R) may turn the camera, but keeps the current pan and zoom (focus point and distance).
