from dataclasses import fields

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QPalette

from meshmaster import settings, theme
from meshmaster.project import Project


def restore(qapp):
    theme.apply(qapp, "light")


def test_dark_has_every_role_and_differs(qapp):
    for field in fields(theme.Theme):
        assert getattr(theme.DARK, field.name), field.name
    assert theme.DARK != theme.LIGHT
    assert theme.DARK.selected == theme.LIGHT.selected
    assert theme.DARK.window != theme.LIGHT.window


def test_applying_dark_sets_palette_and_current(qapp):
    try:
        theme.apply(qapp, "dark")
        assert theme.current is theme.DARK
        assert qapp.palette().color(QPalette.Window) == QColor(theme.DARK.window)
        assert qapp.palette().color(QPalette.WindowText) == QColor(theme.DARK.text)
    finally:
        restore(qapp)
    assert theme.current is theme.LIGHT


def test_system_follows_color_scheme(qapp, monkeypatch):
    hints = QGuiApplication.styleHints()
    try:
        monkeypatch.setattr(type(hints), "colorScheme", lambda self: Qt.ColorScheme.Dark)
        assert theme.resolve("system") is theme.DARK
        monkeypatch.setattr(type(hints), "colorScheme", lambda self: Qt.ColorScheme.Light)
        assert theme.resolve("system") is theme.LIGHT
    finally:
        restore(qapp)


def test_window_reapplies_after_save_and_restyles(make_window, qapp):
    window = make_window(Project.new())
    try:
        assert window.select_panel.styleSheet() == theme.hint_style()
        settings.update(theme="dark")
        window.apply_theme()
        assert theme.current is theme.DARK
        assert theme.DARK.muted_text in window.select_panel.styleSheet()
        dialog = window.build_preferences_dialog()
        dialog.theme_combo.setCurrentIndex(dialog.theme_combo.findData("light"))
        dialog.save()
        assert theme.current is theme.LIGHT
        assert window.select_panel.styleSheet() == theme.hint_style()
    finally:
        restore(qapp)
