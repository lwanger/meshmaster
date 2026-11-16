"""Every color and Qt style string the app uses, gathered in one place so a theme can replace them.

Read `theme.current` at the moment a color is used (not at import time) so `use()` takes effect.
The app icon is a fixed drawing and deliberately stays out of the theme.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    model: str
    selected: str
    kept: str
    cut: str
    plane: str
    plane_selected: str
    face_highlight: str
    face_edges: str
    axis_x: str
    axis_y: str
    axis_z: str
    free_handle: str
    measure_minimum: str
    measure_maximum: str
    measure_center: str
    measure_angle: str
    text: str
    muted_text: str
    error_text: str
    icon: str
    separator: str
    hint_background: str
    list_selection: str


LIGHT = Theme(
    model="#b8c4d6",
    selected="#f0a040",
    kept="#f0a040",
    cut="#d7301f",
    plane="#5b8fd6",
    plane_selected="#f0a040",
    face_highlight="#ff5000",
    face_edges="#000000",
    axis_x="#d1242f",
    axis_y="#1a7f37",
    axis_z="#1f6feb",
    free_handle="#55554f",
    measure_minimum="#1f6feb",
    measure_maximum="#d1242f",
    measure_center="#1a7f37",
    measure_angle="#55554f",
    text="#1d1d1b",
    muted_text="#55554f",
    error_text="#a03030",
    icon="#3d4450",
    separator="black",
    hint_background="rgba(255, 255, 255, 200)",
    list_selection="#d3e3f8",
)

current = LIGHT


def use(theme):
    global current
    current = theme


def hint_style():
    return f"color: {current.muted_text}; font-size: 12px;"


def error_style():
    return f"color: {current.error_text};"


def text_style():
    return f"color: {current.text};"


def title_style():
    return "font-weight: 600;"


def separator_style():
    return f"background: {current.separator}; min-height: 2px; max-height: 2px; border: none;"


def mode_hint_style():
    return f"background: {current.hint_background}; color: {current.text}; padding: 2px 6px;"
