# 30: Model list as a tree; booleans keep the display style

**What to build:**
1. The model list shows groups as expandable rows. A collapsed group hides its members, so a long list stays readable.
2. A boolean result is shown as wireframe when every model in the boolean was wireframe, and shaded otherwise (shaded, or mixed).

**Blocked by:** None

**Status:** ready-for-agent (implemented; fold buttons still need a look on victus)

**Why:** Testing with two large arrays, each in its own group, made the list hard to scan. A union done while the view was wireframe came back shaded, because a new model starts shaded.

**Decisions:**
- Collapsed state is a window setting keyed by group name, so it survives undo and redo. It is not saved in the project file.
- Only one level of groups exists today, so the tree is one level deep.

- [x] Each group row has a fold button. Collapsing it hides its members in the list; expanding shows them again.
- [x] Collapsing a group does not change its members' selection, visibility or wireframe state.
- [x] A union of wireframe models gives a wireframe result.
- [x] A union of shaded or mixed models gives a shaded result.
- [ ] Checked on victus: the fold buttons look right beside the group names.
