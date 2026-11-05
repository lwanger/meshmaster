# 29: Long booleans: warning, progress and cancel

**What to build:** A boolean on large models does not freeze the window with no way out. Before starting a large boolean the user is warned that it may take a long time. While it runs, a busy indicator shows the work is in progress, and a Cancel button stops it and leaves the project unchanged.

**Blocked by:** None

**Status:** ready-for-agent (implemented; the busy dialog and Cancel still need a look on victus)

**Why:** Booleans run on the window's own thread, so the window cannot repaint and cannot respond to anything while the kernel works. Measured: union of two finger copies placed apart about 23 s; intersection of two merged finger solids more than nine minutes. The kernel cannot be interrupted from inside, and a thread cannot be killed safely, so cancelling means running the boolean in a separate process and terminating that process.

**Decisions:**
- The warning is based on size, not a predicted time: when the selected models together have more than 100,000 triangles, ask before starting ("These models have N triangles together and the operation may take a long time. Continue?").
- The progress indicator is an indeterminate Qt busy bar in a dialog with a Cancel button. No animated GIF.
- Cancel terminates the worker process. The project is not changed.
- Booleans run in a separate process with the spawn method, so Windows works the same way as Linux.

- [x] Selecting models with more than 100,000 triangles together asks before the boolean starts; No in that question starts nothing. (test_boolean_dialogs.py)
- [ ] While a boolean runs, the window shows a busy indicator with a Cancel button. (built; needs a look on victus)
- [x] Cancel stops the boolean and leaves the models and the unsaved-changes flag unchanged. (test_boolean_dialogs.py)
- [x] A finished boolean applies the same result as before (existing boolean tests pass).
- [x] Small booleans run without the question and finish as before. (test_boolean_dialogs.py)
- [ ] Checked on victus with the finger file: the busy dialog appears and Cancel works.
