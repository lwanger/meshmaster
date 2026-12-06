"""The MCP server: lets a chat client (no shell) drive a MeshMaster project."""
import asyncio

import pytest

pytest.importorskip("mcp")

from mcp import Client  # noqa: E402

from meshmaster import mcp_server, session  # noqa: E402
from meshmaster.project import Project  # noqa: E402


class FakeWindowHost(session.HeadlessHost):
    kind = "window"


@pytest.fixture
def target():
    target = mcp_server.Target()
    yield target
    target.close()


def call(target, tool, **arguments):
    """Call a tool through a real MCP client connected in memory. Returns the result."""
    async def go():
        async with Client(mcp_server.build_server(target)) as client:
            return await client.call_tool(tool, arguments)
    return asyncio.run(go())


def text_of(result):
    return "\n".join(part.text for part in result.content if part.type == "text")


def test_the_tools_are_listed(target):
    async def go():
        async with Client(mcp_server.build_server(target)) as client:
            return {tool.name for tool in (await client.list_tools()).tools}
    names = asyncio.run(go())
    assert {"run_script", "evaluate", "describe_project", "render_view", "undo", "redo", "open_project",
            "new_project", "save_project", "script_reference", "session_info"} <= names


def test_with_no_session_the_server_keeps_its_own_project_open(target):
    assert "headless" in text_of(call(target, "session_info"))
    assert not call(target, "run_script", code='project.add_shape("box", name="b")').is_error
    assert '"name": "b"' in text_of(call(target, "describe_project"))
    # and the project stays between calls, so an assistant can work in steps
    assert text_of(call(target, "evaluate", code="len(project.models)")).strip() == "1"


def test_a_window_session_is_preferred_to_a_headless_one(target):
    other = session.SessionServer(session.HeadlessHost(Project.new())).start()
    window_project = Project.new()
    window = session.SessionServer(FakeWindowHost(window_project)).start()
    try:
        assert "window" in text_of(call(target, "session_info"))
        call(target, "run_script", code='project.add_shape("box", name="in the window")')
        assert [m.name for m in window_project.models] == ["in the window"]
        assert other.host.project.models == []
    finally:
        window.stop()
        other.stop()


def test_a_failing_script_is_an_error_that_names_the_line(target):
    result = call(target, "run_script", code='x = 1\nproject.add_shape("blob")')
    assert result.is_error and "line 2" in text_of(result)
    assert '"models": []' in text_of(call(target, "describe_project"))


def test_undo_and_redo(target):
    call(target, "run_script", code='project.add_shape("box")')
    call(target, "undo")
    assert '"models": []' in text_of(call(target, "describe_project"))
    call(target, "redo")
    assert '"models": []' not in text_of(call(target, "describe_project"))


def test_render_view_gives_a_picture(target):
    call(target, "run_script", code='project.add_shape("box")')
    result = call(target, "render_view", view="front", width=200, height=150)
    assert not result.is_error
    assert [part for part in result.content if part.type == "image"]


def test_save_and_open_with_unsaved_work_protected(target, tmp_path):
    call(target, "run_script", code='project.add_shape("box", name="keep")')
    refused = call(target, "new_project")
    assert refused.is_error and "unsaved" in text_of(refused)
    path = str(tmp_path / "kept.meshmaster")
    assert not call(target, "save_project", path=path).is_error
    assert not call(target, "new_project").is_error
    assert not call(target, "open_project", path=path).is_error
    assert '"name": "keep"' in text_of(call(target, "describe_project"))


def test_script_reference_lists_and_searches(target):
    listing = text_of(call(target, "script_reference"))
    assert "project.add_shape" in listing and "fillet" in listing
    detail = text_of(call(target, "script_reference", search="fillet"))
    assert "fillet" in detail and "Args" in detail
    assert "No script call matches" in text_of(call(target, "script_reference", search="zzzz"))


def test_the_server_tells_the_assistant_how_to_work(target):
    async def go():
        async with Client(mcp_server.build_server(target)) as client:
            return client.instructions
    instructions = asyncio.run(go())
    assert "script_reference" in instructions and "render_view" in instructions


def test_it_works_over_stdio_as_a_chat_client_would_run_it():
    import os
    import sys
    from mcp import StdioServerParameters

    async def go():
        # The whole environment goes along, so the server reads this test's private settings (see conftest). The
        # MCP client passes on only a few variables by default: without this the server looked in the real
        # settings folder, found a MeshMaster window the person had open, and added the cone to their project.
        params = StdioServerParameters(command=sys.executable, args=["-m", "meshmaster.mcp_server"],
                                       env=dict(os.environ))
        async with Client(params) as client:
            await client.call_tool("run_script", {"code": 'project.add_shape("cone", name="c")'})
            return (await client.call_tool("describe_project", {})).content[0].text
    assert '"name": "c"' in asyncio.run(go())


def test_a_window_opened_later_is_used_as_soon_as_it_is_there_and_dropped_when_it_goes(target):
    assert "headless" in text_of(call(target, "session_info"))  # nothing else is running: its own project
    call(target, "run_script", code='project.add_shape("box", name="own")')
    window_project = Project.new()
    window = session.SessionServer(FakeWindowHost(window_project)).start()
    try:
        assert "window" in text_of(call(target, "session_info"))
        call(target, "run_script", code='project.add_shape("box", name="in the window")')
        assert [m.name for m in window_project.models] == ["in the window"]
    finally:
        window.stop()
    assert "headless" in text_of(call(target, "session_info"))  # the window closed: back to its own project
    assert text_of(call(target, "evaluate", code="len(project.models)")).strip() == "1"  # still has "own"


def test_a_chosen_session_is_not_replaced_by_a_window(tmp_path):
    target = mcp_server.Target(selector="headless")
    window = session.SessionServer(FakeWindowHost(Project.new())).start()
    try:
        assert "headless" in text_of(call(target, "session_info"))
    finally:
        window.stop()
        target.close()
