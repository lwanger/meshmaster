# 55: Fillet fails on the rim of a round hole

**What to build:** Make `project.fillet` work on the rim of a round hole where it meets a flat face, or refuse with a message that says why and what to do instead.

**Status:** needs-triage (added 2026-12-05).

## How to reproduce
```python
project.set_unit("millimeter")
block = project.add_shape("box", size=(40, 30, 30), name="block")
project.select_all_edges(block)
project.chamfer(1.0)
drill = project.add_shape("cylinder", diameter=19.05, height=21, segments=96)
project.rotate("y", 90)
project.move_to(x=-10.5, y=0, z=15, on=drill)
project.select([block, drill])
part = project.boolean("difference")
project.select_edges_of_face(part, "left")   # 4 outer edges + 96 rim edges; keep the 96 rim edges
project.fillet(0.3)
```

## What happens
- The hole is a 96-sided polygon, so its rim is 96 straight edges of about 0.62 mm each.
- At 1 mm, the fillet is refused with "largest possible ... 0.623". That limit comes from the short edges, not from the hole.
- At 0.6, 0.5, 0.4, 0.3, 0.2 and 0.1 mm, it fails every time on the same edge, from (-20, -5.80, 22.56) to (-20, -5.29, 22.92), with "fillet face creation error". So the size isn't the cause.
- A 0.3 mm `chamfer` on the same 96 edges works.

## To do
- [ ] Reproduce in a test. Find out why that one edge fails: a near-tangent face, or a sliver left by the boolean or the 1 mm chamfer on the outer edges.
- [ ] Consider cutting holes as true cylinders in the exact solid, not as a faceted polygon. A round rim would then be one edge, and a fillet would not be limited by the facet length.
- [ ] If it still cannot be done, say so plainly ("this edge cannot be rounded; try a chamfer") instead of "fillet face creation error".

## Related
The test block from the AM/PM thread, 2026-12-05 (`box_with_hole`).
