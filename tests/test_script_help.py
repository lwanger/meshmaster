"""The help list in the Script tool: every call a script can make, with its parameters and what it does."""
from meshmaster import script_help
from meshmaster.project import Project


def by_name():
    return {e.name: e for e in script_help.entries()}


def test_every_call_a_script_could_use_has_an_entry_and_the_window_only_ones_do_not():
    entries = by_name()
    assert {"add_shape", "push_pull", "fillet", "array_around", "split", "boolean", "run_script"} <= set(entries)
    assert not set(entries) & script_help.NOT_FOR_SCRIPTS
    assert not any(n.startswith("_") for n in entries)


def test_an_entry_gives_the_call_as_it_is_written_and_what_it_does():
    entry = by_name()["array_around"]
    assert entry.call.startswith("project.array_around(axis=") and "rise=0.0" in entry.call
    assert "turned about an axis" in entry.summary
    assert "one undo step" in entry.detail


def test_class_level_calls_are_written_on_Project_and_properties_have_no_brackets():
    entries = by_name()
    assert entries["open"].call.startswith("Project.open(")
    assert entries["selection"].call == "project.selection"


def test_the_snippet_to_insert_is_the_call_up_to_its_bracket():
    assert script_help.snippet(by_name()["fillet"]) == "project.fillet("
    assert script_help.snippet(by_name()["selection"]) == "project.selection"


def test_searching_matches_names_and_summaries_without_regard_to_case():
    names = [e.name for e in script_help.search("FILLET")]
    assert "fillet" in names
    assert all(isinstance(e.name, str) for e in script_help.search(""))
    assert len(script_help.search("")) == len(script_help.entries())
    assert "split_face" in [e.name for e in script_help.search("divide a face")]


def test_nothing_in_the_list_is_missing_from_project():
    assert all(hasattr(Project, e.name) for e in script_help.entries() if e.name != "About scripts")


# ---- types, returns, examples and the About entry

def test_every_parameter_of_every_call_has_a_type_shown_in_its_help():
    for entry in script_help.entries():
        for name, kind, _default in entry.params:
            assert kind and kind != "?", f"{entry.name}({name}) has no type"


def test_an_entry_lists_parameter_types_and_says_what_the_call_returns():
    entry = by_name()["array_around"]
    kinds = {name: kind for name, kind, _ in entry.params}
    assert kinds["axis"] == '"x", "y" or "z"' and kinds["count"] == "whole number" and "name" in kinds
    assert "the new copies" in entry.returns
    text = script_help.describe(entry)
    assert "Returns:\n    the new copies" in text
    assert 'axis ("x", "y" or "z"), default \'z\'' in text and "Args:" in text


def test_a_call_taking_models_says_it_takes_a_model_a_list_or_a_name():
    kinds = {n: k for n, k, _ in by_name()["select"].params}
    assert "model, plane or group" in kinds["models"] and "name" in kinds["models"]
    assert "on" in {n for n, _, _ in by_name()["translate"].params}


def test_the_calls_people_start_with_have_an_example_that_runs():
    from meshmaster.project import Project

    for name in ("add_shape", "find", "select", "translate", "split", "boolean", "array_around", "set_view"):
        example = by_name()[name].example
        assert example, f"{name} has no example"
        project = Project.new()
        project.add_shape("box", name="Block")
        project.add_plane("x", 0.0, name="cut")
        project.run_source(example)


def test_about_scripts_comes_first_and_explains_project_names_and_returns():
    first = script_help.search("")[0]
    assert first.name == "About scripts"
    text = script_help.describe(first)
    for word in ("project", "name", "Returns", "on=", "undo"):
        assert word in text
    assert script_help.snippet(first) == ""


def test_a_google_style_docstring_gives_the_descriptions_and_the_returns():
    doc = """Make a thing.

    More about it.

    Args:
        size: how big, in the project unit.
        name: what to call it;
            a number is added if taken.

    Returns:
        the new model.

    Raises:
        ValueError: if the size is zero.
    """
    parts = script_help.parse_docstring(doc)
    assert parts["summary"] == "Make a thing."
    assert parts["args"] == {"size": "how big, in the project unit.", "name": "what to call it; a number is added if taken."}
    assert parts["returns"] == "the new model." and parts["raises"] == ["ValueError: if the size is zero."]
    assert "More about it." in parts["body"]


def test_describe_uses_the_docstring_sections_when_a_call_has_them(monkeypatch):
    entry = script_help.Entry("x", "project.x(size)", "Make a thing.", "", (("size", "number", ""),), "the new model",
                              args={"size": "how big"}, raises=("ValueError: if zero.",))
    text = script_help.describe(entry)
    assert "size (number): how big" in text and "Raises:\n    ValueError: if zero." in text
