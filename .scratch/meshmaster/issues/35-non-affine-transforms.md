# 35: Non-affine transforms: bend, twist, curl, taper

**What to build:** Transforms that change a model's shape smoothly along an axis, beyond what a 4 x 4 matrix can do: bend, twist, curl and taper.

**Blocked by:** None. Best after the new window (step 3), so each gets a tool panel and on-screen handles.

**Status:** in progress (added 2026-11-15; Lendray asked for a first version of bend, taper and twist on 2026-12-22)

- [x] **Taper:** scale the cross-section along an axis, from one factor at one end to another at the other.
- [x] **Twist:** turn the cross-section about an axis, by an angle that grows along it.
- [x] **Bend:** curve the model around an axis, so a straight bar becomes an arc of a chosen angle.
- [ ] **Curl:** roll the model up along an axis, like a bend whose angle keeps growing (a spiral).
- [x] Each is one undo step, works on the selection, and has a preview while its values are changed.

## Notes

- These move each vertex by its own amount, so they cannot be shown by a matrix the way move, rotate and scale are during a drag (see geometry.py). The preview will need to move the drawn points themselves.
- A model with long, flat triangles bends badly, because only the corners move. Each transform should offer to subdivide first, splitting triangles until no edge is longer than a set length.
- Decide the pivot and the extent along the axis: the selection's bounding box by default, with the pivot choices agreed for rotate and scale (middle, origin, a picked point).

## Comments

**2026-12-22:** Lendray suggested bend, twist and taper with previews in place of a tube along a curve, to avoid a 2D sketch feature and stay usable by novices, children included. Points raised, all still being discussed (do not build yet):
- Live preview and drag handles for each.
- Bend and taper first; twist and curl later.
- A bend that can act on part of the length, so two bends make an S-curve.
- Split long triangles first without being asked, so long shapes bend smoothly.
- The case that raised it is in ticket 65 (tapering sleeves and arms).

**2026-12-22, later:** Lendray said to try it: "May take some iterations as I see how it's working." The design to build:
- One tool, **Reshape**, with Bend, Taper and Twist. Curl stays for later.
- A box shows around the selection, and the long direction is guessed. The person drags one end, with a live preview and the value beside the handle, or types an exact value. Each is one undo step.
- The end that is not dragged stays still. An option holds the middle instead.
- It acts on the whole shape. A **Just part of it** checkbox shows two sliding markers that limit it.
- Several selected models reshape together, as one.
- Triangles are added automatically, just enough for a smooth curve. Lendray is not sure about this yet and wants to try it with it in, so it is a checkbox, on to begin with, that shows the triangle count before and after.
- It can be used from scripts.
- It cannot be edited after it is finished, because projects store shapes and not steps (ADR 0001). Undo works.
- For children, either hide it or give it a simpler interface: see ticket 69.
- To check: push or pull and fillet work on exact solids, where every flat set of triangles is one face. A bent face is many small faces, so they may not work well on it.

**2026-12-22, first version built** (for Lendray to try; curl is not in it):
- Checked on a bar and a cylinder bent 60 degrees: push or pull and a fillet or chamfer on the rim still work, but on the cylinder they are slow (a fillet took 10 seconds), and a pick on a bent side takes only a narrow strip of it. Shape first, then bend.
- Sides are cut wherever they would turn more than 3 degrees (`STEP` in `reshape.py`).
- To decide after trying it: whether adding triangles stays, whether it is on to begin with, and how it should look for children (ticket 69).
- A later idea, from using the script calls on a sleeve: place a bent shape by its two ends (say where each end should go), since turning it afterward so that both ends met the rest of the model took a rotation worked out by hand.

**2026-12-22, changed after Lendray tried it** ("Reshape is very cool!"):
- [x] Bend names the axis it bends around, in **Bend toward** and as a line in the view.
- [x] A taper with the middle held still changes both ends the same way.
- [x] A taper can curve: straight, smooth, bulging out or hollow. Triangles are added for it.
- [x] A twisted flat side is divided across as well as along. Before, it had a sawtooth look.
- [x] A taper or twist of just a part blends into the rest, with no edge where it starts and stops.
- Adding triangles makes the change smooth. It does not make a shape rounder than it was: a torus with 32 sides still has them.
- Placing a bent shape by its two ends is ticket 70.
