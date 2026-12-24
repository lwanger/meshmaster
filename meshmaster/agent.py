"""Asking Claude Code, from the window, to change the open project (no Qt).

The window starts the `claude` command-line program for each request, tells it to work on this window's session
with `meshmaster session ...` commands, and shows what it says and does. This module builds that command and reads
what the program prints; the panel that uses it is agent_panel.py.

What the program may do is limited on the command line: it can run `meshmaster session ...` commands and read the
pictures MeshMaster draws for it, and nothing else (no other commands, no other files). Each request is sent to
Anthropic through the person's own Claude Code, so the panel asks before the first one."""
import ast
import json
import os
import re
import shlex
import shutil
from dataclasses import dataclass
from pathlib import Path

SKILL_NAMES = (Path(__file__).resolve().parent / "SKILL.md",  # in an installed copy
               Path(__file__).resolve().parent.parent / "skills" / "meshmaster" / "SKILL.md")  # in the repository

ASKING = """\
Ask before you build. The guide below says what to ask about and how, in its section "Before you build: ask about
what is vague". In this panel: change nothing until the person has answered (you may look first, with describe or a
picture). Reply with one message and stop: a line saying what you understood, one numbered list of every question,
and a last line telling them to answer by number or say "use your suggestions", which means take every
recommendation. They type the answer in the box under your message and it arrives as your next message, so do not
wait for it or ask again inside the same reply. Ask once.
"""

HEADER = """\
You are working inside MeshMaster, a 3D mesh editor. The person has a project open in the MeshMaster window and
has asked you to change it. Everything you do shows up in their window as it happens, and they can press Ctrl+Z.

Work only through shell commands that start with `meshmaster session --session window` (other commands are not
allowed). Send one such command per call: no `cd`, no `&&`, `;` or pipes, or it will be refused. The commands: `run -c 'code'` or `run work.py` (a script on `project`; one undo step), `eval`, `describe`,
`render {pictures}/look.png --view iso` and then Read that picture to look at it, `undo`, `marks {pictures}`
(what the person has drawn on the view now, to show what they mean: it prints the marks and writes pictures to Read;
`render {pictures}/again.png --camera 'JSON'` draws the same view again), and `help words` to
list the calls a script can make (read the help for a call you have not used before). Write pictures only inside
{pictures}. Do not open, new or save the project, and never use --force: it is the person's own work.
The project may already hold models from your earlier requests. Start with `describe`. When asked to change
something that is there, change that model, or delete it (`project.delete(model)`) and build it again; never leave
the old version next to the new one. When you finish, `describe` should show only what the person wants.
Keep to small steps, look at the result as you go, and finish with one or two plain sentences saying what you
changed (or why you could not).

{asking}
What follows is the guide to working with MeshMaster. Where it talks about running `meshmaster --run`, use the
`meshmaster session` commands above instead.

"""


def skill_text():
    """The guide to working with MeshMaster (the assistant skill), without its header block."""
    for path in SKILL_NAMES:
        if path.exists():
            text = path.read_text(encoding="utf-8")
            return text.split("---", 2)[2].strip() if text.startswith("---") else text
    return ""


def shell_path(path):
    """A path the way bash spells it (Git Bash on Windows writes C:\\a\\b as /c/a/b)."""
    text = str(path)
    if len(text) > 2 and text[1] == ":":
        text = text.replace("\\", "/")
    if len(text) > 2 and text[1] == ":" and text[2] == "/":
        text = "/" + text[0].lower() + text[2:]
    return text


def brief(pictures, launcher=None, scripts=None):
    """The system prompt added to Claude Code for a request. pictures is the folder it may draw pictures in;
    launcher is the `meshmaster` script to fall back on when the shell cannot find the command by name."""
    # Forward slashes: the shell it types into eats backslashes.
    text = HEADER.format(pictures=Path(pictures).as_posix(), asking=ASKING)
    if launcher:
        text += (f"If the shell says `meshmaster: command not found`, start the same commands with the full path "
                 f"instead: `{shell_path(launcher)} session --session window describe`. Do not search for the "
                 f"program or try other launchers.\n\n")
    if scripts:
        step = (Path(scripts) / "step.py").as_posix()
        text += (f"For anything longer than a line or two, or with quotes in it, write the script with the Write tool "
                 f"to `{step}` (only that folder may be written) and run it with `meshmaster session --session "
                 f"window run {step}`. Write a new file name (step2.py, ...) for the next script. Never use a "
                 f"heredoc (`<<`), `cat`, `ls` or `cd`; they are refused or waste a step.\n\n")
    return text + skill_text()


def write_shims(folder):
    """Make a `meshmaster` command in folder that runs this same program, so the assistant finds it whatever the
    PATH holds (it runs its commands through a shell of its own, which may not know where MeshMaster is installed).
    Two launchers: a shell script for bash (Git Bash on Windows too) and a .cmd for the Windows prompt."""
    import stat
    import sys
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    python = sys.executable
    script = folder / "meshmaster"
    script.write_text(f'#!/bin/sh\nexec "{Path(python).as_posix()}" -m meshmaster "$@"\n', encoding="utf-8", newline="\n")
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    (folder / "meshmaster.cmd").write_text(f'@"{python}" -m meshmaster %*\r\n', encoding="utf-8", newline="")
    return folder


def split_command(text, windows):
    """The words of a command line. On Windows a backslash is part of a path, not an escape, and the quotes
    around a path with spaces in it mark one word and are not part of it."""
    if not windows:
        return shlex.split(text)
    words = shlex.split(text, posix=False)  # keeps backslashes, but also keeps the quotes
    return [word[1:-1] if len(word) >= 2 and word[0] == word[-1] == '"' else word for word in words]


def command_prefix(setting=""):
    """The words that start Claude Code from the settings text (empty means find `claude` on the PATH), or None
    when it is not installed."""
    if setting.strip():
        return split_command(setting, windows=os.name == "nt")
    found = shutil.which("claude")
    return [found] if found else None


def build_command(prefix, brief_file, pictures, session_id=None, model="", max_turns=30, budget=2.0, launcher=None,
                  scripts=None):
    """The full command (a list of words) that asks Claude Code for one request.

    The request itself is sent on standard input and the instructions are read from brief_file, so the command
    stays short however long they are (Windows refuses a command line over a few thousand characters).
    session_id continues an earlier conversation, so "make them bigger" has something to refer to."""
    command = list(prefix) + [
        "-p", "--output-format", "stream-json", "--verbose",
        "--append-system-prompt-file", str(brief_file),
        "--tools", "Bash,Read",
        "--allowedTools", "Bash(meshmaster session:*)", f"Read({Path(pictures).as_posix()}/**)",
        "--add-dir", str(pictures),
        "--max-turns", str(max_turns), "--max-budget-usd", f"{budget:g}"]
    if launcher:
        at = command.index("--add-dir")
        command[at:at] = [f"Bash({shell_path(launcher)} session:*)"]
    if scripts:
        command[command.index("--tools") + 1] = "Bash,Read,Write"
        command.insert(command.index("--add-dir") + 2, str(scripts))
        # It may save files in this folder and no other. A rule says so ("//" starts a full path in one) and not the
        # acceptEdits mode, which also covers the folder it is started in, and which Claude Code does not follow
        # when MeshMaster itself was started from a Claude session.
        at = command.index("--add-dir")
        command[at:at] = [f"Edit(/{shell_path(scripts)}/**)"]
        command += ["--permission-mode", "default"]
    if model:
        command += ["--model", model]
    if session_id:
        command += ["--resume", session_id]
    return command


@dataclass
class Event:
    """One thing the program reported. kind is "say" (words for the person), "do" (a command it ran), "saw" (what
    that command printed, text is empty unless it failed), "done" (the end: text is its summary) or "failed"."""
    kind: str
    text: str = ""
    session_id: str = ""
    cost: float = 0.0
    seconds: float = 0.0
    turns: int = 0
    tokens: int = 0      # for "done"/"failed" from the API: input plus output tokens used
    ref: str = ""        # which tool call this is (or, for "saw", which one it answers)
    content: str = ""    # for "write": the text of the file
    kept: bool = False   # for "failed": the conversation still holds the request and what came with it


def _command_text(tool_input):
    return (tool_input.get("command") or tool_input.get("file_path") or "").strip()


def parse_line(line):
    """The events in one line of the program's output (a JSON object); lines that are not about the conversation
    give none."""
    try:
        data = json.loads(line)
    except ValueError:
        return []
    kind = data.get("type")
    if kind == "assistant":
        found = []
        for block in data["message"].get("content", []):
            if block.get("type") == "text" and block.get("text", "").strip():
                found.append(Event("say", block["text"].strip()))
            elif block.get("type") == "tool_use":
                given = block.get("input", {})
                if block.get("name") == "Write":
                    found.append(Event("write", str(given.get("file_path", "")), ref=block.get("id", ""),
                                       content=str(given.get("content", ""))))
                else:
                    found.append(Event("do", _command_text(given), ref=block.get("id", "")))
        return found
    if kind == "user":
        blocks = data["message"].get("content", [])
        return [Event("saw", str(block.get("content", ""))[:600], ref=block.get("tool_use_id", ""))
                for block in blocks
                if isinstance(block, dict) and block.get("type") == "tool_result" and block.get("is_error")]
    if kind == "result":
        failed = data.get("is_error") or data.get("subtype", "success") != "success"
        return [Event("failed" if failed else "done", data.get("result") or data.get("subtype", ""),
                      data.get("session_id", ""), float(data.get("total_cost_usd") or 0),
                      float(data.get("duration_ms") or 0) / 1000, int(data.get("num_turns") or 0),
                      kept=str(data.get("subtype", "")).startswith("error_max"))]  # it reached a limit
    return []


def asks_questions(text):
    """Whether what the assistant said is a list of questions for the person: a numbered list, with a question
    mark somewhere or the offer to use its suggestions (a question is often put as "Diameter: 8 mm or 22 mm")."""
    numbered = re.search(r"(?m)^[ \t>*-]*\**\d+[.)]", text) is not None
    return numbered and ("?" in text or "suggestions" in text.lower())


def script_code(command, files=None):
    """The script a `meshmaster session ... run` command ran (given with -c, as a here-document or as a file the
    assistant wrote; files maps file names to their text), or None for any other command."""
    heredoc = re.search(r"<<-?\s*['\"]?(\w+)['\"]?[ \t]*\n(.*?)\n\1[ \t]*$", command, re.S)
    try:
        words = shlex.split(command.split("\n", 1)[0] if heredoc else command)
    except ValueError:
        return None
    if len(words) < 4 or Path(words[0]).name not in ("meshmaster", "meshmaster.cmd") or words[1] != "session":
        return None
    if "run" not in words:
        return None
    rest = words[words.index("run") + 1:]
    if "-c" in rest and rest.index("-c") + 1 < len(rest):
        return rest[rest.index("-c") + 1]
    if heredoc:
        return heredoc.group(2)
    named = [word for word in rest if not word.startswith("-")]
    if files and named:
        return files.get(Path(named[0].replace("\\", "/")).name)
    return None


def tidy_script(code):
    """The script with one statement to a line, when it was written with several joined by semicolons; otherwise
    exactly as it was."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return code
    lines = [node.lineno for node in tree.body]
    if len(lines) == len(set(lines)):
        return code
    return "\n".join(ast.get_source_segment(code, node) or "" for node in tree.body)
