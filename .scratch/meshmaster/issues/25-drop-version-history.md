# 25: Drop version numbers and history geometry from project files

**What to build:** Project files are large, and the version numbers and the saved geometry of earlier versions do little for the user. Remove them from the file format, so a project saves only its current models, groups, names and units.

**Blocked by:** None

**Status:** needs-triage

**Why:** In `endcap.meshmaster` (160 KB), the saved earlier geometry is 60% of the file and the current geometry is 40%. Undo and redo are kept in memory for the session, so they do not need the saved history.

- [ ] Saving writes the current geometry only, with no version number and no history entries.
- [ ] Undo and redo still work within a session.
- [ ] Project files that already have history still open, and their current geometry loads correctly.
- [ ] The endcap file is at least 50% smaller after it is saved again.
- [ ] The Save and Open tests cover the new format and the old one.
