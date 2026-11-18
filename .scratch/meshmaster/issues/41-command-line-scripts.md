# 41: Run a script from the command line

**What to build:** Run a script without opening it in the window first: either shown in the window, or headless (no window) with the result saved. Also gives AI assistants and batch jobs a way to run MeshMaster (ticket 38).

**Blocked by:** 31 (done). Better after 40 (names and returns make scripts easier to write without the window).

**Status:** needs-triage (added 2026-11-18)

## Why scripts have no header

A script stored in a project, and the files in `examples/scripts`, are not complete Python programs: they are just the calls, and MeshMaster gives them `project`. Running `python spiral_stair.py` fails (`project` is not defined). The exported file (Scripts > Export script) has a header, but it should not be needed: the command line should run a plain script.

## Proposed options

```
meshmaster model.meshmaster --run steps.py        # open the project, run the script, show it in the window
meshmaster --run steps.py                         # a new empty project, run the script, show it
meshmaster model.meshmaster --run steps.py --save out.meshmaster --quit
                                                  # headless: no window; run, save, exit
meshmaster --run steps.py --save out.stl --quit   # the result as an STL (all models, one file)
```

- `--run FILE` can be given more than once (run in order, each one undo step).
- `--save FILE` writes `.meshmaster` or `.stl` by its extension. Without `--quit` the window opens on the result and the project is already saved.
- `--quit` means headless: no window, no OpenGL, so it works on a server or in CI. Exit code 0 on success; on a failed script nothing is saved, the reason goes to standard error with the line number, and the exit code is 1.
- With a window, a failing script shows its error in the Script tool (opened on the script, cursor on the failing line) and leaves the project as it was.
- `--run` scripts are run by MeshMaster, so they get `project` like the stored ones. No header needed, and the same file works in the window, from the command line and as a stored script.
- Also `python -m meshmaster ...` and `uv run meshmaster ...`.

## To build
- [ ] `--run`, `--save`, `--quit` in `__main__` (headless path never imports the viewport)
- [ ] Error report with the line, exit codes
- [ ] The examples' comments say how to run them from the command line
- [ ] `docs/scripts.md` section on the command line
- [ ] Tests (headless run in a subprocess; window run through `create_window`)

## Questions
- Should `--run` also work for a script stored inside the project (`--run-stored NAME`)? Leaning yes, small.
