# 36: The app takes 10 to 15 seconds to start

**What to fix:** On victus (Windows), `uv run meshmaster` takes 10 to 15 seconds from pressing Enter to the window appearing. It should be a few seconds at most.

**Blocked by:** None.

**Status:** needs-triage (reported 2026-11-15)

- [ ] Measure first, on victus: where the time goes between Enter and the window (uv, Python start, imports, building the window, the first draw).
- [ ] Fix the largest parts, then measure again.
- [ ] Add a check that fails if importing the app or building the window gets much slower than it is after the fix.

## Notes

- Measured in the Linux test environment on 2026-11-15, warm: `python -X importtime -c "import meshmaster.app"` takes about 2.4 s. Of that, pyvistaqt and pyvista take about 1.2 s, and pyvista pulls in matplotlib, including pyplot (about 0.4 s). The boolean kernel side (meshmaster.booleans, meshmaster.shells) takes about 0.55 s. Windows is likely slower: a cold start, antivirus scanning each file Python opens, and the project folder sitting under OneDrive.
- Candidates to check, roughly in order:
  - `uv run` checks the environment against the lock file on every start. Compare with running `.venv\Scripts\meshmaster.exe` directly, or `uv run --no-sync`.
  - Antivirus and OneDrive: compare with a copy of the project outside OneDrive.
  - Imports that are not needed before the window shows: the boolean kernel (load it on first boolean), and matplotlib if pyvista can be kept from importing pyplot.
  - Building the window: VTK's OpenGL setup, and pyvista's depth-peeling check, which renders into a throwaway window (see `QtInteractor.enable_depth_peeling` in pyvistaqt).
  - Opening the project given on the command line before the window is shown.
- A quick way to see the split on victus: `uv run python -X importtime -m meshmaster 2> import.log`, plus timestamps printed at the start of `main()`, after `MainWindow(...)` and after `window.show()`.
- If the remaining time can't be cut far enough, show the window first and load the project file just after, so something appears quickly.
