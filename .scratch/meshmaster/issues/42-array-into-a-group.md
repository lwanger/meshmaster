# 42: Array: put the copies in a group

**What to build:** An option on both arrays (grid and around an axis): "Put the copies in a new group", so the whole array can be selected, moved or hidden as one unit.

**Blocked by:** None

**Status:** done (2026-11-20; built with the leanings below: off by default and remembered, originals and copies in one group, named "<source> array")

- [x] A checkbox on the Array page, "Put the result in a new group", on by default? (leaning: off by default, remembered like other options)
- [x] The group holds the originals and the copies, named for the source ("Box array"), and can be renamed like any group
- [x] One undo step covers the copies and the group
- [x] Scripts: `group=True` (or `group="name"`) on `array` and `array_around`
- [x] The preview is unchanged

**Decided:** the group holds the original too, so the array selects as one unit. The originals leave the groups they were in, as group() does.
