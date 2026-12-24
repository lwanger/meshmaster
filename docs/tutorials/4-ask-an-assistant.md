# Tutorial 4: Ask an assistant

Instead of choosing tools, you can describe what you want and let an AI assistant do it in the window you are looking at. You watch the changes appear, and you can undo them. This tutorial builds a small block with a hole and engraved text from one sentence, then changes it with a second.

## What you need

The assistant is [Claude Code](https://claude.com/claude-code), which you install once and sign in to. MeshMaster starts it for you; you never type a command. If MeshMaster says Claude Code was not found, install it, sign in, and restart MeshMaster. (No Claude Code? In **Edit > Preferences > Assistant** you can choose **Anthropic API with my own key** instead; see [docs/ai.md](../ai.md).)

## 1. Open the Assistant panel

Any of these opens a panel at the bottom of the window with the cursor in its box:

- the speech-bubble button in the tool column on the left (below Add text),
- the **Enter a prompt** button on the empty start screen,
- **Tools > Ask an assistant...**

The first time you send a request, MeshMaster tells you what is sent: your request, and descriptions and pictures of your model, go to Anthropic through your own Claude Code. The assistant can only run MeshMaster's own `meshmaster session` commands and look at the pictures MeshMaster draws for it. Choose Continue.

## 2. Ask for something

Type this and press Enter (Shift+Enter starts a new line):

> Add a 3 inch wide, 2 inch deep, 1.5 inch tall block. Put a round hole in the top, a third of the way along the X axis, 0.5 inch across. Engrave "AM" on the front face and "PM" on the back.

The panel shows what the assistant says and the commands it runs, and the block grows in the window. When it finishes it says what it made, and anything it had to guess (here, which size the hole should be if you did not say).

## 3. Change it

Ask for the next change in the same box, in plain words: "Make the hole twice as wide." "Round the top edges by 2 mm." It remembers what you were doing, so you can refer to "the hole" or "it".

If something is selected in the window, the assistant is told, so "make this taller" works.

You can also show it. Tick **Tools > Mark up**, press **Mark up** in the panel, choose **Circle** in the bottom corner of the view, and drag across the hole. Type "bigger" in the small box that appears and press Enter. Then press **Send** in the panel: the marks are enough, you need not type anything else. **Arrow** points at a spot and **Pen** draws freely. More in [Showing what you mean](../ai.md#showing-what-you-mean-mark-up).

To have something made from photos, press **Attach...** (or drop the photos on the panel, or paste a picture), then say what you want: "Make a cartoon figure of this dog, about 60 mm tall." More in [Attaching photos and files](../ai.md#attaching-photos-and-files).

## 4. Undo, stop and start again

- **Undo that** takes back everything the last request did, however many steps it took. Ctrl+Z also works, one step at a time.
- **Stop** ends a request in progress. What it has already changed stays; use Undo that to remove it.
- **New conversation** makes the assistant forget the earlier requests.
- When a request leaves something open (how big a hole is, which face it goes into), the assistant changes nothing and asks first: one numbered list of questions, each with example answers and its recommendation. Type your answers in the same box, by number ("1. 8 mm 2. the top") or in your own words, and press Enter; or press **Use suggestions** to take every recommendation. To skip the questions, say so in the request ("don't ask, use your best guess").
- You can type the next request while the assistant is working; it is sent when you press Send after the current one finishes. A moving bar and a running clock show that it is working, and the end shows the cost, the number of steps and the time taken.
- **Show details** (below the box) also shows the commands it runs and what they print. Off, you see only what it says.
- The model list picks which Claude model does the work. Haiku, the default, answers fastest and costs least; larger ones (Opus) handle harder shapes. Most of the wait is the model thinking between steps, so the model matters more than anything else.
- **Export** saves the conversation as Markdown, HTML or text (the commands are included when Show details is on), or the steps that worked as one script you can run again (steps that failed or that you undid are left out). Longer scripts are written by the assistant to a file in its own temporary work folder and run from there; that folder is the only place it may write.

## Tips for good requests

- Give sizes and units: "3 inch", "40 mm". If you leave something important out (how big a hole is, which face it goes in), it asks first, with suggested answers you can pick from.
- You can speak a request instead of typing it: on Windows, click in the box and press **Win+H**. See [Speaking a request](../ai.md#speaking-a-request) for macOS and Linux.
- Say where things go: "a third of the way along X", "centered on the top face", "on the front face".
- Ask for one thing at a time when it gets complicated, and look at the result between requests.
- A request can be long. Say everything you know about the part.
- It can only do what MeshMaster can do. If something cannot be done as written, it builds the closest version and tells you what it changed.

## Limits and cost

Each request uses your Claude Code plan or credits, and has a limit on steps and spend (set in **Edit > Preferences > Assistant**). It needs the internet. The model is built by scripts, which run in the same locked-down Python as any [script](3-scripting.md): they cannot reach your files or the network.

## More

[Using an AI assistant with MeshMaster](../ai.md) covers the same thing from a shell, an MCP server for chat apps, and sessions that stay open with no window.
