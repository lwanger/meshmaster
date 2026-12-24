# 69: A simple mode for kids and beginners

**What to build:** A small series of simpler versions of the window (UI presets) for young and novice users, chosen with a command line option. The point is to simplify MeshMaster by hiding its more advanced functionality, so a child or a beginner can use it. How much is hidden depends on the mode: the simplest hides the most, and each step up brings more back.

**Blocked by:** None. More useful once tickets 64 (stick on), 67 (mirror while I work) and 68 (starter shapes) are built.

**Status:** needs-triage (added 2026-12-22, extended 2026-12-24; a proposed idea, to discuss further, not to start yet)

- [ ] A command line option that starts MeshMaster in a chosen preset.
- [ ] More than one preset, from simplest to full. With no option, the full window opens as it does today.
- [ ] Each preset has its own list of what it hides. That covers any advanced functionality, not only tools: menu items, options and fields inside a tool's panel, and settings too.
- [ ] A preset leaves what it hides out everywhere it appears: the rail, the menus, the toolbar, the right-click menu, the keyboard shortcuts and Find a command.
- [ ] A switch between the simple mode and the full window.
- [ ] The simple tools: drag handles, a live preview, plain names, and the numbers tucked away.
- [ ] A project made in the full window still opens and shows correctly in a preset, and saving it there loses nothing.

## Decided
- **2026-12-24:** Lendray asked for a command line option and a series of presets for novice and young users, not only one simple mode.
- **2026-12-24:** The aim is to simplify by hiding advanced functionality in general, and what is hidden depends on the mode. Reshape (ticket 35) is just one example of it, not the feature this ticket is about.

## A starting point (proposed, not decided)

```
meshmaster --ui kids
meshmaster --ui beginner model.meshmaster
meshmaster --ui full          # the same as no option
```

| Preset | Tools shown | Advanced functionality hidden |
| --- | --- | --- |
| `kids` | Select, Move, Rotate, Scale, Add shape, Add text, color, undo and redo | Everything else, including scripts, planes, joining and cutting, wireframe and section views, and most number fields |
| `beginner` | The `kids` tools, plus Plane, Boolean (with plainer names), Mirror, Array, Push or pull, Split, Measure | Reshape, Split a face, Chamfer or fillet, Reduce, scripts, picking single triangles |
| `full` | Everything | Nothing |

The option would sit beside the existing ones (`--demo`, `--run` and the rest, ticket 41). A desktop shortcut with the option in it would let a child start in the right preset without typing.

## To discuss
- **Before any building, grill this idea extensively with Lendray** (asked for 2026-12-24): they have a lot of ideas to try, not yet written here. The presets above are only a starting point for that talk.
- The names of the presets, how many there are, and what each one shows and hides. Go through the whole window for this, not only the tool rail.
- Whether the switch in the window is open to everyone, or a preset chosen on the command line stays until MeshMaster is restarted, so a child does not leave it by accident.
- Whether MeshMaster remembers the last preset, or only follows the command line.
- Whether the assistant is shown in the simpler presets.
- How a tutorial mode (ticket 72) fits each preset: beginners would gain the most from it.
