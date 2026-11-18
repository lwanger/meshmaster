# 43: Script buttons (macros)

**What to build:** Put a script on a button so a series of steps runs with one click, like a macro.

**Blocked by:** 31 (done). Better after 40.

**Status:** needs-triage (added 2026-11-18; "once scripts get good")

- [ ] A Scripts toolbar (or a row under the tool rail) with one button per pinned script; the button shows the script's name (or a short label) and its tooltip says what it does (the script's first comment line)
- [ ] Pin or unpin from the Script tool and from the Scripts menu
- [ ] A click runs it as one undo step, on the selection or the project as the script says; a failure shows the error and changes nothing
- [ ] Pins are kept with the project (they are about this project's scripts); maybe also a shared set in the user's settings, so a script like "Lay flat and center" is on every project
- [ ] A shortcut key per pinned script, optional
- [ ] Scripts that need the selection (they use `project.selection`) say so in a comment and the button is off when nothing is selected? Leaning: just run it and let the script report

**Questions:**
- Per project, or user-wide scripts as well? User-wide ones need a place to live (a folder of `.py` files in the settings folder is the simplest, and goes with ticket 41's `--run`).
