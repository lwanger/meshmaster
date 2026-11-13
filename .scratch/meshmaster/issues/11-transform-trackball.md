# 11: On-screen transform trackball

**What to build:** On-screen move, rotate, and scale controls for the selection. This is separate from view navigation. GUI details will be designed in the ticket.

**Blocked by:** 07, 10

**Status:** built; waiting for a check on victus

- [x] Move, rotate, and scale work on the selection on screen (Move / Rotate / Scale buttons in the corner of the 3D view; drag a handle; one undo step per drag; tests/test_gizmo.py).
- [x] Pressing X, Y, or Z constrains the operation to that axis (hold the key while dragging; tests/test_gizmo.py).
- [x] Shift with X, Y, or Z constrains the operation to the plane perpendicular to that axis (for rotation this is the same as turning about that axis; tests/test_gizmo.py).
