"""Every call a script can make is written the same way: PEP 484 annotations and a Google-style docstring
(summary, Args for each parameter, Returns, optionally Raises and Example). This test fails for a call that
is not, so the help and docs/scripts.md can rely on it."""
import inspect
import typing

import pytest

from meshmaster import script_help
from meshmaster.project import Project


def calls():
    found = []
    for name in sorted(n for n in dir(Project) if not n.startswith("_") and n not in script_help.NOT_FOR_SCRIPTS):
        raw = inspect.getattr_static(Project, name)
        if isinstance(raw, property):
            found.append((name, raw.fget))
        elif isinstance(raw, (classmethod, staticmethod)):
            found.append((name, inspect.unwrap(raw.__func__)))
        elif callable(raw):
            found.append((name, inspect.unwrap(raw)))
    return found


@pytest.mark.parametrize("name,function", calls(), ids=[n for n, _ in calls()])
def test_a_call_is_annotated_and_documented(name, function):
    hints = typing.get_type_hints(function, include_extras=True)
    parameters = [p for p in inspect.signature(function).parameters.values()
                  if p.name not in ("self", "cls", "on")]
    missing = [p.name for p in parameters if p.name not in hints]
    assert not missing, f"{name}: parameters without a type: {missing}"
    assert "return" in hints, f"{name}: no return type (write -> None if it returns nothing)"

    doc = inspect.getdoc(function)
    assert doc, f"{name}: no docstring"
    parsed = script_help.parse_docstring(doc)
    assert parsed["summary"].endswith("."), f"{name}: the first line should be a sentence ending in a period"
    undocumented = [p.name.lstrip("*") for p in parameters if p.name.lstrip("*") not in parsed["args"]]
    assert not undocumented, f"{name}: Args is missing {undocumented}"
    if hints["return"] is not type(None):
        assert parsed["returns"], f"{name}: no Returns section"
