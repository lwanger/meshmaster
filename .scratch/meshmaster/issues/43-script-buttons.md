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

**Decision (2026-11-18):** the buttons live in **Preferences** and apply across projects. So a button's script cannot live only inside one project: scripts for buttons are kept as `.py` files in a folder in the user's settings folder (the same folder `--run` in ticket 41 can read by name), and Preferences lists them, with add, remove, order and a label for each button. A project's own stored scripts stay as they are, in the Scripts menu.

**Questions:**
- Can a button run a script stored in the current project, by name, too? Leaning: no; a button runs a file from the scripts folder, and Import/Export moves scripts between a project and that folder.
