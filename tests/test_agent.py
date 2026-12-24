"""Asking Claude Code to change the open project: the command and what it prints."""
import json

from meshmaster import agent


def test_the_command_limits_what_claude_may_do(tmp_path):
    command = agent.build_command(["claude"], tmp_path / "brief.md", tmp_path)
    assert command[:2] == ["claude", "-p"]
    assert command[command.index("--tools") + 1] == "Bash,Read"
    allowed = command[command.index("--allowedTools") + 1:command.index("--add-dir")]
    assert allowed == ["Bash(meshmaster session:*)", f"Read({tmp_path.as_posix()}/**)"]
    assert "Write" not in command[command.index("--tools") + 1]
    assert "--output-format" in command and "stream-json" in command


def test_the_command_stays_short_so_a_long_request_and_the_skill_never_hit_a_length_limit(tmp_path):
    command = agent.build_command(["claude"], tmp_path / "brief.md", tmp_path, session_id="s", model="sonnet")
    assert len(" ".join(command)) < 700
    assert command[command.index("--append-system-prompt-file") + 1] == str(tmp_path / "brief.md")


def test_the_brief_says_which_session_and_carries_the_skill(tmp_path):
    text = agent.brief(tmp_path)
    assert "--session window" in text and tmp_path.as_posix() in text
    assert "Working with MeshMaster" in text and "name: meshmaster" not in text


def test_a_conversation_is_continued_and_a_model_and_limits_are_passed(tmp_path):
    command = agent.build_command(["claude"], tmp_path / "b.md", tmp_path, session_id="abc", model="sonnet",
                                  max_turns=7, budget=0.5)
    assert command[command.index("--resume") + 1] == "abc"
    assert command[command.index("--model") + 1] == "sonnet"
    assert command[command.index("--max-turns") + 1] == "7"
    assert command[command.index("--max-budget-usd") + 1] == "0.5"
    assert "--resume" not in agent.build_command(["claude"], tmp_path / "b.md", tmp_path)


def test_a_quoted_windows_path_in_the_command_loses_its_quotes_and_keeps_its_backslashes():
    words = agent.split_command(r'"C:\Program Files\Python\python.exe" -u "C:\my tools\fake.py"', windows=True)
    assert words == [r"C:\Program Files\Python\python.exe", "-u", r"C:\my tools\fake.py"]
    assert agent.split_command(r"C:\tools\claude.cmd --flag", windows=True) == [r"C:\tools\claude.cmd", "--flag"]
    assert agent.split_command('"/opt/my tools/claude" -x', windows=False) == ["/opt/my tools/claude", "-x"]


def test_the_command_prefix_from_the_settings_text():
    assert agent.command_prefix("python3 -u fake.py") == ["python3", "-u", "fake.py"]
    assert agent.command_prefix("") == ([agent.shutil.which("claude")] if agent.shutil.which("claude") else None)


def line(**data):
    return json.dumps(data)


def test_words_commands_and_failures_are_picked_out_of_the_output():
    said = line(type="assistant", message={"content": [{"type": "text", "text": "Adding wheels."}]})
    ran = line(type="assistant", message={"content": [
        {"type": "tool_use", "name": "Bash", "input": {"command": "meshmaster session run -c 'x'"}}]})
    bad = line(type="user", message={"content": [
        {"type": "tool_result", "content": "line 2: unknown shape", "is_error": True}]})
    fine = line(type="user", message={"content": [{"type": "tool_result", "content": "ok", "is_error": False}]})
    assert agent.parse_line(said) == [agent.Event("say", "Adding wheels.")]
    assert agent.parse_line(ran) == [agent.Event("do", "meshmaster session run -c 'x'")]
    assert agent.parse_line(bad) == [agent.Event("saw", "line 2: unknown shape")]
    assert agent.parse_line(fine) == []


def test_the_result_ends_it_and_carries_the_conversation_id_and_cost():
    done = line(type="result", subtype="success", is_error=False, result="Added four wheels.",
                session_id="s1", total_cost_usd=0.12)
    assert agent.parse_line(done) == [agent.Event("done", "Added four wheels.", "s1", 0.12)]
    out_of_turns = line(type="result", subtype="error_max_turns", is_error=True, session_id="s1")
    assert agent.parse_line(out_of_turns)[0].kind == "failed"


def test_lines_that_are_not_conversation_are_ignored():
    assert agent.parse_line(line(type="system", subtype="init")) == []
    assert agent.parse_line("not json") == []
    assert agent.parse_line(line(type="stream_event")) == []


def test_the_meshmaster_command_is_made_for_the_assistant_whatever_the_path_holds(tmp_path):
    import subprocess
    import sys
    folder = agent.write_shims(tmp_path / "bin")
    assert (folder / "meshmaster.cmd").read_text().startswith("@")
    script = (folder / "meshmaster").read_text()
    assert script.startswith("#!/bin/sh") and "-m meshmaster" in script
    if sys.platform != "win32":
        result = subprocess.run([str(folder / "meshmaster"), "session", "list"], capture_output=True, text=True,
                                env={"PATH": "/usr/bin:/bin", "MESHMASTER_SETTINGS": str(tmp_path / "s.json"),
                                     "HOME": str(tmp_path)})
        assert result.returncode == 0 and "No MeshMaster session is running" in result.stdout, result.stderr


def test_the_shell_path_of_a_windows_folder_is_the_git_bash_form():
    assert agent.shell_path(r"C:\Users\len_w\Temp\bin\meshmaster") == "/c/Users/len_w/Temp/bin/meshmaster"
    assert agent.shell_path("/tmp/x/bin") == "/tmp/x/bin"


def test_the_assistant_may_also_run_the_launcher_by_its_full_path(tmp_path):
    launcher = tmp_path / "bin" / "meshmaster"
    command = agent.build_command(["claude"], tmp_path / "b.md", tmp_path, launcher=launcher)
    allowed = command[command.index("--allowedTools") + 1:command.index("--add-dir")]
    assert f"Bash({agent.shell_path(launcher)} session:*)" in allowed
    assert "Bash(meshmaster session:*)" in allowed
    text = agent.brief(tmp_path, launcher=launcher)
    assert f"{agent.shell_path(launcher)} session --session window" in text


def test_the_code_of_a_run_command_is_found_in_what_the_assistant_typed():
    code = 'project.add_shape("box", name="cart")'
    assert agent.script_code(f"meshmaster session --session window run -c '{code}'") == code
    assert agent.script_code(f'/c/Temp/bin/meshmaster session --session window run -c "x = 1"') == "x = 1"
    heredoc = "meshmaster session --session window run - <<'EOF'\nx = 1\ny = 2\nEOF"
    assert agent.script_code(heredoc) == "x = 1\ny = 2"
    assert agent.script_code("meshmaster session --session window describe") is None
    assert agent.script_code("meshmaster session --session window eval 'len(project.models)'") is None
    assert agent.script_code("ls -la") is None


def test_the_end_report_carries_the_time_and_the_steps():
    line = json.dumps({"type": "result", "subtype": "success", "result": "ok", "session_id": "s",
                       "total_cost_usd": 0.1, "duration_ms": 41500, "num_turns": 7})
    [event] = agent.parse_line(line)
    assert event.seconds == 41.5 and event.turns == 7


def test_a_long_script_is_written_to_a_scripts_folder_and_run_from_there(tmp_path):
    scripts = tmp_path / "scripts"
    command = agent.build_command(["claude"], tmp_path / "b.md", tmp_path, scripts=scripts)
    assert command[command.index("--tools") + 1] == "Bash,Read,Write"
    allowed = command[command.index("--allowedTools") + 1:command.index("--add-dir")]
    assert [rule for rule in allowed if rule.startswith(("Edit", "Write"))] == [f"Edit(/{agent.shell_path(scripts)}/**)"]
    assert command[command.index("--permission-mode") + 1] == "default"  # whatever the person's own settings say
    assert str(scripts) in command[command.index("--add-dir") + 1:]
    text = agent.brief(tmp_path, scripts=scripts)
    assert f"{scripts.as_posix()}/step.py" in text and "heredoc" in text


def test_a_file_that_was_written_and_run_gives_its_code():
    command = "meshmaster session --session window run C:/Temp/scripts/step.py"
    assert agent.script_code(command) is None
    assert agent.script_code(command, {"step.py": "x = 1\ny = 2\n"}) == "x = 1\ny = 2\n"


def test_writing_a_file_is_an_event_with_its_text_and_commands_carry_their_ids():
    write = json.dumps({"type": "assistant", "message": {"content": [{
        "type": "tool_use", "id": "t1", "name": "Write", "input": {"file_path": "C:/T/step.py", "content": "x = 1"}}]}})
    [event] = agent.parse_line(write)
    assert (event.kind, event.text, event.content, event.ref) == ("write", "C:/T/step.py", "x = 1", "t1")
    bash = json.dumps({"type": "assistant", "message": {"content": [{
        "type": "tool_use", "id": "t2", "name": "Bash", "input": {"command": "ls"}}]}})
    assert agent.parse_line(bash)[0].ref == "t2"
    result = json.dumps({"type": "user", "message": {"content": [{
        "type": "tool_result", "tool_use_id": "t2", "content": "boom", "is_error": True}]}})
    assert agent.parse_line(result)[0].ref == "t2"


def test_statements_run_together_with_semicolons_are_put_one_to_a_line():
    one = "project.set_unit('millimeter'); w = 3 * 25.4; box = project.add_shape('box', size=(w, w, w))"
    assert agent.tidy_script(one) == "project.set_unit('millimeter')\nw = 3 * 25.4\nbox = project.add_shape('box', size=(w, w, w))"
    tidy = "# a comment\nx = 1\n\ny = 2\n"
    assert agent.tidy_script(tidy) == tidy  # nothing to fix: left as written
    assert agent.tidy_script("x = (") == "x = ("  # not valid: left as written


def test_the_brief_tells_it_to_change_what_is_there_not_add_beside_it(tmp_path):
    text = agent.brief(tmp_path)
    assert "describe" in text and "project.delete" in text and "next to" in text


def test_the_brief_tells_it_to_ask_about_what_is_vague_before_changing_anything(tmp_path):
    text = agent.brief(tmp_path)
    assert "Ask before you build" in text and "numbered list" in text and "use your suggestions" in text
    assert "Do not ask questions unless" not in text  # the old line, which overrode the guide's questions
    assert "Before you build: ask about what is vague" in text  # the guide's own section is still there


def test_a_numbered_list_of_questions_is_told_from_a_report():
    asked = "A hole in the box. Before I start:\n1. How big? 8 mm (recommended) or 22 mm.\n2. Which face?\n"
    assert agent.asks_questions(asked)
    assert agent.asks_questions("**1.** Size\n   8 mm across, or 22 mm?\n")  # the mark is under the number
    plain = "1. **Diameter:** 8 mm (my recommendation); or 22 mm.\nReply by number, or say \"use your suggestions\"."
    assert agent.asks_questions(plain)  # questions are often written without a question mark
    assert not agent.asks_questions("Made the hole.\n1. Drilled 8 mm.\n2. Rounded the rim.")
    assert not agent.asks_questions("Done. Want anything else?")  # a closing remark is not a list to answer
    assert not agent.asks_questions("")


def test_the_brief_writes_folders_with_forward_slashes_which_the_shell_keeps(tmp_path):
    assert f"render {tmp_path.as_posix()}/look.png" in agent.brief(tmp_path)
