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
    assert "positions" in entry.detail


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
    assert "new copies" in entry.returns
    text = script_help.describe(entry)
    assert "Returns:\n    The new copies" in text
    assert 'axis ("x", "y" or "z"), default \'z\'' in text and "Args:" in text


def test_a_call_taking_models_says_it_takes_a_model_a_list_or_a_name():
    kinds = {n: k for n, k, _ in by_name()["select"].params}
    assert "model, plane or group" in kinds["items"] and "name" in kinds["items"]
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


# ---- the tree, and a filter that reads the whole help text

def labels(nodes):
    return [n.label for n in nodes]


def leaves(nodes):
    for node in nodes:
        if node.entry is not None:
            yield node
        yield from leaves(node.children)


def test_the_top_of_the_tree_is_about_then_the_objects_a_script_works_with():
    top = script_help.tree()
    assert labels(top) == ["About scripts", "project", "model", "plane", "group"]
    assert top[0].entry.name == "About scripts" and not top[0].children


def test_project_holds_every_call_once_in_sections_taken_from_the_doc():
    project = script_help.tree()[1]
    assert "Selecting" in labels(project.children) and "Making models" in labels(project.children)
    names = [n.entry.name for n in leaves(project.children)]
    assert sorted(names) == sorted(e.name for e in script_help.entries() if e.name != "About scripts")
    assert len(names) == len(set(names))


def test_model_plane_and_group_list_what_can_be_read_from_them():
    top = {n.label: n for n in script_help.tree()}
    model = {n.entry.name: n.entry for n in leaves(top["model"].children)}
    assert {"name", "size", "center", "bounds", "volume", "triangle_count", "hidden", "visible",
            "wireframe"} <= set(model)
    assert model["size"].call == "model.size" and model["size"].returns and model["size"].summary
    assert {"name", "origin", "normal"} <= {n.entry.name for n in leaves(top["plane"].children)}
    assert {"name", "members", "size", "center", "bounds"} <= {n.entry.name for n in leaves(top["group"].children)}


def test_every_listed_member_exists_on_the_real_object():
    from meshmaster.project import Project

    project = Project.new()
    box = project.add_shape("box")
    plane = project.add_plane("x", 0.0)
    group = project.group([box])
    real = {"model": box, "plane": plane, "group": group}
    for node in script_help.tree()[2:]:
        for leaf in leaves(node.children):
            assert hasattr(real[node.label], leaf.entry.name), f"{node.label}.{leaf.entry.name}"


def test_the_filter_finds_a_word_anywhere_in_the_help_text_not_only_the_name():
    found = [e.name for e in script_help.search("hide")]
    assert "set_appearance" in found
    assert "set_appearance" in [e.name for e in script_help.search("wireframe")]
    assert "split" in [e.name for e in script_help.search("pegs dovetail")]  # every word, anywhere


def test_a_name_match_comes_before_a_match_in_the_text():
    found = [e.name for e in script_help.search("fillet")]
    assert found[0] == "fillet"


def test_filtering_the_tree_keeps_matching_leaves_and_the_branches_above_them():
    top = script_help.tree("wireframe")
    assert "project" in labels(top) and "model" in labels(top)
    assert "plane" not in labels(top)
    names = {n.entry.name for n in leaves(top)}
    assert "set_appearance" in names and "wireframe" in names and "fillet" not in names
    assert script_help.tree("zzzzqq") == []
