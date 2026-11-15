import dataclasses
import re
from pathlib import Path

import pytest

from meshmaster import theme
from meshmaster.theme import LIGHT, Theme

HEX = re.compile(r"#[0-9a-fA-F]{6}")
COLOR_PATTERN = re.compile(r"^#[0-9a-f]{6}$")
# Roles that are not a "#rrggbb" string.
NON_HEX = {"separator", "hint_background"}


@pytest.fixture(autouse=True)
def restore_theme():
    yield
    theme.use(LIGHT)


def test_light_roles_are_hex_colors():
    for field in dataclasses.fields(Theme):
        if field.name in NON_HEX:
            continue
        assert COLOR_PATTERN.match(getattr(LIGHT, field.name)), field.name


def test_light_matches_todays_values():
    assert LIGHT.selected == "#f0a040"
    assert LIGHT.cut == "#d7301f"
    assert LIGHT.axis_x == "#d1242f"
    assert LIGHT.error_text == "#a03030"
    assert LIGHT.muted_text == "#55554f"
    assert LIGHT.model == "#b8c4d6"
    assert LIGHT.text == "#1d1d1b"


def test_helper_strings_match_todays_strings():
    assert theme.hint_style() == "color: #55554f; font-size: 12px;"
    assert theme.error_style() == "color: #a03030;"
    assert theme.text_style() == "color: #1d1d1b;"
    assert theme.title_style() == "font-weight: 600;"
    assert theme.separator_style() == "background: black; min-height: 2px; max-height: 2px; border: none;"
    assert theme.mode_hint_style() == "background: rgba(255, 255, 255, 200); color: #1d1d1b; padding: 2px 6px;"


def test_use_switches_helpers():
    theme.use(dataclasses.replace(LIGHT, muted_text="#123456"))
    assert theme.hint_style() == "color: #123456; font-size: 12px;"
    theme.use(LIGHT)
    assert theme.hint_style() == "color: #55554f; font-size: 12px;"


def test_no_hex_colors_outside_theme_and_icon():
    offenders = []
    for path in Path(theme.__file__).parent.glob("*.py"):
        if path.name in ("theme.py", "icon.py"):
            continue
        if HEX.search(path.read_text()):
            offenders.append(path.name)
    assert offenders == []
