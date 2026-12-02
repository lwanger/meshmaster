# 48: Harden scripts against runaway and hostile code

**What to build:** Make running a script safe even when the script is hostile or just wrong, beyond the locked-down Python of ticket 38 (`meshmaster/sandbox.py`).

**Status:** in progress. Done 2026-12-01 (in-process stop-gaps): the script time limit (30 s, setting `script_time_limit`; a `settrace` watch on the script's own lines, not swallowable by `except`), and size caps for `array`, `array_around` and `add_text`. Stop button done 2026-12-01 (scripts run on a worker thread in the window with a modal Stop box; `meshmaster/background.py`). Still open: the separate process with a memory cap and Stop button, OS-level isolation, the attribute allow-list, the red-team repeat.

## Why
The sandbox stops the usual ways a script could read or write files, run programs or reach the network. It cannot stop a script from using up the machine, and an in-process list of blocked names is not a guarantee. A red-team pass (81 payloads) found no way out, two gaps (live lists, font paths; both fixed) and these open items.

## To do
- [ ] **Run scripts in a separate process** with a wall-clock limit (for example 30 s, a setting) and a memory cap, so `while True: pass` or `[0] * 10**10` or a huge `array(count=...)` cannot freeze or crash the window. The window stays responsive; a Stop button ends the run; the project is unchanged on timeout (the run is already one undo step).
- [ ] **OS-level isolation for that process**: no network and no files outside the script folder, even if the Python restrictions are escaped (Windows AppContainer or job object, Linux landlock or seccomp, macOS sandbox-exec). Check on Windows first: it is the main platform.
- [ ] **Allow-list instead of block-list for attributes** on objects a script is handed (models, meshes, numpy arrays): wrap or allow only the documented members, so a new method with a dangerous name cannot slip through.
- [x] (first part) **Resource caps inside the kernel calls**: refuse `array`/`array_around` counts, text lengths and shape sizes beyond a sane limit in scripts.
- [x] (as a time limit) **Instruction budget** as a cheaper stop-gap: a trace-based step counter that stops a script after N operations, until the separate process exists.
- [ ] **Show what an outside script wants before it runs**: for a project from someone else, say "this project has N scripts" and run none on open (already true); consider listing the calls a script makes when you first run it.
- [ ] **Repeat the red-team pass** (fresh agent, payloads grown from the last run) whenever the script API gains a call that takes a path, or an object a script can reach gains methods.
- [ ] Think about the MCP server and attach-to-window (ticket 38 later phases): a script from an assistant should pass through the same isolation, plus the "assistant connected" indicator.

## Not in scope
Stopping a person who deliberately runs their own Python outside MeshMaster: a normal `.py` that imports meshmaster is their code.
