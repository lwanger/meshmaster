# 19: Scripts

**What to build:** Python scripts stored in the project and run against its models. Scripts are not used to rebuild the project on load.

**Blocked by:** 10

**Status:** done (every item built; closed 2026-11-16)

- [x] A script is stored inside the project file.
- [x] Running the same script on the same project gives the same output.
- [x] A script can be saved as a standalone file.
- [x] Opening a project never runs its scripts.

Scripts run through the Project interface, so each operation a script performs is undoable. Running a script in the GUI comes later.
