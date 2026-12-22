# 61: Photos on planes, to model against

**What to build:** Put a photo on a plane as a backdrop, then move, turn and resize it, see through it, and lock it, so a model can be built to match a picture.

**Blocked by:** None.

**Status:** done (added and built 2026-12-22)

**Why:** Asked for by Lendray after building a cartoon figure from photos. Matching a model to a picture by eye, with the picture somewhere else, takes many tries.

- [x] A **Photo** tool puts a picture on a new plane behind the models, or on the selected plane. The view it is seen from is chosen by name.
- [x] The photo moves, turns and scales with the usual handles and fields, and keeps its proportions. Its middle is the plane's origin.
- [x] An opacity slider, shown live and set as one undo step.
- [x] A lock: a locked photo is not moved, and clicks in the 3D view go past it.
- [x] Resize by two points: click two points on the photo and type the real distance between them.
- [x] The photo is saved in the project file, and the panel says that anyone the project is sent to gets it. Exports leave it out. The place and time stored in a phone's photo are dropped.
- [x] Scripts: `add_photo`, `set_photo`, `resize_photo`, `remove_photo`, and `render(..., photos=, perspective=)`.

## Possible follow-ups
- A switch in the window for a view without perspective. The window always shows perspective, so a model in front of a photo looks a little larger than the photo says.
- Dropping a picture on the window, or pasting one.
- Pillow reads the pictures. It is installed with pyvista (through matplotlib), and should be listed in `pyproject.toml` at the next version change.

## Changed after Lendray tried it (2026-12-22)
- [x] No separate Photo tool: **Photo** is a checkbox in the plane tool, now called **Plane**. With a photo's plane selected, the same page shows the photo's settings; unticking takes the photo off.
- [x] Width and height have the controls Scale has: sizes, **Scale by**, and **Uniform**. Without Uniform the photo can be stretched, and a button puts the picture's own proportions back. The Scale handles still scale a photo as a whole.
- [x] Width, height, scale and turn show in the view as they are typed. Apply makes them one undo step.
