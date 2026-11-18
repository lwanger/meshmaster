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
    assert all(hasattr(Project, e.name) for e in script_help.entries())
