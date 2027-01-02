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
meshmaster session render look.png --view sheet  # four views in one picture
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

## Asking from inside MeshMaster

Click the speech-bubble button in the tool column (below Add text), the **Enter a prompt** button on the empty start screen, or choose Tools > Ask an assistant..., and a panel opens at the bottom of the window (drag it by its title to a side if you prefer; MeshMaster remembers the place). Help > Tutorials > Tutorial 4 walks through it. Type what you want ("add four wheels to the hollow box to make it a minecart") and press Enter (Shift+Enter for a new line). MeshMaster starts Claude Code for you, it works on the project in this window, and you watch the changes appear while the panel shows what it says and the commands it runs.

When a request leaves something open (how big a hole is, which face it goes into), the assistant changes nothing and asks first: one numbered list of questions, each with example answers and its recommendation. Type your answers in the same box, by number ("1. 8 mm 2. the top") or in your own words, and press Enter; or press **Use suggestions** to take every recommendation. To skip the questions, say so in the request ("don't ask, use your best guess").

- **Undo that** takes back everything the last request did, however many steps it took. Ctrl+Z also works, one step at a time.
- **Stop** ends a request in progress (what it already changed stays; use Undo that).
- A follow-up ("now make them bigger") continues the conversation; **New conversation** starts fresh. If something is selected in the window, the assistant is told.
- You can type the next request while the assistant is working; it is sent when you press Send after the current one finishes. A moving bar and a running clock show that it is working, and the end shows the cost, the number of steps and the time taken.
- **Show details** (below the box) also shows the commands it runs and what they print. Off, you see only what it says.
- The model list picks which Claude model does the work. Haiku, the default, answers fastest and costs least; larger ones (Opus) handle harder shapes. Most of the wait is the model thinking between steps, so the model matters more than anything else.
- **Export** saves the conversation as Markdown, HTML or text (the commands are included when Show details is on), or the steps that worked as one script you can run again (steps that failed or that you undid are left out). Longer scripts are written by the assistant to a file in its own temporary work folder and run from there; that folder is the only place it may write.
- **Two ways to work**, chosen in **Edit > Preferences > Assistant**:
  - **Claude Code on this computer** (the default). It needs [Claude Code](https://claude.com/claude-code) installed and signed in (the `claude` command). It also turns on Tools > Let an assistant connect for you. What it may do is limited: it can run `meshmaster session` commands, write its own scripts into a temporary folder, and read the pictures MeshMaster draws for it and the files you attach, nothing else. Each request has a limit on steps and on spend.
  - **Anthropic API with my own key.** No Claude Code needed. Install the extra (`uv sync --extra api`, or `pip install "meshmaster[api]"`), then paste your key in Preferences; it is kept in your operating system's keychain, never in the settings file (the `ANTHROPIC_API_KEY` environment variable also works). MeshMaster runs the conversation itself with six tools (run a script, describe, render a picture, look at your marks, undo, look up a call), and the model sees each picture it renders. Each request has a limit on steps and on tokens (the cost is billed to your key; the panel shows the tokens used, not dollars). Stop takes effect before the next step. **This way of working has not been tried against the live service yet** (it is tested only with a stand-in); please report anything odd.
- The first request asks before sending anything, because the request and descriptions and pictures of your model go to Anthropic (through your Claude Code, or with your key).
- The same Preferences page has the model, the most steps per request, the most spend (Claude Code), the most tokens (API key) and the command that starts Claude Code (empty finds `claude`). The Scripts page sets how long a script may run before it is stopped.

### Showing what you mean: Mark up

"This bit here" is easier to circle than to describe. Press **Mark up** in the Assistant panel to start drawing, then choose **Pen**, **Circle** or **Arrow**. While it is on, a left drag draws instead of turning the view. Shift-drag turns the view, a right drag slides it and the wheel zooms. After each mark a small box takes a note ("too thin", "should touch here"): press Enter to keep it, or just carry on. **Done**, Esc or the button ends drawing. Closing the panel does too.

- **Sending.** The panel shows "Send my 2 marks". They go with your next request, and you can send them with no words at all. Untick the box to leave them out.
- **Changing marks.** They are listed under **Marks** at the end of the project list. Double-click one (or press F2) to change its note, and press Delete to delete it. The eye hides a mark, and a hidden mark is not sent. Right-click for **Set color** and **Go to its view**. The others keep their numbers when one is deleted. A mark whose note you change after sending goes again with the next request.
- **Colors.** **Color**, beside the pens, sets the color of the marks you draw next. The assistant is told each mark's color, so "do the red ones first" works.
- **What the assistant gets.** For each view you drew in: the picture as you see it with your marks, the same picture without them, where the camera was, and for each mark its note, the models under it (the one in front first) and the places on their surfaces that it covers. For an arrow that is the point at its tip.
- **Marks belong to the view you drew them in.** Zoom or slide the view and they stay on what you drew them on. Turn it and they hide; **Show marks** takes you back. You can mark several views (front and side) in one request. Each view then has its own set in the project list, **Marks, view 1** and **Marks, view 2**; right-click a set for **Go to its view**.
- **After sending** the marks stay, paler, so you can check them against the result. If the request fails or you stop it, they can be sent again. **Clear marks** takes them all away; **Undo mark** (or Ctrl+Z while marking up) takes back the last one.
- Marks are not models. They are not exported, not saved with the project, and not steps in its undo.
- **Photos.** If a photo is showing in the view, it is in the picture that is sent. MeshMaster says so while you draw and asks before the first time. Hide the photo's plane to leave it out.

An assistant connected from outside (below) can read the marks too: say "look at my marks". It uses `meshmaster session --session window marks FOLDER`, which prints the marks and writes the pictures into the folder, or the `look_at_marks` tool. `meshmaster session render again.png --camera 'JSON'`, with the camera it was given, draws the same view again after a change.

### Attaching photos and files

To have something modeled from photos, the way the [cartoon dog](../examples/ai-louie/README.md) was made, send the photos with the request. Press **Attach...** in the Assistant panel, drop the files on the panel, or paste a copied picture into the request box (Ctrl+V). Each file shows above the box until you send; click it to take it off. Files can go with no words at all: the assistant then makes a model of what they show.

- **What can be attached:** pictures (JPEG, PNG, WebP, GIF, BMP, TIFF), PDF files such as a dimensioned drawing, and plain text such as a list of sizes. Up to 10 files with one request. Save iPhone HEIC photos as JPEG first. A dropped STL or .meshmaster file is still imported or opened, as before.
- **What is sent:** a copy, to Anthropic, with your request. Pictures are made smaller (1568 pixels along the longer side) and the place and time a phone stores in them are left out. PDF and text files are sent as they are.
- **Follow-ups remember them.** "Make the ears longer" needs no photos again. **New conversation** forgets them. If a request fails before Claude has worked on it, or you stop it in Claude Code, the files come back above the box.
- **Comparing with a photo.** The assistant may put an attached photo on a plane behind the model while it works (a script calls it `attached/front.jpg`) and is asked to take it away at the end. A photo left on a plane is saved in the project file.
- **For a likeness**, send a front and a side view, choose Opus in the model list, and work in stages: the head first, then the rest. It takes many steps, so raise the most steps and the most spend in **Edit > Preferences > Assistant**, or type "keep going" when a request stops at its limit.

### Speaking a request

You can say your request instead of typing it, with the voice typing built into your computer. Click in the Assistant's request box, start voice typing, speak, and check the words before you press Enter. A misheard size ("eight" for "eighteen") would cost a whole request, so look at the numbers.

- **Windows:** press **Win+H** in the request box. Windows voice typing opens and types what you say into the box. Press Win+H again, or pause, to stop. Spoken punctuation works too ("comma", "period").
- **macOS:** turn on Dictation in **System Settings > Keyboard**, then use the Dictation shortcut it shows, with the request box clicked.
- **Linux:** there is no voice typing built in; a dictation tool that types into the focused window works the same way.

Saying sizes the way you would write them helps: "forty by twenty by ten millimeters", "a three quarter inch hole".

## For chat apps with no shell (MCP)

`meshmaster-mcp` is an MCP server (stdio), so an app such as Claude Desktop can drive MeshMaster. Install the extra, `pip install "meshmaster[mcp]"` (in the repository: `uv sync`, which includes it), then register it:

```
claude mcp add meshmaster -- meshmaster-mcp          # Claude Code
```

or, in Claude Desktop's `claude_desktop_config.json`:

```
{"mcpServers": {"meshmaster": {"command": "meshmaster-mcp"}}}
```

(use the full path to `meshmaster-mcp` if it is not on the PATH of that app). The tools are `run_script`, `evaluate`, `describe_project`, `render_view` (it returns a picture the model can look at), `look_at_marks` (what you drew on the view), `undo`, `redo`, `open_project`, `new_project`, `save_project`, `script_reference` (list or search the calls a script can make) and `session_info`. It works on the window if one has Tools > Let an assistant connect turned on, else on a headless session already running, else on a project of its own that lasts as long as the chat. It looks again before every tool call, so a window you open (or close) partway through is picked up (or dropped) from the next call; `session_info` says which one is in use. `meshmaster-mcp --session window` (or `headless`, a name, a pid) chooses. The same safety rules apply as for scripts.

## Example

Real sessions: [an AI designs a bicycle](../examples/ai-bicycle/README.md) (three prompts, three versions), [an AI makes a cartoon dog from photos](../examples/ai-louie/README.md), [an AI makes a cartoon figure of a person](../examples/ai-phoebe/README.md), [an AI models Fallingwater, twice](../examples/fallingwater/README.md) (601,000 triangles against 19,000), [an AI asks before it builds a two-color block](../examples/ai-am-pm-block/README.md) and [an AI makes a model of a molecule](../examples/ai-caffeine/README.md).

## Safety

Scripts run in a locked-down subset of Python (see "What a script may do" in [scripts.md](scripts.md)): no imports, no private names, no `open` or `exec`, and files only inside one folder (the current folder for `--run`, the project's folder in the window). A script an assistant writes, or one in a project you open, is checked in full before it runs and refused whole if it breaks the rules. This is a strong barrier against ordinary mistakes and casual malice, not a guarantee: still read what an assistant did, keep your own files out of the folder you point it at, and never run scripts you do not trust.
