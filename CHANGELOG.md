# Changelog

All notable changes to MeshMaster. Newest first. Each version is tagged in git (for example `v0.2.2`).

## [Unreleased]

## [0.6.0] - 2027-01-01

### Added
- A new AI example: [a cartoon figure of a person](examples/ai-phoebe/README.md), made from photos with Decrease, taper and bend. It has a project, a one-piece STL and a 3MF in color.
- Another AI example: [Fallingwater](examples/fallingwater/README.md), the Frank Lloyd Wright house, modeled twice. The page compares 601,000 triangles with 19,000.
- The README shows Decrease, colors, color export, turning pictures, Mark up and attached photos, and a post before and after bending.
- **File > Save turning picture...** writes an animated GIF of the turning model. You choose the axis, how far and how fast it turns, whether it turns back again and repeats, where it starts or what the middle of the turn is, the size, the smoothness and the background, which can be see-through, and a preview plays as you choose. In scripts it is `project.render_orbit("turn.gif")`.

### Fixed
- Joining shapes whose flat faces line up exactly, such as the parts of a heart-shaped tag, no longer fails with "The boolean stopped unexpectedly".
- The Reshape preview of several models no longer draws all but the first in black.
- Photos on planes side by side no longer show a thin line of color from their opposite edges.

## [0.5.4] - 2026-12-31

### Added
- **Decrease**, a new tool that fills the creases where shapes meet, so they flow into each other like clay. One slider goes from just touching to melted together, with a preview. Several models become one, and a single model gets its own creases filled. In scripts it is `project.decrease(blend=3)`. Other programs call this a smooth union or a fillet.

### Changed
- Each AI example is now one page: the README in its folder in `examples` holds the prompts, the pictures and the files, so there is no second page to open. The pages in `docs` are gone.
- The [bicycle example](examples/ai-bicycle/README.md) was made again with today's features, in three prompts.
- The [cartoon dog example](examples/ai-louie/README.md) was made again too. Louie looks up with his head to one side, has bent ears and a curled tail, and wears a flat collar and a tag with his name.
- The assistant is told to let parts overlap by about 2 mm when they will be joined into one piece. Parts that only touch, such as a chair seat resting on its legs, are often refused.
- For people and animals, the assistant is told to spend most of its work on the head and face, checking them close up over several rounds before it goes on to the body.

## [0.5.3] - 2026-12-26

### Fixed
- The hint for the handles (Move, Rotate, Scale, Reshape, and Push or pull) no longer runs under the Any, Models, Faces, Vertices and Planes buttons. When the view is too narrow for both, the hint sits below the buttons.

## [0.5.2] - 2026-12-26

### Changed
- A script may run for 60 seconds before it is stopped, up from 30, so an assistant's joins time out less often. If your settings still had the old 30, they get the new limit; another number you chose is kept. Change it in **Edit > Preferences > Scripts**.
- The assistant, through Claude Code, may save files only in its own scripts folder. Before, it could write anywhere in its temporary work folder.

### Fixed
- A Boolean no longer loses a part without saying so. Where models came within a hair of each other, a join could leave a whole model out and a cut could delete the model it was cutting, and the result still counted as closed. Every result is now checked against the models that went in. A join that lost something is tried the other way round, and if no answer holds up you are told, and nothing is changed. The check adds about a quarter of a second to a join of detailed models.
- Rounding edges is much faster. Rounding all the edges of a box took 4 to 13 seconds and now takes about one, so an assistant's script that rounds several parts and joins them no longer runs out of time. Chamfers, splits and pushes on models with curved faces gain too.
- The assistant can save its scripts when MeshMaster was itself started from a Claude session. Claude Code refused before, which cost a step each time.

## [0.5.1] - 2026-12-24

### Added
- **Mark up:** draw on the 3D view to show the assistant what to fix. Press **Mark up** in the Assistant panel, then circle a part, point an arrow at it or draw freely, and type a short note beside it if you like. The marks go with your next request, or on their own with no words. The assistant gets the view with and without the marks, and the models and places under each one. Marks follow a zoom or a slide of the view and hide when it turns; each view has its own set, and **Show marks** goes back to it. They are listed under **Marks** in the project list, where you can change a note, change the color, hide a mark or delete it. They are never exported, saved or part of undo.
- **Attach photos and files to a request.** In the Assistant panel press **Attach...**, drop files on the panel, or paste a picture, and they go with your next request, so a figure or an animal can be modeled from photos. Pictures, PDF files and plain text work, through Claude Code and through an API key. Pictures are sent without the place and time a phone stores in them. Follow-up requests remember them. The assistant can put an attached photo on a plane to compare its model with.
- An assistant connected to the window can read the marks: `look_at_marks` (MCP) and `meshmaster session marks`.
- `project.render(camera=...)`, `render_view` and `meshmaster session render --camera` draw from an exact camera, so a marked view can be drawn again after a change.
- Color exports. **File > Export...** can write a 3MF, for printing in color, and a GLB, for viewing and sharing. A 3MF keeps every model's name, color and place in one file and says its own unit, so it opens at the right size. Each group arrives in the slicer as one object whose parts stay lined up, and the selected models in no group as one more; uncheck **Keep the parts together as one object** to move each by itself. A model without a color is written light gray. A GLB also keeps opacity. The Export box lists the colors, and says so when STL would drop them. The new page [printing in color](docs/color-printing.md) walks through Bambu Studio, where a file was opened and sliced (not printed); other slicers have not been tried. Scripts have `project.export_3mf` and `export_glb`, `export_selection_separately` takes `file_type=`, and `--save` and the assistant can write both.
- MeshMaster remembers where you put the Assistant panel: at the bottom, on a side, at the top or as a window of its own, and how big it was. Drag it by its title to move it. It is still closed when MeshMaster starts, and opens in that place.

### Changed
- The export formats are named by what they are for: "STL, for one-color printing" was "STL, binary", and "STL, as text" was "STL, text".
- The [cartoon dog example](examples/ai-louie/README.md) now shows only the latest Louie, made with Claude Opus 5.6, in place of the first version and its addendum. It has a project, a one-piece STL and a 3MF in color. Its scripts are split in three, so they finish inside the 30 second limit again: since spheres got rounder in 0.4.4 the old ones did not.

### Fixed
- The window can be made much shorter, so it fits a small screen with the Assistant panel open. When the tool column is taller than the window it scrolls, by the mouse wheel or the bar beside it, and the tool you choose is scrolled into view. Before, the column's full height was the least height of the window.

## [0.5.0] - 2026-12-23

### Changed
- The assistant skill covers figures, animals and likenesses: measuring photos first, starting with the head, offering a few faces to choose from, building from stretched and tapered shapes, mirroring one side, and coloring parts. It has a section on print files (one piece, or a closed piece for each color) and names calls it left out: colors, twist, mirror, lay flat, push or pull, reduce, and the four-view picture.
- The skill tells the assistant to look at a picture after each stage of anything judged by eye. Before, it said to look once, at the end. Its rules are grouped by subject, and the Assistant panel no longer repeats the advice on asking first.

### Fixed
- The Assistant through your own Anthropic API key works with current Claude models, which send their thinking along with each reply; before, the first such reply ended the request with an error. Sonnet and Opus now mean Claude Sonnet 5.6 and Opus 5.6. A reply has room for a longer script, one that is still cut off is not run, and a declined request says so. Still not tried against the live service.

## [0.4.4] - 2026-12-22

### Added
- Photos as backdrops. Tick **Photo** in the plane tool (or choose **Add > Photo...**) to put a picture on the plane: behind your models, on a plane you selected, or parallel to a face. Then set its size on the same page, with the controls Scale has: width and height, **Scale by**, and **Uniform**, which you can untick to stretch the photo. The view shows a new size or turn as you type, and Apply keeps it. Move, turn and scale it with the usual handles too; an **Opacity** slider lets you see through it, **Lock the photo in place** keeps it from being dragged by accident (clicks go past it), and **Resize by two points** sizes it from two clicks on something whose real size you know. To change a photo later, right-click its plane in the list and choose **Edit photo…**. The photo is stored in the project file, so anyone you send the project to gets the photo too; the place and time a phone writes into its photos are left out, and exports never carry it. Scripts have `project.add_photo`, `set_photo`, `resize_photo` and `remove_photo`. Older versions of MeshMaster open such a project without the photo.
- Reshape, a first version. The new **Reshape** tool bends, tapers or twists the selected models, together. Drag an end of the box around them (the preview and the amount follow the pointer) or type an amount; each is one undo step. The other end stays still, or the middle: a taper then changes both ends the same way. For a bend, **Bend toward** names the side and the axis it bends around, and the view shows that axis. A taper's sides can be straight, smooth, bulging or hollow. **Just part of it** limits it to the length between two sliding markers, and a taper or twist then blends smoothly into the rest. **Add triangles for a smooth curve** cuts long triangles where the curve needs it (on a twisted flat side, across as well as along), and the page shows the count before and after. A bend stops before the inside would fold into itself. Scripts have `project.bend`, `taper` and `twist`.
- `project.render(..., perspective=False)` draws a picture without perspective, for comparing a model with a photo; the assistant's `render_view` tool takes it too.
- A new AI example, [make a model of a molecule](examples/ai-caffeine/README.md): a space-filling model of caffeine from PubChem's 3D structure, with one colored sphere per atom and the hydrogens in their own group so one click hides them. Files are in `examples/ai-caffeine`.
- An addendum to the [cartoon dog example](examples/ai-louie/README.md): the same prompt with Claude Opus 5.6 and model colors. Files are in `examples/ai-louie/color`.

### Changed
- The **Add plane** tool is now called **Plane**, as its page also shows the photo on a plane.
- Spheres are rounder. The bands from top to bottom now follow **Segments** (half as many, at least the 16 there always were and at most 128); before there were 16 however many segments were asked for, so a big smooth sphere had visible flat rings.
- The script time limit and the **Stop** button now also end a Boolean (or text cut into or joined to a model) that is still working. Before, a script that joined many models at once could run for minutes past its limit and could not be stopped. The message says what it was doing and what to try.
- A picture from `project.render(..., view="bottom")` is now the same way up as the window's bottom view, so photos and text on the underside read correctly in it. Before, it was turned half a turn.
- Scripts run without a window (`--run`, `meshmaster session serve`, the MCP server) use the script time limit from Preferences. Before, they always used 30 seconds.

## [0.4.3] - 2026-12-09

### Added
- Model colors. Give the selected models their own display color and opacity with **View > Set color…** (Ctrl+Shift+C) or **Set color…** on the model list's right-click menu. The window has red, green and blue (as 0 to 255 or as whole percentages), a hex code, the system color picker, preset colors, an opacity slider, and **Reset to default**. Ctrl+Z undoes a color or opacity change. OK applies it to every selected model; with models of different colors, changing only the opacity keeps their colors. A colored model keeps its color when selected, outlined in the selection color, and the model list's swatch shows it. Scripts use `project.set_appearance(model, color="red", opacity=0.5)` (or `(r, g, b)`, `"#rrggbb"`, `color="default"`), and a model's `color` and `opacity` can be read. Copies, arrays, mirrors and split pieces keep the color; a boolean result takes the color of the model chosen in the Boolean tool's new **Color from** list (`color_from=` in scripts); by default the piece kept in a subtraction, otherwise the first selected model. Colors are saved in the project file (older files open with the usual color) and never exported: STL has no color.

### Changed
- The Assistant panel now asks about anything a request leaves vague before it changes the model, as the assistant skill does elsewhere: one numbered list of questions with example answers and a recommendation. Answer in the same box, by number or in your own words, or press the new **Use suggestions** button; the panel shows "Waiting for your answers" until you do. Before, the panel's own instructions told the assistant not to ask, which overrode the skill.

### Fixed
- On Windows, a quoted path in **Edit > Preferences > Assistant > the command that starts Claude Code** (needed when the path has spaces, as in `"C:\Program Files\..."`) kept its quotes, so the program could not be started and every request failed.
- With the Anthropic API chosen, a folder left behind by an uninstalled `anthropic` package no longer stops a request with an error: the panel says the package is not installed, as it does when it is missing.
- The title above the Script tool's help list wraps, so it no longer makes the right-hand panel wider than it is shown.
- Tests on Windows measure text with the interface font (Segoe UI), so the tests of panel widths and of clicking in the 3D view pass there.

## [0.4.2] - 2026-12-06

### Added
- Selecting a whole loop of edges. In the Chamfer or fillet tool, double-click an edge to take the loop it is in, such as the rim of a hole or the edge around its floor (Ctrl adds the loop to the edges already selected). Scripts have `project.select_edge_loop(model, near=(x, y, z))`, which takes the edge nearest a point and follows it around, stopping at corners sharper than 30 degrees (`around="top"` takes a face's whole outline instead, for a box), and `project.edge_loops(model)`, which lists every closed loop with its center, size and diameter.

### Changed
- The AI guide (`docs/ai.md`, "Speaking a request") and Tutorial 4 explain how to speak a request into the Assistant with the computer's own voice typing (Win+H on Windows, Dictation on macOS).
- The assistant skill now tells an agent that has the MeshMaster MCP tools to use them instead of `meshmaster session` commands (a tool call answers in a fraction of a second; each command restarts the program first), to do a whole step in one script, and never to search for an edge or a size one call at a time.
- The assistant skill tells the agent to undo a test change made in the person's window unless they asked for it, and to offer a chamfer when a fillet on a round hole's rim is refused.
- The assistant skill now checks where the person can see the work before building. It runs `meshmaster session list` and works in their open window when it is there. When it isn't, or when the agent runs on another machine, it says so up front and offers a way to watch live.
- `meshmaster session` commands that only send a request to a session (`list`, `run`, `eval`, `describe`, `render`, `undo`, `redo`, `save`) no longer load Qt, the mesh kernel or the 3D libraries, so each answers in under 2 seconds instead of 4 to 6. Only `session serve` loads the project code.
- Runs with no window (`--quit`) and `--version` no longer load Qt, and the project code no longer loads pyvista until a check or a picture needs it. The MCP server loads the project code on the first call that needs it, not when it starts.

### Fixed
- A test that starts the MCP server as a chat client would now gives it the test's private settings. Before, the server looked in the real settings folder, and with a MeshMaster window open and Tools > Let an assistant connect on, running the tests added a cone to the open project.

## [0.4.1] - 2026-12-05

### Added
- A split can make several dovetails, spread evenly across the cut: the Split panel has a **Dovetails** field (default 1), and scripts give `count` (`joints={"kind": "dovetail", "count": 2}`). When they do not fit, the message gives the widest dovetail that fits for that count.

### Fixed
- Dovetails now leave room for the clearance: on a small part, the slots no longer run together ("The joints do not fit this cut") and a tab no longer sits loose in a slot much wider than itself. When the clearance is too big for the part, the message says so and gives the largest clearance that works; a typed width narrower than four clearances is refused.

### Changed
- The assistant skill now has the agent ask about anything vague in a request before building (how big a hole is, which face it goes into, whether it goes all the way through), offering example answers so the person sees what a useful answer looks like.

### Fixed
- A split with a dovetail and an automatic depth no longer fails with "too thin" when the piece below the cut is thin: the automatic depth is now made shallow enough to fit. A dovetail that does not fit now says which setting is too big, how big the cut or piece is, and the most that fits.

## [0.4.0] - 2026-12-01

### Fixed
- The MCP server now notices a window you open after it started (Tools > Let an assistant connect) and uses it from the next call, instead of staying on the headless project it began with.
- Stop also ends a long `array` or `array_around` between copies, and the time limit does too, instead of waiting for the whole array.
- `--render look` adds `.png` when the name has no ending.

### Added
- The Assistant can work through your own Anthropic API key instead of Claude Code (install `uv sync --extra api`; the key is kept in the operating system's keychain). MeshMaster runs the conversation itself with tools to run a script, describe, render a picture, undo and look up a call; limits are steps and tokens. Not yet tried against the live service.
- Edit > Preferences has an Assistant page (backend, model, most steps, most spend, most tokens, Claude Code command, API key) and a Scripts page (how long a script may run).
- A Stop button for scripts: a script run from the Script tool or the Scripts menu now runs on its own thread, and a small box with Stop shows if it takes a moment; Stop ends it at its next line and changes nothing.
- Scripts are stopped after 30 seconds (setting `script_time_limit`, 0 for no limit), changing nothing, so a loop that never ends no longer freezes the window for good; an `array` of more than 2000 copies and `add_text` of more than 1000 characters are refused in scripts.
- Pictures of results: `--render FILE.png` (with `--view` and `--size`) writes a picture after the scripts on the command line; the `sheet` view puts four views (iso, front, top, right) in one picture, in `project.render`, `session render` and `--render`; File > Save picture... saves the 3D view as it looks in the window.

## [0.3.3] - 2026-12-01

### Changed
- The tool column is regrouped with a line between groups: Select, Move, Rotate, Scale; Add shape, Add plane, Add text, the assistant; Boolean, Mirror, Array; Split a face, Push or pull, Chamfer or fillet; Split, Reduce, Measure, Script.

### Fixed
- The assistant can now run MeshMaster by its full path when its shell cannot find `meshmaster` on the PATH (seen with Git Bash on Windows); the brief tells it the path and the permission list allows it.
- The Assistant could not run `meshmaster` when the program that runs its commands (Git Bash on Windows) did not have MeshMaster on its PATH ("command not found"). The panel now gives it a `meshmaster` command that always works.
- When Claude Code's own sign-in has expired, the Assistant panel says so once and tells you how to sign in again (run `claude`, then /login) instead of repeating the error.
- The Assistant failed with "the prompt was too long" on Windows, even for a short request, because Claude Code was started with a very long command line. The instructions now go in a file and the request on standard input, so a request can be any length, and any text the system prints is shown in the panel instead of being dropped.

### Added
- A New button at the start of the toolbar (File > New was the only way to empty the project; the first button was Open).
- Assistant panel: the export menu has its own checkbox for including commands and details; exported scripts have one statement to a line; the cost, steps and time of the whole conversation stay at the bottom; the assistant is told to change or replace what it built earlier instead of adding a second copy beside it.
- Assistant panel: conversations export as Markdown or HTML as well as text, following the Show details switch; Haiku is the default model; the assistant writes longer scripts to a file in its own work folder (the only place it may write) instead of using here-documents, which Claude Code refuses.
- Assistant panel: type the next request while one is running, a working indicator with a clock, cost/steps/time at the end, a Show details switch, a model choice, and Export of the conversation or of the script of steps that worked.
- Live sessions for AI assistants. `meshmaster session serve` keeps a project open with no window, and `meshmaster session run`, `eval`, `describe`, `render`, `open`, `new`, `save`, `undo`, `redo`, `list` and `stop` drive it one command at a time, so an assistant can change something, look, and adjust. Each `run` is one undo step, and a failed one changes nothing.
- Tools > Let an assistant connect (or `meshmaster --assistant`) lets an assistant work on the project open in the window: you watch each change, and Ctrl+Z takes back a step. It is off every time MeshMaster starts, listens on this computer only, needs a secret token, and the status bar shows when an assistant is connected.
- Tools > Ask an assistant... opens a panel where you type what you want changed ("add four wheels to the hollow box to make it a minecart") and Claude Code changes the project in the window while you watch. Undo that takes back a whole request; Stop ends one; follow-ups continue the conversation. It can only run `meshmaster session` commands and read its own pictures, each request has a step and spend limit, and the first one asks before sending anything.
- Open the Assistant from a speech-bubble button in the tool column, an **Enter a prompt** button on the empty start screen, or Tools > Ask an assistant.... Help > Tutorials has a new Tutorial 4: Ask an assistant.
- `meshmaster-mcp`, an MCP server (install with `pip install "meshmaster[mcp]"`), so chat apps with no shell can drive MeshMaster: run scripts, describe, render pictures, undo, open and save.
- `meshmaster session help` lists the calls a script can make and searches them.
- A second case study: an assistant makes a cartoon dog from two photos (`examples/ai-louie/README.md`).

## [0.3.2] - 2026-11-26

### Changed
- Scripts now run in a locked-down subset of Python, so a script from someone else cannot harm your computer: no imports (`math` is provided), no names starting with an underscore, no `open`, `exec`, `eval` or `getattr`, no classes, and files only inside one folder (the saved project's folder in the window, the current folder with `--run`). A script is checked in full before it runs, and a forbidden one changes nothing and names the line. A font file for text must be in that folder or in the fonts that come with MeshMaster (bundled fonts also work by name). A standalone `.py` file that imports meshmaster is ordinary Python and is not restricted.

## [0.3.1] - 2026-11-26

### Fixed
- The Import, Add a shape and Open buttons on the empty start screen now respond to the mouse. They looked right but did nothing, because the whole overlay was transparent for mouse events and Qt then withholds them from the buttons too. The overlay is now just the size of its words and buttons.

## [0.3.0] - 2026-11-21

### Added
- `project.describe()` also lists the selected faces (center, normal, area, size).
- `project.select_edges_of_face(model, "top", outer_only=True)` selects the rim of a face, for chamfering a tube's outer edge; `select_face_toward` also finds the nearest strip of a round wall.
- `project.select_face_toward(model, "top")` picks the largest face pointing a way, and `project.select_all_edges(model)` selects every edge, so scripts need not hunt for triangle and edge numbers.
- A skill for AI assistants (`skills/meshmaster/SKILL.md`) and `docs/ai.md`: how to build, check and save models by script from the command line.
- `project.describe()` (the project as plain data) and `project.render(path)` (a PNG drawn off screen), so scripts and assistants can check what they made.
- Text placed on a face of a round wall (a cylinder) takes the wall's radius for the curve, so curved text follows it.
- Command line: `--run FILE`, `--run-stored NAME`, `--save FILE` and `--quit` run scripts headless or in the window.
- **Text** (ticket 39, flat text): Add > Text and an Add text tool on the rail (a serif T with depth for its icon).
  - Several lines, with left, center or right alignment; `**bold**`, `*italic*` and `***both***` in the text.
  - A font list, or any `.ttf` or `.otf` file. Seven free font families come with MeshMaster, each with its open font
    license in `meshmaster/assets/fonts`: Lato, Bricolage Grotesque, Lora, IBM Plex Serif, IBM Plex Mono, Erica One
    and Nothing You Could Do. Bold and italic use the real font files where a family has them.
  - Size (height of capital letters), depth, which view the text faces (Front by default, so it reads from the Front
    view), a position and a spin. A see-through preview shows the letters before they are added; it waits for a pause
    in typing.
  - Curved text: Curve (Flat, Outward, Inward) with a Radius or an Angle (type one, the other follows). The letters
    wrap a cylinder exactly: outward on its outside (readable from outside), inward on its inside.
  - Place on face: with one face selected, tick "Place on the selected face". The text lies on the face reading
    upright, with an Offset (negative sinks it in) and a Shift across and up, and a Then choice: add it as its own
    model, join it to the model (raised letters) or cut it from the model (sunk letters, flush by default). The model
    keeps its name and color.
  - Fonts: besides Font file, an Installed fonts list (the fonts Windows lists, or the files in the usual font
    folders) that needs no file dialog.
  - The text is a closed solid, so Boolean union raises it and difference sinks it in.
  - Script call: `project.add_text(text, font, size, depth, align, facing, position, spin, line_spacing, radius, angle, curve, on_face, offset, shift, operation, name)`.

### Fixed
- Text placed on a face is centered on the middle of the face's extent, so a notch in the face no longer pulls it aside.
- Text Join and Cut on a face now work for every offset (0, slightly embedded, flush): they run on exact solids,
  the model's own and the text's true outline, so letters that touch the face exactly combine cleanly, and the
  model stays an exact solid for later shaping (for texts up to a couple of thousand triangles).
- Undo after adding text no longer unticks "Place on the selected face" or resets the Offset; the panel keeps what you set.
- The Text panel's rows of numbers have × reset buttons; the shift fields are labeled Shift X and Y.
- A font file that is not a usable font now gives a message that names the file and says what is needed (TrueType or
  OpenType: .ttf, .otf, .ttc, .woff); the Text panel checks the file when you choose it. Font files are read from the
  path chosen, not a resolved link target (a Windows system font linked into WinSxS failed to load).
- A Boolean that the triangle engine refused (a small solid through a big flat face, such as a period of text through
  a box) is retried on exact solids, and now works.

## [0.2.2] - 2026-11-20

### Added
- **Reduce tool** (ticket 45): fewer triangles for the selected models while keeping their shape. It is on the tool
  rail after Array, with a panel like Array's.
  - Keep a percentage (1 to 99) or a number of triangles; with several models, the count is the total, shared out in
    proportion to each model's triangles.
  - An optional limit on how far the surface may move (a check box and a Max move field).
  - The panel says how many triangles remain, how far the surface moves and how the volume changes.
  - A preview shows the reduced shape see-through with its edges, in place of the original.
  - A closed model stays closed; a reduction that would open it, or pass the limit, is refused with the reason.
  - A note appears when a selected model was shaped with push, chamfer or split, since reducing drops its exact faces.
  - Typing waits for a pause (or Enter or Tab) before working out the reduction.
  - Script call: `project.reduce_polygons(on, keep, count, tolerance)`.
- **Array into a group** (ticket 42): a "Put the result in a new group" check box (remembered) on the Array page, and
  `group=True` or `group="name"` on `array` and `array_around`. The group holds the originals and the copies.
- **Tutorials**: three walkthroughs (getting around and basic geometry; other shapes, cutting and measuring; scripting)
  in `docs/tutorials/` and under **Help > Tutorials**.
- This changelog, and a README with the features, scripting pointers and development notes.

### Changed
- Cancel and the tool's main button sit under the page title, so they stay in view without scrolling.
- Without the group option, array copies are ungrouped, the same as Duplicate (they used to join the group of their
  original).
- spec.md matches the built app (lay flat and decimation are no longer out of scope).

## [0.2.1] - 2026-11-19

Version 0.2.0 was developed from 2026-11-14 and released as 0.2.1; there is no 0.2.0 tag. This entry covers both.

### Added
- **Scripting.** A Python script per project that does what the window does: one undo step per run; run, save, export
  and import scripts; a Scripts menu; a script editor in the right panel with line numbers and auto-indent; a one-line
  box with history and variables that stay between runs; example scripts; `docs/scripts.md` (reference) and
  `docs/scripting.md` (guide, under **Help > Scripting**).
  - Calls return what they make, take names or patterns (`"peg*"`), and share one vocabulary: `on` names what to act on,
    `about` means one thing, one call per verb (`delete`, `duplicate`, `group`, `set_appearance`, ...).
  - Every call is annotated (PEP 484) and documented (Google style); the help is read from them.
  - Script help is a tree of calls and data (project, model, plane, group), with a filter over all help text.
- **Tool rail and right panel**: one tool at a time, with a page of settings for each.
- **Shapes**: tube, torus, capsule; sides field for pyramids; **array around an axis** with a rise (spirals).
- **Editing**: push or pull a face, chamfer or fillet edges, split a face along two points, split with joints (round
  pegs or dovetails), trim in Split; exact solids are kept behind models and saved with the project.
- **Positioning**: position and size by number, center on the origin, lay flat, pivot choice for Rotate and Scale,
  snapping, quarter-turn buttons, typed values during drags.
- **Views**: section view with caps, saved views, a project opens looking where it was left.
- **Interface**: toolbar, status line, facts card (size, volume, triangles, surface), Ctrl+K command search,
  Preferences window, a dark theme, a start-up window, drop files on the window.
- **Project file format 2**: a zip of project.json and the exact geometry of each model.

### Changed
- American spelling throughout the code, the app's text and the tests.
- Faster measurement, cached face tables, single-triangle picking, a faster closed-surface check; only what changed is
  redrawn.
- The model list became a project list with a filter; one Export box and one Import box.
- Removed the teapot shape.

### Fixed
- Project bugs from the review: units and planes, damaged files, selection, display undo, arrays.
- The Windows taskbar icon.

## [0.1.0] - 2026-11-13

First version.
- Projects with versions and notes; save and open; undo and redo; units (millimeter, centimeter, inch).
- STL import and export (binary and text), export of the selection or each model separately.
- Shapes (box, sphere, cylinder, cone, pyramid); move, rotate and scale; planes; split and mirror.
- Boolean union, difference and intersection; arrays; hide and show; watertight check and polygon counts.
- Selection by list and by click; measurement between faces and planes; an About box.
