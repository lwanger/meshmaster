# 42: Array: put the copies in a group

**What to build:** An option on both arrays (grid and around an axis): "Put the copies in a new group", so the whole array can be selected, moved or hidden as one unit.

**Blocked by:** None

**Status:** needs-triage (added 2026-11-18)

- [ ] A checkbox on the Array page, "Put the result in a new group", on by default? (leaning: off by default, remembered like other options)
- [ ] The group holds the originals and the copies, named for the source ("Box array"), and can be renamed like any group
- [ ] One undo step covers the copies and the group
- [ ] Scripts: `group=True` (or `group="name"`) on `array` and `array_around`
- [ ] The preview is unchanged

**Questions:**
- Should the group hold the original too, or only the copies? Leaning: the original too, so the array selects as one unit.
