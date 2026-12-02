# 31: Scripts: save in the project, export as .py, run standalone, document

**What to build:** A script is a Python file that makes a series of changes to a project. Scripts are kept in the project file, can be exported as standalone `.py` files, and run with `python script1.py`. Scripts are documented, with every call a script can make.

**Blocked by:** None

**Status:** phase 1 built (2026-11-18) and validated by the owner (2026-12-01)

**Decisions (from discussion):**
- Scripts are stored in the project file (ticket 24 is decided: keep scripts, with export).
- Export writes a standalone `.py` file. A standalone script starts with a short header that opens the project, then runs the same calls. Scripts inside the window are given `project` already, so they don't need the header.
- Running a standalone script needs no extra command. `python script1.py` works in an environment where `meshmaster` is installed (`uv run python script1.py` from the project folder).
- Running a script in the window is one undo step: one Ctrl+Z undoes everything the script did. There is no undo from the command line.
- Recording GUI steps into a script is a later phase, and records only steps that change the models. Collapsing groups, wireframe display and rotating the view are not recorded.
- Editing a script inside the window is optional and left for later.

**Phase 1 (this ticket):**
- [x] A Scripts menu with: Run script (runs a script stored in the project, by name), Import script (.py into the project), Export script (writes a standalone .py file).
- [x] A running script in the window is one undo step.
- [x] An exported script runs with `python script1.py` and produces the same models as running it in the window.
- [x] `docs/scripts.md` lists how to write, save, run and export a script, and every call a script can make, with its arguments.
- [x] A test checks that every call named in `docs/scripts.md` exists on `Project`.
- [x] Opening a project still never runs its scripts.

**Phase 2 (later):**
- [ ] Record: model-changing GUI steps are written into a script as they happen.

**Phase 3 (optional, later):**
- [ ] Edit a stored script inside the window.
