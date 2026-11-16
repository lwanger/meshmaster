from meshmaster import settings
from meshmaster.preferences_dialog import PreferencesDialog
from meshmaster.project import Project


def test_dialog_shows_current_settings(qapp):
    settings.update(shape_segments=48, theme="dark", import_unit="inch", key_turn_degrees=7.5)
    dialog = PreferencesDialog()
    assert dialog.segments_spin.value() == 48
    assert dialog.theme_combo.currentData() == "dark"
    assert dialog.import_unit_combo.currentData() == "inch"
    assert dialog.turn_spin.value() == 7.5


def test_save_writes_settings(qapp):
    dialog = PreferencesDialog()
    dialog.segments_spin.setValue(64)
    dialog.export_unit_combo.setCurrentIndex(dialog.export_unit_combo.findData("inch"))
    dialog.theme_combo.setCurrentIndex(dialog.theme_combo.findData("system"))
    dialog.single_triangle_check.setChecked(True)
    dialog.save()
    now = settings.get()
    assert (now.shape_segments, now.export_unit, now.theme, now.single_triangle_picking) == (64, "inch", "system", True)


def test_cancel_writes_nothing(qapp):
    dialog = PreferencesDialog()
    dialog.segments_spin.setValue(99)
    dialog.cancel_button.click()
    assert settings.get().shape_segments == 32


def test_restore_defaults_changes_screen_only(qapp):
    settings.update(shape_segments=48, key_pan_pixels=100)
    dialog = PreferencesDialog()
    dialog.restore_button.click()
    assert dialog.segments_spin.value() == 32 and dialog.pan_spin.value() == 40
    assert settings.get().shape_segments == 48
    dialog.save()
    assert settings.get().shape_segments == 32


def test_zoom_percent_round_trips(qapp):
    dialog = PreferencesDialog()
    assert dialog.zoom_spin.value() == 10
    dialog.zoom_spin.setValue(25)
    dialog.save()
    assert settings.get().key_zoom_factor == 0.75
    assert PreferencesDialog().zoom_spin.value() == 25


def test_pages_are_listed(qapp):
    dialog = PreferencesDialog()
    assert [dialog.page_list.item(i).text() for i in range(dialog.page_list.count())] == [
        "General", "Units and files", "View and mouse", "Shapes"]
    dialog.page_list.setCurrentRow(3)
    assert dialog.stack.currentIndex() == 3


def test_window_opens_preferences_and_syncs_single_triangle(make_window):
    window = make_window(Project.new())
    assert window.preferences_action.shortcut().toString() == "Ctrl+,"
    dialog = window.build_preferences_dialog()
    dialog.single_triangle_check.setChecked(True)
    dialog.save()
    assert window.single_triangle_action.isChecked()
    window.single_triangle_action.setChecked(False)
    assert settings.get().single_triangle_picking is False
