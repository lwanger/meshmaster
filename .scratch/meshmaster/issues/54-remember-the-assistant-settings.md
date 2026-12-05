# 54: Remember the assistant on/off settings between runs

**What to build:** Keep **Tools > Let an assistant connect** and **Tools > Ask an assistant...** the way the person left them, so they don't have to turn them on again every time MeshMaster starts. Alternatively, or as well, add a setting for each in **Edit > Preferences > Assistant**.

**Status:** needs-triage (added 2026-12-05).

## Why
Both are checked menu items that start unchecked on every run. Someone who always works with an assistant has to turn them on each time.

- **Let an assistant connect** (`app.py`, `assistant_action`): starts the local connection an outside agent uses (`assistant.py`). It is off by default for safety, since it lets a program on this computer change the open project.
- **Ask an assistant...** (`app.py`, `ask_assistant_action`, the toggle of the Assistant dock): shows the Assistant panel.

## To do
- [ ] `settings.py`: add `assistant_connect_on_start: bool = False` and `assistant_panel_open: bool = False`, or one per item under whatever names fit.
- [ ] `app.py`: apply them at start-up, and save the new state when the person toggles either item, the way `single_triangle_picking` is handled.
- [ ] Preferences > Assistant: a checkbox for each ("Let an assistant connect when MeshMaster starts", "Open the Assistant panel when MeshMaster starts").
- [ ] Tests: each setting is applied at start-up and saved on toggle, and both default to off.

## Open questions
- Should the program remember the last state automatically, or only follow an explicit Preferences setting? Remembering automatically is more convenient. An explicit setting is clearer about the security tradeoff of turning on the connection at start-up.
- Should turning on **Let an assistant connect** at start-up show a notice in the status bar, so it is never on without the person knowing?
- Should the **Show details** checkbox in the Assistant panel be remembered too?

## Related
Ticket 38 (AI can drive MeshMaster), ticket 49 (prompt box in the app).
