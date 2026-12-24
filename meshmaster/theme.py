"""Every color and Qt style string the app uses, gathered in one place so a theme can replace them.

Read `theme.current` at the moment a color is used (not at import time) so `use()` takes effect.
The app icon is a fixed drawing and deliberately stays out of the theme.
"""

from dataclasses import dataclass


# The inks offered for marks on the view: dark enough to read as words on white. The first is the usual one.
MARK_COLORS = (("Pink", "#d6177f"), ("Red", "#c62020"), ("Orange", "#b85000"), ("Green", "#1a7f37"),
               ("Blue", "#1f5fd6"), ("Purple", "#7b3fc4"), ("Black", "#202020"))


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
    window: str
    base: str
    button: str
    highlight: str
    view_background: str
    view_background_top: str
    section_cap: str  # the filled cut of a section view: darker than a model, so the cut reads as a cut
    mark: str  # what is drawn over the view for the assistant: a color no model or tool uses
    mark_edge: str  # the pale edge of a mark, so it shows on any color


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
    window="#efefef",
    base="#ffffff",
    button="#e6e6e6",
    highlight="#3d7bd9",
    view_background="#ffffff",
    view_background_top="#ffffff",
    section_cap="#6f7c91",
    mark="#d6177f",
    mark_edge="#ffffff",
)

DARK = Theme(
    model="#8e9bb0",
    selected="#f0a040",
    kept="#f0a040",
    cut="#e5483a",
    plane="#78a6ec",
    plane_selected="#f0a040",
    face_highlight="#ff6a1a",
    face_edges="#ffffff",
    axis_x="#ff5c63",
    axis_y="#3fc56b",
    axis_z="#58a6ff",
    free_handle="#b8b8b0",
    measure_minimum="#58a6ff",
    measure_maximum="#ff5c63",
    measure_center="#3fc56b",
    measure_angle="#b8b8b0",
    text="#e6e6e3",
    muted_text="#a0a09a",
    error_text="#ff7b72",
    icon="#c9cfd8",
    separator="#6a6a66",
    hint_background="rgba(40, 42, 48, 200)",
    list_selection="#2f4666",
    window="#2b2d31",
    base="#1f2023",
    button="#3a3d43",
    highlight="#3d7bd9",
    view_background="#1b1d22",
    view_background_top="#2d313a",
    section_cap="#5a6577",
    mark="#d6177f",
    mark_edge="#ffffff",
)

THEMES = {"light": LIGHT, "dark": DARK}

current = LIGHT


def use(theme):
    global current
    current = theme


def system_is_dark():
    """True when the operating system is set to a dark color scheme."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark


def resolve(name):
    """The Theme for a setting value: "light", "dark", or "system" (follows the operating system)."""
    if name == "system":
        name = "dark" if system_is_dark() else "light"
    return THEMES.get(name, LIGHT)


def palette_for(theme):
    from PySide6.QtGui import QColor, QPalette
    palette = QPalette()
    for role, color in ((QPalette.Window, theme.window), (QPalette.Base, theme.base),
                        (QPalette.AlternateBase, theme.window), (QPalette.Button, theme.button),
                        (QPalette.WindowText, theme.text), (QPalette.Text, theme.text),
                        (QPalette.ButtonText, theme.text), (QPalette.ToolTipBase, theme.base),
                        (QPalette.ToolTipText, theme.text), (QPalette.Highlight, theme.highlight),
                        (QPalette.HighlightedText, "#ffffff"), (QPalette.PlaceholderText, theme.muted_text)):
        palette.setColor(role, QColor(color))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        palette.setColor(QPalette.Disabled, role, QColor(theme.muted_text))
    return palette


def apply(app, name, window=None):
    """Make the theme named by the setting the current one: the colors, the application palette, and
    (when there is a window) its 3D view and style sheets."""
    global _applied
    chosen = resolve(name)
    previous = current
    use(chosen)
    if _applied is not chosen:  # setting the style or palette repaints every open widget: only on a change
        if app.style().name().lower() != "fusion":
            app.setStyle("Fusion")  # the native styles ignore much of the palette
        app.setPalette(palette_for(chosen))
        _applied = chosen
    if window is not None:
        if previous is not chosen:
            restyle(window, previous, chosen)
        window.theme_changed()
    return chosen


_applied = None  # the theme the application's palette was last set from


def hint_style():
    return f"color: {current.muted_text}; font-size: 12px;"


def error_style():
    return f"color: {current.error_text};"


def edited_field_style():
    """A number field the user has typed over: a colored outline, so it is clear Apply will use it."""
    return f"QLineEdit {{ border: 1px solid {current.highlight}; border-radius: 2px; }}"


def text_style():
    return f"color: {current.text};"


def title_style():
    return "font-weight: 600;"


def separator_style():
    return f"background: {current.separator}; min-height: 2px; max-height: 2px; border: none;"


def mode_hint_style():
    return f"background: {current.hint_background}; color: {current.text}; padding: 2px 6px;"


# The roles that style strings embed, so a style sheet written under one theme can be rewritten for another.
_STYLE_ROLES = ("text", "muted_text", "error_text", "separator", "hint_background")


def restyle(root, old, new):
    """Rewrite the colors in the style sheets of root and everything under it from theme old to theme new."""
    import re
    from PySide6.QtWidgets import QWidget
    table = {getattr(old, role): getattr(new, role) for role in _STYLE_ROLES}
    pattern = re.compile("|".join(re.escape(k) for k in sorted(table, key=len, reverse=True)))
    for widget in [root] + root.findChildren(QWidget):
        sheet = widget.styleSheet()
        if sheet:
            changed = pattern.sub(lambda m: table[m.group(0)], sheet)
            if changed != sheet:
                widget.setStyleSheet(changed)
