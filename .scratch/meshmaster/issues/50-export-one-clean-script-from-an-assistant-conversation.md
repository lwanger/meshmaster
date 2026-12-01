# 50: Export one clean script from an assistant conversation

**What to build:** "Export script" from the Assistant panel should give the script that builds the *final* project once, not the history of getting there. Today it lists every successful step in order, so a conversation that builds a block, then deletes it and rebuilds it with corrections (the AM/PM block: "make the hole 1.5 inch and halfway through, move it, bigger serif text") exports both builds, with the first one thrown away by `project.delete`.

**Status:** not started (found 2026-12-01 from ampm3.py).

**Blocked by:** nothing.

## Ideas, cheapest first
1. **Cut at a rebuild.** When a later step deletes everything the earlier steps made (for example `project.delete` of all models), drop the earlier steps. Easy, but only catches the delete-and-rebuild pattern and is fragile to other ways of starting over.
2. **Replay and compare.** Run the steps on a scratch project after each one and keep only the steps whose result still exists at the end. Needs a way to tell which models each step made; more reliable than text matching, more work.
3. **Ask the assistant to write it.** A "Clean script" choice that sends one more request: "write one script that builds the current project from scratch, using the final values", then exports that (the real project can be described to it). Cheapest to build and handles any history, but costs a request and the result should be checked by running it on a new project and comparing with the open one.
4. **Make it do the right thing the first time.** Tell the assistant, when a request changes what it built, to edit the existing model rather than delete and rebuild. That helps the project but not the script, which then holds a different kind of step (resize, move).

Option 3 plus the check is probably the best fit; option 1 is a quick win.

## Done when
Exporting the AM/PM conversation gives one script that, run on an empty project, builds the final block (1.5 inch hole, halfway through, one third from the left, larger serif text) with no first version and no deletes.
