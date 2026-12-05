# 53: Several dovetails in one split

**What to build:** Let a split with a dovetail make more than one dovetail, with the number chosen in the Split panel (default 1, so today's behavior is unchanged) and by scripts (`joints={"kind": "dovetail", "count": 2}`).

**Status:** done (added and built 2026-12-05).

## Why
A split now makes exactly one dovetail, in the middle of the cut. A part with a hole or pocket across the cut can lose most of that dovetail to the hole (for example, the AM/PM block with a 1.5 in hole drilled down across the seam). Two or more dovetails, spread along the cut, keep the pieces locked where the part is solid. Today the only workaround is a script that splits two oversized blocks and joins them back together.

## To do
- [x] `joints.py`: accept `count` (a whole number, 1 or more; default 1) for `"kind": "dovetail"`, and spread the tabs evenly across the cut, the way pegs are spread. Refuse with a plain message, naming `count` and the most that fit, when the tabs and the room around them do not fit across the cut.
- [x] Split panel (`operation_panels.py`): a "Dovetail count" field on the dovetail rows, default 1.
- [x] `project.split` docstring, `docs/scripts.md` and the script help: document `count` for the dovetail.
- [x] Tests: two dovetails add twice the tab volume and fit without overlapping; a count that does not fit is refused and changes nothing; the default of 1 matches today's result.

## Open questions
- Should the user also be able to say where each dovetail goes (offsets along the cut), so one can be moved off a hole? Count alone spreads them evenly.

## Related
Ticket 38 (assistant skill), PR 2 (automatic dovetail depth fits the piece below the cut).

## Comments

2026-12-05: Built. Dovetails are spread evenly across the cut (the cut's shorter direction); each runs the whole length. The automatic width is the cut's width / (3 x count). With one dovetail the rule for room is unchanged (width at most 2/3 of the cut); with more, each needs half a width between neighbors and beside the outer ones. Placing each dovetail at a chosen offset is still open.
