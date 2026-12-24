# 49: A prompt box in MeshMaster, so you can ask for changes in plain words

**What to build:** A panel in the window where you type "add four wheels to the hollow box to make it a minecart", and MeshMaster makes the change on the project you are looking at, with an AI doing the work. Each request is one undo step. You see what it did and can ask again.

**Status:** option A done 2026-12-01 (`agent_api.py`, `keystore.py`, Preferences > Assistant; not yet tried against the live API, only a stand-in client; token counts exclude cache reads, no dollar cost shown); settings dialog done. Image drop done 2026-12-24 (see the end). Option B done 2026-12-01 (Tools > Ask an assistant..., Claude Code as a subprocess: `meshmaster/agent.py`, `agent_panel.py`)

**Blocked by:** 38 phase 2 (done): the session ops (`run`, `describe`, `render`, `undo`) are the tools the AI uses.

## What it takes

The pieces that already exist: sandboxed `run` as one undo step, `describe()` and `render()` so the AI can check its work, the skill text that teaches the calls, and a way to run requests on the interface thread (`assistant.py`). What is new:

1. **A model to talk to.** Two ways, and the panel can sit on an interface that allows both:
   - **A. The Anthropic API.** The panel calls the model itself with the user's API key (settings; stored in the OS keychain, not the settings file). New dependency: the `anthropic` package. We write the loop: send the request with the skill text as the system prompt and three tools (`run`, `describe`, `render`; render returns the picture to the model), execute each tool call through `session.handle`, send results back, until the model says it is done. About a day for a working loop; more for polish.
   - **B. A local Claude Code (or other agent) as a subprocess.** The panel starts `claude -p "<request>"` with the session already attached (the window has Tools > Let an assistant connect on for that run) and the skill installed, and shows its output. No key handling and no model loop to write, uses the user's existing subscription. Needs the CLI installed and signed in; progress comes from its streamed JSON, which is less controllable.
   Recommendation: B first as a prototype (about a day, proves the panel), A as the real feature.
2. **The panel.** A dockable panel: a text box, a Send button (Enter), a running log of "what I'm doing" (the code each `run` executed, collapsed by default, plus the model's one-line summary), a Stop button, and "Undo that" (one request may be several `run` steps, so group them: all steps of a request become one undo step, or the panel undoes N steps).
3. **Threads.** The network call and the model loop run off the interface thread; each tool call hops to the interface thread (the same hand-off as `assistant.py`). Stop must cancel between tool calls.
4. **Context about the project.** Start each request by sending `describe()` and a small render, so "the hollow box" can be found without a name; send the current selection, since people point at things ("this face").
5. **Safety and trust.** Code runs in the existing sandbox; show the code that ran; the model cannot save or open files unless the user allows it; cap the number of tool calls and the total tokens per request; show a clear "this sends your model's description and pictures to Anthropic" notice the first time, and never send without an explicit key or sign-in.
6. **Cost and privacy.** Each request costs tokens (a render is an image). Let the user choose the model and a maximum spend per request; offline use is impossible with A.
7. **Testing.** A fake model that returns canned tool calls tests the loop, the panel and undo grouping without a network. A few live checks by hand ("minecart", "make this wall thicker").

## Open questions
- A or B first? (leaning B)
- Do requests see the user's selection and camera view, or only the project?
- One conversation per project (follow-ups like "make them bigger"), kept in the file or discarded on close?
- Can the panel also pick up a photo or sketch (the dog example)? Needs an image paste/drop box and a vision-capable model.

## What was built (option B, 2026-12-01)
- `agent.py` builds the `claude -p ... --output-format stream-json` command (tools limited to `Bash(meshmaster session:*)` and `Read` of the panel's picture folder; step and spend limits; `--resume` for follow-ups; the system prompt is the skill) and parses its output. `agent_panel.py` is a bottom dock: log, request box, Send/Stop, Undo that (undoes the steps the request added), New conversation.
- Tested with a stand-in for `claude` that drives the window through real `meshmaster session` commands, and by hand with the real Claude Code (four wheels under a box).
- Not yet: the assistant settings are only in the settings file; the log does not show the pictures it looked at; undo does not know about edits the person made in between.

## Attaching photos and files (2026-12-24)
Asked for by Lendray, to do things like the Louie and Phoebe figures from inside MeshMaster. `attachments.py`, `attachment_strip.py`.
- **Attach...**, drop on the panel, or paste. Pictures, PDF and plain text, up to 10 files.
- Each file is copied when it is attached. Claude Code reads the copies; through the API they go as content, marked for reuse between steps.
- A script may use an attached photo as `project.add_photo("attached/name.jpg")`, also in a project that was never saved.
- Files wait again above the box only when the conversation does not hold the request.
- Choices made by Claude, easy to change: the 10 files, the size limits, no extra question before sending (attaching is the person's own act), and "Make a model of what the attached files show" when there are no words.
