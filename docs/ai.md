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

## Not yet

Working on the project open in the window (watching each change, Ctrl+Z to undo) and an MCP server for chat-only clients are later phases (ticket 38).

## Example

Two real sessions: [an AI designs a bicycle](ai_example.md) (two prompts, two versions) and [an AI makes a cartoon dog from photos](ai_example_louie.md).

## Safety

Scripts run in a locked-down subset of Python (see "What a script may do" in [scripts.md](scripts.md)): no imports, no private names, no `open` or `exec`, and files only inside one folder (the current folder for `--run`, the project's folder in the window). A script an assistant writes, or one in a project you open, is checked in full before it runs and refused whole if it breaks the rules. This is a strong barrier against ordinary mistakes and casual malice, not a guarantee: still read what an assistant did, keep your own files out of the folder you point it at, and never run scripts you do not trust.
