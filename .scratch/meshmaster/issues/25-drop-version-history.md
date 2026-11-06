# 25: Drop version numbers and history geometry from project files

**What to build:** Project files are large, and the version numbers and the saved geometry of earlier versions do little for the user. Remove them from the file format, so a project saves only its current models, groups, names and units.

**Blocked by:** None

**Status:** done

**Why:** In `endcap.meshmaster` (160 KB), the saved earlier geometry is 60% of the file and the current geometry is 40%. Undo and redo are kept in memory for the session, so they do not need the saved history.

- [x] Saving writes the current geometry only, with no version number and no history entries. Undo and redo are in memory, as before.
- [x] Undo and redo still work within a session (existing undo tests pass).
- [x] Not a goal: older files with history are not specially supported. Decided by the user, to keep the code simple. Their current geometry happens to still load, because the format keeps the same current-models key.
- [x] At least 50% smaller after it is saved again. Measured on the repaired chindex_finger file: 59.2 MB before, 19.6 MB after (67% smaller). The endcap file itself was not re-measured.
- [x] The Save and Open tests cover the new format (tests/test_project_skeleton.py). The old history tests were removed with the feature (tests/test_geometry_saving.py).

**Also removed:** the `keep_previous_geometry` preference, the save note, the projected save size, and `version_geometry`.
