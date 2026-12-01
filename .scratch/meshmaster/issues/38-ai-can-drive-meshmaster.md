# 38: An AI assistant can drive MeshMaster

**What to build:** An AI assistant (Claude Code, the Claude desktop app, or another agent) can open a project, make the same changes a person can (shapes, Booleans, splits, push or pull, fillets, arrays), check its work, and save. It can work on a file by itself, or on the project open in the window while the user watches and can undo.

**Blocked by:** 31 (scripts and `docs/scripts.md`: the calls an AI uses are the calls a script uses)

**Status:** phase 1 done (describe, render, skill, docs/ai.md, tested with a spiral-stair run by a fresh agent 2026-11-21); phase 2 done 2026-12-01 (live sessions: `meshmaster session ...`, headless `serve` and attach to the window, Tools > Let an assistant connect); MCP server done 2026-12-01 (`meshmaster-mcp`, optional `mcp` extra)

## MCP server or skill?

They answer different questions, and both stand on the same foundation, so the plan is layered.

**A skill** is instructions (a SKILL.md, with examples) that teach an agent how to use MeshMaster through what it already has: a shell and Python. The agent writes a script against `Project`, runs it with `uv run python`, and checks the result.
- For: nearly free to make once ticket 31 exists. Uses the whole Python API with no tool list to keep in step. Works today wherever the agent has a shell and the package (Claude Code, a desktop session with a linked computer).
- Against: works on files, not on the open window, so the user does not see the change happen. Needs a shell, so it does not work in a plain chat.

**An MCP server** gives the agent tools it calls directly. It can also reach the running window, so changes appear live and Ctrl+Z undoes them.
- For: works in clients without a shell (the Claude desktop chat). Tool inputs are checked. Can drive the live window.
- Against: a server to build, ship and keep in step with the API. Many small tools (one per operation) fill the agent's context and drift from the API.

**Decision (proposed):** both, in this order, sharing one foundation:
1. **Foundation (needs ticket 31):** `Project` is the stable public API, documented in `docs/scripts.md`. Add a headless picture: `meshmaster.render(project, view="iso", path=...)` writes a PNG off screen, so an agent can see what it made, not only read numbers. Add `project.describe()`: models, bounds, volume, closed or not, units, as plain data.
2. **Skill first:** `skills/meshmaster/SKILL.md` in the repo. How to open, change, check (volume, closed, a rendered picture) and save; units; what the kernel refuses and why; a worked example (the spiral stair). Small, and it tests the foundation.
3. **MCP server second:** `meshmaster-mcp`, local only (stdio), built with the Python MCP SDK. A few coarse tools instead of one per operation:
   - `open(path)` / `new()` / `save(path)`
   - `describe()`: the project as data
   - `run(code)`: Python against `project`, one undo step; errors come back as text
   - `render(view, models=None)`: a picture of the project
   - `attach()`: work on the project open in the window instead of a file (the user sees each change; one Ctrl+Z undoes one `run`)

   The vocabulary stays the Python API and `docs/scripts.md`, so the skill and the server teach the same calls.

## Safety
- `run` executes Python with the user's rights. That is acceptable for a local stdio server the user installs themselves; it is never exposed on a network port.
- Attaching to the window is off by default, turned on from the menu each session. It listens on localhost only, with a token, and the window shows when an assistant is connected.
- Opening a project never runs its scripts (as in ticket 31).

## To build
- [ ] `render()` off screen, and `Project.describe()`, with tests
- [ ] `skills/meshmaster/SKILL.md` with a worked example; check it by having an agent build the spiral stair from a one-line request
- [x] `meshmaster-mcp` (stdio) with open, new, save, describe, run, render; tests through the MCP client library. Now thin: it can forward to the session socket (`meshmaster/session.py`), which already has all these ops.
- [x] Attach to the running window: menu toggle, localhost socket with a token, "assistant connected" in the status bar, each `run` one undo step (done as `meshmaster/session.py`, `session_cli.py`, `assistant.py`; headless `session serve` keeps a project open with no window)
- [ ] `docs/ai.md`: setting up the skill and the server in Claude Code and the Claude desktop app

## Decisions (2026-11-18)
- First version works on files, not the live window. Attaching to the open window and the MCP server are later phases.
- First client is Claude Code on victus (it has a shell and the package). The Claude desktop chat can wait.
- So the first build is the skill plus the foundation (`render`, `describe`); the MCP server follows only if the skill proves too limited.

## Scenarios to think through before building
- Create a model from a description ("a 40 x 20 x 20 mm box with a 10 mm hole through it, rounded corners") and save it as a project or STL.
- Modify a model in an existing project ("make the walls 1 mm thicker", "split it in half with pegs"): open, change, save under a new name so the original is kept.
- Check and repair ("is this closed? fix it"): describe, repair, report.
- How the user reviews the result: the rendered picture; the saved project opened in the desktop app to look at the real model; a short list of what changed.
- When the shaping kernel refuses an operation (a fillet too big, a push through the whole model, joints on a cut that is too small), MeshMaster changes nothing and gives a plain-text reason. The agent's rule, which goes in the skill:
  - Read the reason and try up to 3 different ways (a smaller value, another order of steps, a different method). Not the same call again.
  - If none works, stop. Leave the project as it was before the failed step (or save nothing), and report what was asked, what was tried, and each reason given.
  - Suggest a changed request that might work ("a 0.5 mm fillet instead of 1 mm", "fewer pegs"), for the user to approve and resubmit.
  - Report any difference from the request, even on success ("used 0.5 mm because 1 mm was refused").
- Whether the agent edits the user's file in place or always writes a copy (leaning: always a copy).

## Phase 2 notes (2026-12-01)
- One request/reply protocol (JSON lines on 127.0.0.1, token in a 0600 file in the `sessions` folder beside the settings) serves both a window (`assistant.py`, requests handed to the interface thread) and a headless host (`session serve`). An MCP server can speak the same protocol.
- `run` and `eval` use the script sandbox, so a session is no more dangerous than a script. `open`/`new` refuse unsaved changes unless `force`.
- Known gaps: a long `run` blocks the window (same as a script; ticket 48 would move scripts to a process); no Stop button; one assistant at a time is assumed (requests are serialized, not owned); the token file is readable by any process of the same user.
