from typing import Literal, Optional

from meshmaster import api_types as t


def test_plain_types_are_said_in_words():
    assert t.words(float) == "number" and t.words(int) == "whole number" and t.words(str) == "text"
    assert t.words(bool) == "true or false"


def test_optional_adds_none():
    assert t.words(Optional[float]) == "number, or None"
    assert t.words(Optional[str]) == "text, or None"


def test_a_literal_lists_its_choices():
    assert t.words(Literal["both", "above", "below"]) == '"both", "above" or "below"'
    assert t.words(t.Axis) == '"x", "y" or "z"'


def test_an_alias_says_its_own_wording():
    assert t.words(t.Items) == "model, plane or group, a name or pattern, or a list of them"
    assert t.words(Optional[t.Item]) == "model, plane or group, or its name or pattern, or None"
    assert t.words(t.Point) == "a point (x, y, z)"
