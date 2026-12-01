# Using an AI assistant with MeshMaster

An assistant with a shell (Claude Code, or the Claude desktop app linked to your computer) can build and change models by writing a script, running it, and looking at the result.

## Set up (Claude Code)

1. Install MeshMaster in an environment the assistant can reach, so `meshmaster` runs from its shell.
2. Give it the skill: copy `skills/meshmaster/` from the repository into `~/.claude/skills/` (or your project's `.claude/skills/`). The skill teaches the loop, the rules and what to do when MeshMaster refuses an operation.
3. Ask: "Make a 40 x 20 x 20 mm box with a 10 mm hole through it and save it as part.stl."

## What it does

- Writes a script against `project` (the calls are in [scripts.md](scripts.md)), runs `meshmaster --run work.py --save result.meshmaster --quit` (`--save` can be repeated for several files).
- Reads `project.describe()` (sizes, volume, closed or not) and looks at a picture from `project.render(...)`.
- Saves a new file; your original is never overwritten.
- If an operation is refused it tries up to three different ways, then stops and reports what it tried and suggests a change.

## Looking at the result

Open the saved `.meshmaster` file in MeshMaster. Or ask the assistant to show you the rendered picture.

## Keeping a session open

Running a whole script for every change works, but a long job goes better step by step: change something, look, adjust. A session keeps one project open between commands.

```
meshmaster session serve &                       # a project held open, no window (add a .meshmaster file to start from it)
meshmaster session run -c 'project.add_shape("box", name="base")'
meshmaster session render look.png --view iso    # then look at the picture
meshmaster session run -c 'project.find("base")'
meshmaster session undo                          # a whole run is one step
meshmaster session save part.meshmaster          # or part.stl
meshmaster session stop
```

`run` takes a script file (`meshmaster session run work.py`), `-c` code, or `-` for standard input. The other commands are `eval` (one line; its value is printed and variables stay between lines), `describe` (the project as JSON), `render`, `open`, `new`, `save`, `undo`, `redo`, `list` and `stop`. A failed `run` changes nothing and prints the line and the reason on stderr (exit 1). `open` and `new` refuse to throw away unsaved changes unless you add `--force`.

Code sent with `run` and `eval` goes through the same locked-down Python as any script (see Safety below).

## Working in the window you have open

In MeshMaster choose Tools > Let an assistant connect (or start with `meshmaster --assistant`). The status bar shows "Assistant ready". An assistant running the same `meshmaster session ...` commands now works on the project open in the window: you watch each change appear, and Ctrl+Z takes back one `run` at a time. It is off every time MeshMaster starts, and the window shows "Assistant connected" while one is using it. Turn the menu item off to disconnect.

If both a window and a headless session are running, choose one with `--session window` or `--session headless` (or a name given with `serve --name`).

How it is kept safe: the session listens only on this computer (127.0.0.1, never the network), every request needs a random token stored in a file only you can read (in the `sessions` folder next to your MeshMaster settings), and a `run` is checked like any script. The assistant works with your own rights, so only turn it on for an assistant you trust, and save before you let it loose.

## Not yet

An MCP server for chat-only clients (no shell), and asking for changes from a box inside MeshMaster itself, are later phases (tickets 38 and 49).

## Example

Two real sessions: [an AI designs a bicycle](ai_example.md) (two prompts, two versions) and [an AI makes a cartoon dog from photos](ai_example_louie.md).

## Safety

Scripts run in a locked-down subset of Python (see "What a script may do" in [scripts.md](scripts.md)): no imports, no private names, no `open` or `exec`, and files only inside one folder (the current folder for `--run`, the project's folder in the window). A script an assistant writes, or one in a project you open, is checked in full before it runs and refused whole if it breaks the rules. This is a strong barrier against ordinary mistakes and casual malice, not a guarantee: still read what an assistant did, keep your own files out of the folder you point it at, and never run scripts you do not trust.
