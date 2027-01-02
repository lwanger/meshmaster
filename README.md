# MeshMaster

MeshMaster is a 3D modeling tool for working with mesh files. It is a desktop application to make, combine, 
measure and clean up 3D models, then export them as STL files for printing or other tools, or in color as 
3MF (to print) and GLB (for Blender or to view).

![The MeshMaster window with a colorful cartoon figure: the list of its parts on the left, the model in the middle, and the settings of the current tool on the right](docs/images/window-phoebe.png)

MeshMaster can also be driven by AI. either design a new part from text prompts or use it to make modifications to existing models. See the examples or try typing what you want ("add four wheels to the hollow box to make it a minecart") into the Assistant panel. Meshmaster can also be used by external AI harnesses such as Claude and
OpenAI. See [Working with AI](#working-with-ai).

Meshmaster can also be driven from Python scripts. And scripts can be imported to run within the Meshmaster 
application.

> **Security warning:** scripts are Python that runs on your computer, and so is whatever an AI writes for you. MeshMaster
> restricts what scripts can do, but the restrictions are **not bulletproof**. Read [Security](#security) before running
> a script you did not write or opening a project from someone you do not trust.

The source code for this project can be found at: https://github.com/lwanger/meshmaster

Let me know what you think of this project by leaving comments in the Github project's discussion area (https://github.com/lwanger/meshmaster/discussions).

Note: Claude code was used extensively for coding the project.

## What it does

- **Shapes and planes.** Add boxes, spheres, cylinders, cones and pyramids, or cutting planes across X, Y and Z or
  parallel to a face.
- **Planes** Add plane for operations such as slicing and mirroring models. Photo decals can also be added to
planes as visual references while modeling
- **Editing.** Move, rotate and scale models by dragging handles or typing exact values.
- **Combining.** Boolean union, difference and intersection of models; split models with a plane; mirror across a plane; make arrays of copies, linear or around an axis.
- **Modify Models** Push or pull faces, chamfer or fillet edges, and split a face along two points.
- **Reshaping.** Bend, taper or twist models by dragging an end, with a live preview. Several models bend together as one.
- **Decrease.** Fill the creases where shapes meet, so they flow into each other like clay. One slider goes from just
  touching to melted together.
- **Colors.** Give each model its own color and opacity, and export them for color printing (3MF) or for viewing (GLB).
  See [printing in color](docs/color-printing.md).
- **Turning pictures.** Save an animated GIF of the model turning. Choose the axis, angle, speed, size and background
  while a preview plays.
- **Text.** Add lettering to a face, raised or cut in, in one of the bundled fonts or any font file.
- **Groups.** Group models, move them together, and ungroup them.
- **Measuring.** Measure the distance between two faces or planes, and check whether a model is watertight.
- **Reducing** Cut a mesh down to fewer triangles for lighter files (decimate polygon count).
- **Scripts.** Write Python that makes the same changes the window does. See [Scripting](#scripting) below.
- **AI assistant.** Ask for changes in plain words in a panel in the window. Draw on the view to show what you mean
  (**Mark up**), and attach photos of what to model. Or drive a project from Claude Code, or connect a
  chat app through an MCP server. See [Working with AI](#working-with-ai).
- **Units.** Each project has a unit (millimeter, centimeter or inch).

Click a picture to see it full size:

<table>
  <tr>
    <td align="center" width="33%"><a href="docs/images/shapes.png"><img src="docs/images/shapes.png" alt="A sphere, a cone, a box, a cylinder and a pyramid" width="260"></a><br><b>Shapes</b></td>
    <td align="center" width="33%"><a href="docs/images/photo.png"><img src="docs/images/photo.png" alt="A cartoon dog in front of a photo of the real dog" width="260"></a><br><b>Photo planes</b></td>
    <td align="center" width="33%"><a href="docs/images/move.png"><img src="docs/images/move.png" alt="Moving a cone with the drag handles" width="260"></a><br><b>Editing</b></td>
  </tr>
  <tr>
    <td align="center" width="33%"><a href="docs/images/boolean.png"><img src="docs/images/boolean.png" alt="A ball subtracted from a cube" width="260"></a><br><b>Combining</b></td>
    <td align="center" width="33%"><a href="docs/images/array.png"><img src="docs/images/array.png" alt="A preview of ten spikes around a plate" width="260"></a><br><b>Arrays</b></td>
    <td align="center" width="33%"><a href="docs/images/fillet.png"><img src="docs/images/fillet.png" alt="Choosing edges of a bracket to round" width="260"></a><br><b>Modify models</b></td>
  </tr>
  <tr>
    <td align="center" width="33%"><a href="docs/images/reshape-before-after.png"><img src="docs/images/reshape-before-after.png" alt="The same striped post twice: straight, and bent by 90 degrees" width="260"></a><br><b>Reshaping</b></td>
    <td align="center" width="33%"><a href="docs/images/text.png"><img src="docs/images/text.png" alt="A sign with raised letters" width="260"></a><br><b>Text</b></td>
    <td align="center" width="33%"><a href="docs/images/measure.png"><img src="docs/images/measure.png" alt="The distance between two posts" width="260"></a><br><b>Measuring</b></td>
  </tr>
  <tr>
    <td align="center" width="33%"><a href="docs/images/reduce.png"><img src="docs/images/reduce.png" alt="A preview of a dog model with fewer triangles" width="260"></a><br><b>Reducing</b></td>
    <td align="center" width="33%"><a href="docs/images/script.png"><img src="docs/images/script.png" alt="A script that makes a spiral stair" width="260"></a><br><b>Scripts</b></td>
    <td align="center" width="33%"><a href="docs/images/assistant.png"><img src="docs/images/assistant.png" alt="A request typed in the Assistant panel" width="260"></a><br><b>AI assistant</b></td>
  </tr>
  <tr>
    <td align="center" width="33%"><a href="docs/images/decrease.png"><img src="docs/images/decrease.png" alt="The same figure twice: with creases between its parts, and melted together" width="260"></a><br><b>Decrease</b></td>
    <td align="center" width="33%"><a href="docs/images/colors.png"><img src="docs/images/colors.png" alt="Choosing a color for a dog's collar" width="260"></a><br><b>Colors</b></td>
    <td align="center" width="33%"><a href="docs/images/export.png"><img src="docs/images/export.png" alt="The Export box set to 3MF, listing the colors of a dog" width="260"></a><br><b>STL, 3MF and GLB export</b></td>
  </tr>
  <tr>
    <td align="center" width="33%"><a href="docs/images/turning-window.png"><img src="docs/images/turning.gif" alt="A bicycle turning around" width="260"></a><br><b>Turning pictures (click for the settings)</b></td>
    <td align="center" width="33%"><a href="docs/images/markup.png"><img src="docs/images/markup.png" alt="A bicycle with its saddle circled and an arrow to its front wheel, each with a note" width="260"></a><br><b>Mark up</b></td>
    <td align="center" width="33%"><a href="docs/images/attach-before-after.png"><img src="docs/images/attach-before-after.png" alt="Before: a cartoon puppy, with a picture of a teddy bear attached to a request. After: the puppy holds the teddy bear in its mouth" width="260"></a><br><b>Attach photos</b></td>
  </tr>
</table>

## Installing it

MeshMaster runs on Windows, macOS and Linux. It needs three things: **uv**, **Python 3.14**, and the **MeshMaster
code**. You do not need to install Python yourself: uv fetches the right version the first time you run MeshMaster.
These steps work on a computer that has none of them yet.

All the steps type commands into a command window:

- **Windows:** use **PowerShell**. Press the Windows key, type `powershell`, press Enter.
- **macOS:** use **Terminal**. Press Cmd+Space, type `terminal`, press Return.
- **Linux:** use your terminal app (often Ctrl+Alt+T).

### 1. Install uv

[uv](https://docs.astral.sh/uv/) is a small tool that installs Python and the libraries MeshMaster uses, and starts
the program.

**Windows.** In PowerShell, paste this line and press Enter:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Or, if you have winget: `winget install --id=astral-sh.uv -e`.

**macOS and Linux.** In Terminal, paste this line and press Return:

```
curl -LsSf https://astral.sh/uv/install.sh | sh
```

On a Mac with [Homebrew](https://brew.sh/), `brew install uv` works too. (If a Linux system has no `curl`, use
`wget -qO- https://astral.sh/uv/install.sh | sh`.)

Then **close the command window and open a new one**, so it can find uv. Check that it worked:

```
uv --version
```

If that says `uv` is not recognized or `command not found`, see the
[uv installation guide](https://docs.astral.sh/uv/getting-started/installation/).

### 2. Get the MeshMaster code

Pick one:

- **Download a ZIP (no git needed).** Go to https://github.com/lwanger/meshmaster, click the green **Code** button,
  then **Download ZIP**.
  - **Windows:** right-click the downloaded file, choose **Extract All...**, and put the folder somewhere easy to find,
    such as `Documents\meshmaster`.
  - **macOS:** double-click the ZIP in Downloads (Safari may already have unzipped it). Move the folder somewhere easy
    to find, such as your Documents folder.
  - **Linux:** extract it with your file manager, or `unzip meshmaster-master.zip`.

  The extracted folder may be called `meshmaster-master`; that is fine.
- **Clone it with git.** If you have git, run:

  ```
  git clone https://github.com/lwanger/meshmaster.git
  ```

  To get git: on Windows, from [git-scm.com](https://git-scm.com/downloads); on macOS, run `xcode-select --install`;
  on Linux, from your package manager (for example `sudo apt install git`). Later, `git pull` in that folder gets the
  newest version. With the ZIP, download it again instead.

### 3. Go to the MeshMaster folder

In the command window, change to the folder that holds `pyproject.toml` and `README.md`. For example:

```
cd ~/Documents/meshmaster
```

(On Windows the same line works in PowerShell; `cd $HOME\Documents\meshmaster` is the Windows way to write it.)

Shortcuts:

- **Windows:** in File Explorer, open the folder, click in the address bar, type `powershell` and press Enter.
  PowerShell opens already in the folder.
- **macOS:** type `cd ` (with a space) in Terminal, drag the folder from Finder onto the Terminal window, and press
  Return.
- **Linux:** most file managers have **Open in Terminal** when you right-click inside the folder.

### 4. Run it

```
uv run meshmaster
```

The first run takes a few minutes: uv downloads Python 3.14 and the libraries MeshMaster needs (several hundred MB).
After that it starts straight away. Leave the command window open while you use MeshMaster; closing it closes the
program.

To start MeshMaster another day, repeat steps 3 and 4.

### If something goes wrong

- **`uv` is not recognized, or `command not found: uv`.** Open a new command window after installing uv (step 1).
- **`No pyproject.toml found` or `Failed to spawn: meshmaster`.** You are not in the MeshMaster folder. Run `dir`
  (Windows) or `ls` (macOS, Linux) and check that you see `pyproject.toml`; if not, `cd` into the folder that has it
  (with the ZIP, it can be one level further in).
- **`Access is denied` while uv installs (Windows).** Close any MeshMaster windows that are still open and try again.
  If the folder is inside OneDrive, moving it to a folder that is not synced (such as `C:\meshmaster`) can help.
- **The window does not open on Linux, with an error about the Qt `xcb` platform plugin.** Qt needs a few system
  libraries that some Linux installs leave out. On Ubuntu or Debian, `sudo apt install libxcb-cursor0 libgl1` usually
  fixes it.
- **macOS says the app wants to access a folder.** Click **Allow**, so MeshMaster can open and save files there.

## Running it

From the MeshMaster folder, run:

```
uv run meshmaster
```

Other ways to start it:

```
uv run meshmaster saves/endcap.meshmaster   open a saved project
uv run meshmaster --demo                    start with a box, a sphere and a cone
uv run meshmaster --run part.py --render part.png --quit   run a script and save a picture of the result
uv run meshmaster --help                    show all the options
```

Press **Ctrl+K** to find any command by part of its name. The **Help** menu has the keyboard shortcuts, the tutorials
and the scripting guide.

For the AI features you also need [Claude Code](https://claude.com/claude-code) installed and signed in (run `claude`,
then `/login`, once). To use the MCP server, install the extra: `uv sync --extra mcp`. To use an Anthropic API key instead of Claude Code,
install `uv sync --extra api`.

## Files

- **Save and open** use MeshMaster projects, which end in `.meshmaster`. They keep the models, groups, planes, scripts
  and history.
- **Import STL** and **Export** work with ordinary `.stl` files. Export also writes 3MF and GLB files, which keep the
  models' colors: see [printing in color](docs/color-printing.md). Export selection writes the selected models; Export
  each selected separately writes one file per model, and keeps a fully selected group together if you say so.

Closing the window, opening another project or starting a new one asks you to save first if there are unsaved changes.

## Tutorials

Four walkthroughs, also under **Help > Tutorials** in the app:

- [Tutorial 1: getting around, and basic geometry](docs/tutorials/1-basic-geometry.md)
- [Tutorial 2: other shapes, cutting and measuring](docs/tutorials/2-combining-and-cutting.md)
- [Tutorial 3: scripting](docs/tutorials/3-scripting.md)
- [Tutorial 4: ask an assistant](docs/tutorials/4-ask-an-assistant.md)

## Scripting

A script is Python that changes the project you are working on. Open the **Script** tool, or use the **Scripts** menu.
Scripts live in the project. To keep one as a file, use **Export script**; **Import script** brings one back.

```python
box = project.add_shape("box", size=(40, 20, 20), name="Block")
project.translate(x=10, on=box)
project.set_view("fit")
```

- [docs/scripting.md](docs/scripting.md) is the guide: how scripts run, names, selecting, the objects, and the help tree.
- [docs/scripts.md](docs/scripts.md) is the reference for every call.
- The **Help > Scripting** menu item shows the guide inside the app.
- The `examples/scripts` folder has complete scripts: `box_with_hole.py`, `pegged_split.py` and `spiral_stair.py`.
- [Example: an AI designs a bicycle](examples/ai-bicycle/README.md) shows three prompts and the three versions of the model, [a cartoon dog from two photos](examples/ai-louie/README.md), [a cartoon figure of a person](examples/ai-phoebe/README.md), [Fallingwater, modeled twice](examples/fallingwater/README.md), [an AI asks before it builds a two-color block](examples/ai-am-pm-block/README.md), and [an AI makes a model of a molecule](examples/ai-caffeine/README.md).

## Working with AI

There are three ways to have an AI work on a model. All of them use the same scripting calls, so you can read exactly
what it did.

- **The Assistant panel.** Click the speech-bubble button in the tool column, the **Enter a prompt** button on the empty
  start screen, or choose **Tools > Ask an assistant...**. Type a request and watch the model change. **Undo that**
  takes back a whole request, you can type the next request while one is running, and the conversation can be exported as
  Markdown, HTML or text, or as a script. **Mark up** lets you circle a part of the model or point an arrow at it, so you
  can show what you mean instead of describing it, and **Attach...** sends photos of what to model (or a PDF or a text file). It runs Claude Code on your computer, or works directly with your own Anthropic API key if you prefer (this route is
  still untested against the live service; choose in **Edit > Preferences > Assistant**; Haiku by default, Sonnet and Opus can be chosen), and each request is sent to
  Anthropic. Start with [Tutorial 4](docs/tutorials/4-ask-an-assistant.md).
- **Claude Code or another agent with a shell.** `meshmaster session serve` keeps a project open with no window, and
  `meshmaster session run`, `describe`, `render`, `undo` and the rest drive it one command at a time, so the agent can
  change something, look at a picture, and adjust. **Tools > Let an assistant connect** lets an agent work on the
  project open in the window instead.
- **Chat apps with no shell.** `meshmaster-mcp` is an MCP server that offers the same operations as tools.

[docs/ai.md](docs/ai.md) has the setup and details, and there are six worked examples:
[an AI designs a bicycle](examples/ai-bicycle/README.md), [a cartoon dog from two photos](examples/ai-louie/README.md), [a cartoon figure of a person](examples/ai-phoebe/README.md), [Fallingwater, modeled twice](examples/fallingwater/README.md), [an AI asks before it builds a two-color block](examples/ai-am-pm-block/README.md) and [an AI makes a model of a molecule](examples/ai-caffeine/README.md).

## Security

Scripts are Python programs, and MeshMaster runs them with some safety measures: they run in a locked-down subset of
Python (no imports, no private names, no `open` or `exec`), they can only read and write files inside one folder, and a
script from an assistant or from a project you open is checked in full before it runs and refused whole if it breaks
the rules. The assistant is also limited to `meshmaster session` commands, the pictures MeshMaster draws for it and the files you attach, and
the live-session connection listens only on your own computer and needs a secret token.

A script that runs longer than 60 seconds is stopped and changes nothing (the `script_time_limit` setting; 0 turns it
off), and calls that would make an enormous amount, such as an array of thousands of copies, are refused.

**These measures are not bulletproof.** They stop ordinary mistakes and casual misuse, but they have not been proven
against a determined attacker. The time limit can end a Boolean but not every long call into the mesh kernel (a fillet
runs to its end first), and a script can still use up your computer's memory.

- Only open projects and run scripts from people you trust. A `.meshmaster` project can contain scripts.
- Read what an assistant did before you rely on it (turn on **Show details** in the panel), and keep files you care
  about out of the folder you point it at.
- AI assistants can be wrong or be misled by text in the files they read. Treat what they produce as untrusted until you
  have looked at it.
- Requests in the Assistant panel are sent to Anthropic, along with descriptions and pictures of your model. If you mark
  up the view, the picture sent is the view as you see it, including any photo showing in it. Files you attach
  are sent too.

If you find a way around the restrictions, please report it at https://github.com/lwanger/meshmaster/issues.

## Credits

MeshMaster stands on a lot of other people's work:

- **[SMLib](https://github.com/NVIDIA-Omniverse/usd-brep)**, the open-source NURBS solid modeling kernel from NVIDIA
  (Apache License 2.0), through **[smlibpy](https://pypi.org/project/smlibpy/)** by AWV Informatik AG (MIT). They do the
  exact solid modeling behind pushing and pulling faces, chamfers and fillets, face splits and the pegged joints in a split.
- **[PyVista](https://pyvista.org/)** and **[VTK](https://vtk.org/)** for the 3D view and mesh handling, and
  **[Qt for Python (PySide6)](https://doc.qt.io/qtforpython-6/)** for the window.
- **[NumPy](https://numpy.org/)** for the numbers, and the **[MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)**
  for the MCP server.
- **[Claude Code](https://claude.com/claude-code)** and Claude, which wrote most of this code and do the work in the
  Assistant panel.
- The bundled fonts, all under the SIL Open Font License (the licenses are in `meshmaster/assets/fonts`): Lato, Lora,
  IBM Plex, Bricolage Grotesque, Erica One and Nothing You Could Do.

MeshMaster itself is released under the [MIT License](LICENSE).

## Changes

See [CHANGELOG.md](CHANGELOG.md) for what changed in each version.

## Development

Run the tests with:

```
uv run pytest
```
