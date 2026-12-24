"""Asking Claude, through the person's own Anthropic API key, to change the open project (no Qt).

The same job as agent.py (Claude Code as a subprocess), without needing Claude Code installed: this module runs
the conversation itself. The model is offered six tools: run_script, describe, render (it gets the picture
back), marks (what the person drew on the view), undo and script_reference. Each tool call goes to `execute`, which the window runs on its interface thread
through the same session operations the command line uses, so a run is one undo step and a failed one changes
nothing. A request is limited by a number of steps and a number of tokens."""
import base64
import json
from pathlib import Path

from meshmaster import attachments, marks, script_help
from meshmaster.agent import ASKING, Event, skill_text

MODEL_IDS = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-6", "opus": "claude-opus-5-6"}
MAX_REPLY_TOKENS = 16_000  # the model's thinking counts too, so a long script needs room

HEADER = """\
You are working inside MeshMaster, a 3D mesh editor. The person has a project open in the MeshMaster window and has
asked you to change it. Everything you do shows up in their window as it happens, and they can undo it.

The person can draw on the view to show what they mean; their marks come with the request, as pictures and data.

You have these tools: run_script (Python on `project`; one undo step; a failed script changes nothing and names the
line), describe (the project as data), render (a picture, which you then see), marks (what the person
has drawn on the view now), undo, and script_reference (find
the calls a script can make and their arguments; read the help for a call you have not used before).
Do not guess call names. Keep to small steps and look at the result as you go.

The project may already hold models from your earlier requests. Start with describe. When asked to change something
that is there, change that model, or delete it (project.delete(model)) and build it again; never leave the old
version next to the new one. When you finish, describe should show only what the person wants.
Finish with one or two plain sentences saying what you changed (or why you could not).

""" + ASKING + """
What follows is the guide to working with MeshMaster. Where it talks about running `meshmaster --run` or
`meshmaster session` commands, use the tools above instead.

"""

TOOLS = [
    {"name": "run_script", "description": "Run a script on `project` as one undo step. A failed script changes nothing.",
     "input_schema": {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]}},
    {"name": "describe", "description": "The project as data: models with sizes and volumes, groups, planes, the selection.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "render", "description": "A picture of the project, which you will see.",
     "input_schema": {"type": "object", "properties": {"view": {
         "type": "string", "enum": ["iso", "front", "back", "left", "right", "top", "bottom", "sheet"]},
         "camera": {"type": "object", "description": "Draw from exactly here instead of from a view: the \"camera\" of "
                                                     "a view the person marked."}}}},
    {"name": "marks", "description": "What the person has drawn on the view now: pictures, and the models and points "
                                     "under each mark. Marks sent with a request come with it already.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "undo", "description": "Take back the last step.", "input_schema": {"type": "object", "properties": {}}},
    {"name": "script_reference", "description": "List the calls a script can make; with a search word, give the full "
                                                "help for the matching calls.",
     "input_schema": {"type": "object", "properties": {"search": {"type": "string"}}}},
]


def model_id(name):
    """The API's model id for a short name (haiku, sonnet, opus); any other name is already an id."""
    return MODEL_IDS.get(name or "haiku", name)


def system_blocks():
    """The instructions, marked so the service can reuse them between steps instead of reading them again."""
    return [{"type": "text", "text": HEADER + skill_text(), "cache_control": {"type": "ephemeral"}}]


class ApiAgent:
    """One conversation. `execute(op, **fields)` runs a session operation and returns its reply (a dict with "ok");
    pictures is a folder it may write render pictures in."""

    def __init__(self, client, model, execute, pictures, max_steps=30, max_tokens=400_000):
        self.client, self.model, self.execute, self.pictures = client, model_id(model), execute, Path(pictures)
        self.max_steps, self.max_tokens = max_steps, max_tokens
        self.messages = []
        self.system = system_blocks()  # kept as it is for the whole conversation: the model's thinking is tied to it
        self._pictures_made = 0

    def ask(self, request, emit, cancelled=lambda: False, pictures=(), attached=()):
        """Do one request, telling emit about each thing said and done (agent.Event); the last event is "done" or
        "failed". pictures: PNG files that go with the request. attached: files the person attached to it
        (attachments.Attachment)."""
        import time

        content = request
        if attached:  # the service takes only a few marks of what to reuse, so only the newest files carry one
            for message in self.messages:
                if message["role"] == "user" and isinstance(message["content"], list):
                    for part in message["content"]:
                        part.pop("cache_control", None)
        if pictures or attached:
            content = [*attachments.blocks(attached), *map(_image, pictures), {"type": "text", "text": request}]
        self.messages.append({"role": "user", "content": content})
        started, tokens, last_text = time.monotonic(), 0, ""
        for step in range(1, self.max_steps + 1):
            if cancelled():
                self._forget_if_unanswered(step)
                return emit(Event("failed", "Stopped.", tokens=tokens, turns=step - 1, kept=step > 1))
            try:
                response = self.client.messages.create(model=self.model, max_tokens=MAX_REPLY_TOKENS,
                                                       system=self.system, tools=TOOLS, messages=self.messages)
            except Exception as error:  # the service refused or could not be reached
                self._forget_if_unanswered(step)
                return emit(Event("failed", f"{type(error).__name__}: {error}", tokens=tokens, turns=step - 1,
                                  kept=step > 1))
            tokens += response.usage.input_tokens + response.usage.output_tokens
            if response.stop_reason == "refusal":  # what it began to say or do is left out, and nothing is run
                return emit(Event("failed", "Claude declined this request. Try wording it differently.",
                                  seconds=time.monotonic() - started, turns=step, tokens=tokens, kept=True))
            if response.content:
                # Sent back exactly as it came: the service refuses a reply whose thinking blocks were left out.
                self.messages.append({"role": "assistant", "content": response.content})
            results = []
            cut_off = response.stop_reason == "max_tokens"
            for block in response.content:
                if block.type == "text" and block.text.strip():
                    last_text = block.text.strip()
                    emit(Event("say", last_text))
                elif block.type == "tool_use":
                    results.append(self._cut_off(block) if cut_off else self._use(block, emit))
            spent = {"seconds": time.monotonic() - started, "turns": step, "tokens": tokens}
            if cut_off and not results:
                return emit(Event("failed", "The reply was too long and was cut off. Try asking for less at a time.",
                                  kept=True, **spent))
            if not results:
                return emit(Event("done", last_text, **spent))
            self.messages.append({"role": "user", "content": results})
            if tokens > self.max_tokens:
                return emit(Event("failed", f"It used more than {self.max_tokens} tokens and was stopped.",
                                  seconds=time.monotonic() - started, turns=step, tokens=tokens, kept=True))
        emit(Event("failed", f"It took more than {self.max_steps} steps and was stopped.",
                   seconds=time.monotonic() - started, turns=self.max_steps, tokens=tokens, kept=True))

    def _forget_if_unanswered(self, step):
        """Take a request that never got an answer out of the conversation: sent again, it would be there twice, and
        a file the service refuses would make every later request fail too."""
        if step == 1:
            self.messages.pop()

    # ---- one tool call ----------------------------------------------------------------

    def _use(self, block, emit):
        given = dict(block.input)
        shown = given.get("code") or " ".join(f"{k}={v}" for k, v in given.items())
        emit(Event("do", f"{block.name}" + (f"\n{shown}" if shown else ""), ref=block.id))
        try:
            content = self._run_tool(block.name, given)
            failed = False
        except _ToolFailed as error:
            content, failed = str(error), True
            emit(Event("saw", content[:600], ref=block.id))
        result = {"type": "tool_result", "tool_use_id": block.id, "content": content}
        if failed:
            result["is_error"] = True
        return result

    def _cut_off(self, block):
        """The answer to a tool call that was cut off partway, which is not run: half a script is not what was meant."""
        return {"type": "tool_result", "tool_use_id": block.id, "is_error": True,
                "content": "Not run: your reply was too long and was cut off. Send a shorter script, in several steps."}

    def _run_tool(self, name, given):
        if name == "script_reference":
            return script_help.reference(given.get("search"))
        if name == "run_script":
            reply = self._ask("run", code=given.get("code", ""))
            return "Done." + (f" It printed:\n{reply['output']}" if reply.get("output") else "")
        if name == "describe":
            return json.dumps(self._ask("describe")["describe"], indent=1)
        if name == "undo":
            self._ask("undo")
            return "Undone."
        if name == "render":
            self._pictures_made += 1
            path = self.pictures / f"look{self._pictures_made}.png"
            extra = {"camera": given["camera"]} if given.get("camera") else {}
            self._ask("render", path=str(path), view=given.get("view", "iso"), size=[800, 600], **extra)
            return [_image(path)]
        if name == "marks":
            report = self._ask("marks", folder=str(self.pictures / "marks"))["marks"]
            if not report["views"]:
                return "Nothing is drawn on the view now."
            return [*map(_image, marks.picture_files(report)),
                    {"type": "text", "text": marks.explain(report, files=False)}]
        raise _ToolFailed(f"There is no tool called {name!r}.")

    def _ask(self, op, **fields):
        reply = self.execute(op, **fields)
        if not reply.get("ok"):
            raise _ToolFailed(reply.get("error", "failed"))
        return reply


def _image(path):
    data = base64.b64encode(Path(path).read_bytes()).decode()
    return {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}}


class _ToolFailed(Exception):
    pass
