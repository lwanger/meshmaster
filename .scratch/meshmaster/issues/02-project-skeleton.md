# 02: Project skeleton

**What to build:** Create an empty project, save it with notes and an integer version, and reopen it.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] Creating a new project gives an empty project with version 1.
- [ ] Each save increases the version by one.
- [ ] A note entered at save time is stored with that version.
- [ ] Each save records the version number, the save date, and the note.
- [ ] Each save has a "keep previous geometry" option, checked by default. When checked, every earlier version keeps its geometry.
- [ ] When unchecked, the save drops the geometry of earlier versions and keeps only the current geometry. Their version numbers, dates, and notes remain.
- [ ] Listing the history returns every version with its note, date, and whether its geometry is kept.
- [ ] Reopening a saved project restores its notes, version, history, and contents.
- [ ] The project reports the projected size of a save, given whether previous geometry is kept.
- [ ] Preferences are stored, with defaults: save-size warning at 25 MB, keep previous geometry on, default unit centimeter, default export format binary, and the default mouse and keyboard mapping.
- [ ] Changing a preference does not change an existing project.
