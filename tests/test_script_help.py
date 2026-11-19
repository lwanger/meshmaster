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
    assert "Returns: the new copies" in script_help.describe(entry)
    assert "axis: " in script_help.describe(entry) and "(default 'z')" in script_help.describe(entry)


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
