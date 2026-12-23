"""The assistant that works through an Anthropic API key (no Claude Code): the tool loop, with a stand-in client."""
import base64
import json
from types import SimpleNamespace as NS

from meshmaster import agent_api, session
from meshmaster.project import Project

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


def text(words):
    return NS(type="text", text=words)


def call(name, id="t1", **given):
    return NS(type="tool_use", id=id, name=name, input=given)


def reply(*blocks, stop="tool_use", tokens=(100, 20)):
    return NS(content=list(blocks), stop_reason=stop, usage=NS(input_tokens=tokens[0], output_tokens=tokens[1]))


class FakeClient:
    """Answers with the replies it was given, one per request, and remembers what it was asked."""

    def __init__(self, *replies):
        self.replies, self.asked = list(replies), []
        self.messages = self

    def create(self, **kwargs):
        self.asked.append(json.loads(json.dumps(kwargs, default=lambda o: o.__dict__)))
        return self.replies.pop(0)


def host_executor(project, tmp_path):
    host = session.HeadlessHost(project)

    def execute(op, **fields):
        return session.handle(host, {"op": op, **fields})

    return execute


def make(project, tmp_path, *replies, **options):
    client = FakeClient(*replies)
    agent = agent_api.ApiAgent(client, "haiku", host_executor(project, tmp_path), tmp_path, **options)
    events = []
    return agent, client, events


def last_result(client):
    return client.asked[-1]["messages"][-1]["content"][0]


def test_a_script_is_run_and_the_closing_words_come_back(tmp_path):
    project = Project.new()
    agent, client, events = make(project, tmp_path,
                                 reply(text("Making a box."), call("run_script", code="project.add_shape('box', name='b')")),
                                 reply(text("Made a box."), stop="end_turn"))
    agent.ask("make a box", events.append)
    assert [m.name for m in project.models] == ["b"]
    kinds = [e.kind for e in events]
    assert kinds == ["say", "do", "say", "done"]
    assert events[-1].text == "Made a box." and events[-1].turns == 2 and events[-1].tokens == 240
    assert "project.add_shape" in events[1].text
    assert client.asked[0]["model"] == "claude-haiku-5-5"
    assert {t["name"] for t in client.asked[0]["tools"]} >= {"run_script", "describe", "render", "undo"}
    assert last_result(client)["type"] == "tool_result" and not last_result(client).get("is_error")


def test_a_failed_script_is_reported_to_the_model_and_to_the_person(tmp_path):
    project = Project.new()
    agent, client, events = make(project, tmp_path,
                                 reply(call("run_script", code="project.add_shape('nonsense')")),
                                 reply(text("Sorry."), stop="end_turn"))
    agent.ask("x", events.append)
    assert project.models == []
    assert last_result(client)["is_error"] is True and "nonsense" in last_result(client)["content"]
    assert any(e.kind == "saw" and "nonsense" in e.text for e in events)


def test_describe_returns_the_project_as_text(tmp_path):
    project = Project.new()
    project.add_shape("box", name="seen")
    agent, client, events = make(project, tmp_path, reply(call("describe")), reply(text("ok"), stop="end_turn"))
    agent.ask("x", events.append)
    assert "seen" in last_result(client)["content"]


def test_render_gives_the_model_a_picture(tmp_path, monkeypatch):
    project = Project.new()
    project.add_shape("box")
    seen = {}

    def render(path, **kwargs):
        seen.update(kwargs, path=path)
        open(path, "wb").write(PNG)

    monkeypatch.setattr(project, "render", lambda path, view="iso", size=(800, 600), models=None, perspective=True:
                        render(path, view=view))
    agent, client, events = make(project, tmp_path, reply(call("render", view="front")), reply(text("ok"), stop="end_turn"))
    agent.ask("x", events.append)
    image = last_result(client)["content"][0]
    assert image["type"] == "image" and image["source"]["media_type"] == "image/png"
    assert base64.b64decode(image["source"]["data"]) == PNG
    assert seen["view"] == "front" and str(seen["path"]).startswith(str(tmp_path))


def test_the_script_reference_is_answered_without_the_project(tmp_path):
    agent, client, events = make(Project.new(), tmp_path, reply(call("script_reference", search="fillet")),
                                 reply(text("ok"), stop="end_turn"))
    agent.ask("x", events.append)
    assert "fillet" in last_result(client)["content"].lower()


def test_undo_takes_back_the_last_step(tmp_path):
    project = Project.new()
    project.run_source("project.add_shape('box')")
    agent, client, events = make(project, tmp_path, reply(call("undo")), reply(text("ok"), stop="end_turn"))
    agent.ask("x", events.append)
    assert project.models == []


def test_an_unknown_tool_is_an_error_for_the_model_not_a_crash(tmp_path):
    agent, client, events = make(Project.new(), tmp_path, reply(call("format_disk")), reply(text("ok"), stop="end_turn"))
    agent.ask("x", events.append)
    assert last_result(client)["is_error"] is True


def test_a_follow_up_continues_the_conversation(tmp_path):
    agent, client, events = make(Project.new(), tmp_path, reply(text("one"), stop="end_turn"),
                                 reply(text("two"), stop="end_turn"))
    agent.ask("first", events.append)
    agent.ask("second", events.append)
    roles = [m["role"] for m in client.asked[1]["messages"]]
    assert roles == ["user", "assistant", "user"]
    assert client.asked[1]["messages"][0]["content"] == "first"
    assert client.asked[1]["messages"][2]["content"] == "second"


def test_the_step_limit_ends_a_runaway(tmp_path):
    forever = [reply(call("describe", id=f"t{i}")) for i in range(10)]
    agent, client, events = make(Project.new(), tmp_path, *forever, max_steps=3)
    agent.ask("x", events.append)
    assert events[-1].kind == "failed" and "3 steps" in events[-1].text
    assert len(client.asked) == 3


def test_the_token_limit_ends_a_costly_request(tmp_path):
    big = [reply(call("describe", id=f"t{i}"), tokens=(60_000, 1000)) for i in range(10)]
    agent, client, events = make(Project.new(), tmp_path, *big, max_tokens=100_000)
    agent.ask("x", events.append)
    assert events[-1].kind == "failed" and "tokens" in events[-1].text


def test_stopping_ends_it_before_the_next_step(tmp_path):
    agent, client, events = make(Project.new(), tmp_path, reply(call("describe")), reply(text("never"), stop="end_turn"))
    flag = {"stop": False}

    def watch(event):
        events.append(event)
        if event.kind == "do":
            flag["stop"] = True

    agent.ask("x", watch, cancelled=lambda: flag["stop"])
    assert events[-1].kind == "failed" and "Stopped" in events[-1].text
    assert len(client.asked) == 1


def test_an_error_from_the_service_is_shown_with_a_hint_for_a_bad_key(tmp_path):
    class Refusing:
        messages = None

        def create(self, **kwargs):
            raise RuntimeError("401 authentication_error: invalid x-api-key")

    Refusing.messages = Refusing()
    agent = agent_api.ApiAgent(Refusing.messages and Refusing(), "sonnet", lambda *a, **k: {}, tmp_path)
    events = []
    agent.ask("x", events.append)
    assert events[-1].kind == "failed" and "authentication" in events[-1].text


def test_model_names_map_to_ids_and_other_names_pass_through():
    assert agent_api.model_id("haiku") == "claude-haiku-5-5"
    assert agent_api.model_id("claude-sonnet-4-5") == "claude-sonnet-4-5"
    assert agent_api.model_id("") == agent_api.model_id("haiku")


def test_the_system_prompt_is_the_guide_and_is_cached(tmp_path):
    agent, client, events = make(Project.new(), tmp_path, reply(text("ok"), stop="end_turn"))
    agent.ask("x", events.append)
    system = client.asked[0]["system"]
    assert "MeshMaster" in system[0]["text"] and system[0]["cache_control"] == {"type": "ephemeral"}


def test_the_system_prompt_tells_it_to_ask_about_what_is_vague(tmp_path):
    agent, client, events = make(Project.new(), tmp_path, reply(text("ok"), stop="end_turn"))
    agent.ask("x", events.append)
    system = client.asked[0]["system"][0]["text"]
    assert "Ask before you build" in system and "Do not ask questions unless" not in system


def thinking(signature="sig"):
    return NS(type="thinking", thinking="", signature=signature)


def test_thinking_goes_back_unchanged_and_is_not_shown(tmp_path):
    project = Project.new()
    agent, client, events = make(project, tmp_path,
                                 reply(thinking("a"), NS(type="redacted_thinking", data="x"),
                                       call("run_script", code="project.add_shape('box', name='b')")),
                                 reply(thinking("b"), text("Made a box."), stop="end_turn"),
                                 reply(text("ok"), stop="end_turn"))
    agent.ask("make a box", events.append)
    agent.ask("thanks", events.append)
    assert [m.name for m in project.models] == ["b"]
    assert [e.kind for e in events] == ["do", "say", "done", "say", "done"]
    first, second = client.asked[2]["messages"][1]["content"], client.asked[2]["messages"][3]["content"]
    assert first[:2] == [{"type": "thinking", "thinking": "", "signature": "a"}, {"type": "redacted_thinking", "data": "x"}]
    assert second[0]["signature"] == "b"


def test_a_script_that_was_cut_off_is_not_run(tmp_path):
    project = Project.new()
    agent, client, events = make(project, tmp_path,
                                 reply(call("run_script", code="project.add_shape('box')"), stop="max_tokens"),
                                 reply(text("Shorter now."), stop="end_turn"))
    agent.ask("x", events.append)
    assert project.models == []
    assert last_result(client)["is_error"] is True and "cut off" in last_result(client)["content"]
    assert events[-1].kind == "done"


def test_a_reply_cut_off_or_declined_is_not_reported_as_done(tmp_path):
    for stop, words in (("max_tokens", "cut off"), ("refusal", "declined")):
        agent, client, events = make(Project.new(), tmp_path, reply(stop=stop), reply(text("ok"), stop="end_turn"))
        agent.ask("x", events.append)
        assert events[-1].kind == "failed" and words in events[-1].text
        agent.ask("again", events.append)  # the conversation can go on
        assert events[-1].kind == "done" and all(m["content"] for m in client.asked[1]["messages"])


def test_a_declined_reply_runs_nothing_and_leaves_no_unanswered_call(tmp_path):
    project = Project.new()
    agent, client, events = make(project, tmp_path,
                                 reply(call("run_script", code="project.add_shape('box')"), stop="refusal"),
                                 reply(text("ok"), stop="end_turn"))
    agent.ask("x", events.append)
    agent.ask("again", events.append)
    assert project.models == [] and events[-1].kind == "done"
    assert [m["role"] for m in client.asked[1]["messages"]] == ["user", "user"]
