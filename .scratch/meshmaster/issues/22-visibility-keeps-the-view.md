# 22: Visibility keeps the view

**What to build:** The viewport camera changes only on initial load and on mouse view commands (pan, rotate, zoom). Showing, hiding, or selecting models does not move the camera.

**Blocked by:** 05

**Status:** ready-for-agent

- [ ] Opening a project sets the camera once, to fit the visible models.
- [ ] Hiding or showing a model leaves the camera where it is.
- [ ] Selecting or deselecting models leaves the camera where it is.
- [ ] Pan, rotate and zoom (mouse or keyboard) are the only things that move the camera after load.
- [ ] A test covers hiding every model, then showing one, and checks the camera is unchanged.

## Open

- Whether a standard view command (T, B, F, K, L, R) counts as a view command that may move the camera. It should.
