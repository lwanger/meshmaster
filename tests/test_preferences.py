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
        "General", "Units and files", "View and mouse", "Shapes", "Scripts", "Assistant"]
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


def test_the_script_time_limit_is_a_setting(qapp):
    dialog = PreferencesDialog()
    assert dialog.script_time_spin.value() == 30
    dialog.script_time_spin.setValue(5)
    dialog.save()
    assert settings.get().script_time_limit == 5


def test_the_assistant_settings_show_and_save(qapp, monkeypatch):
    from meshmaster import keystore
    stored = []
    monkeypatch.setattr(keystore, "store_api_key", lambda key: stored.append(key) or True)
    monkeypatch.setattr(keystore, "get_api_key", lambda: "sk-old")
    monkeypatch.setattr(keystore, "keychain_available", lambda: True)
    settings.update(assistant_backend="api", assistant_model="sonnet", assistant_max_turns=12,
                    assistant_budget_usd=0.5, assistant_command="my-claude")
    dialog = PreferencesDialog()
    assert dialog.backend_combo.currentData() == "api"
    assert dialog.model_combo.currentData() == "sonnet"
    assert (dialog.turns_spin.value(), dialog.budget_spin.value()) == (12, 0.5)
    assert dialog.command_edit.text() == "my-claude"
    assert dialog.key_edit.text() == "" and "stored" in dialog.key_note.text()  # the key itself is never shown
    dialog.model_combo.setCurrentIndex(dialog.model_combo.findData("opus"))
    dialog.backend_combo.setCurrentIndex(dialog.backend_combo.findData("claude_code"))
    dialog.turns_spin.setValue(40)
    dialog.key_edit.setText("sk-new")
    dialog.save()
    now = settings.get()
    assert (now.assistant_backend, now.assistant_model, now.assistant_max_turns) == ("claude_code", "opus", 40)
    assert stored == ["sk-new"]


def test_a_blank_key_field_leaves_the_stored_key_alone(qapp, monkeypatch):
    from meshmaster import keystore
    stored = []
    monkeypatch.setattr(keystore, "store_api_key", lambda key: stored.append(key) or True)
    monkeypatch.setattr(keystore, "get_api_key", lambda: "")
    monkeypatch.setattr(keystore, "keychain_available", lambda: True)
    dialog = PreferencesDialog()
    dialog.save()
    assert stored == []


def test_without_a_keychain_the_field_says_to_use_the_variable(qapp, monkeypatch):
    from meshmaster import keystore
    monkeypatch.setattr(keystore, "keychain_available", lambda: False)
    monkeypatch.setattr(keystore, "get_api_key", lambda: "")
    dialog = PreferencesDialog()
    assert not dialog.key_edit.isEnabled() and "ANTHROPIC_API_KEY" in dialog.key_note.text()


def test_a_model_named_in_the_settings_file_is_kept(qapp):
    settings.update(assistant_model="claude-sonnet-4-5")
    dialog = PreferencesDialog()
    assert dialog.model_combo.currentData() == "claude-sonnet-4-5"
    dialog.save()
    assert settings.get().assistant_model == "claude-sonnet-4-5"


def test_the_script_time_limit_applies_from_the_start_and_after_saving(make_window, monkeypatch):
    from meshmaster import sandbox
    monkeypatch.setattr(sandbox.limits, "seconds", 30.0)
    settings.update(script_time_limit=7.0)
    window = make_window(Project.new())
    assert sandbox.limits.seconds == 7.0
    dialog = window.build_preferences_dialog()
    dialog.script_time_spin.setValue(9)
    dialog.model_combo.setCurrentIndex(dialog.model_combo.findData("opus"))
    dialog.save()
    assert sandbox.limits.seconds == 9.0
    assert window.agent_panel.model_box.currentData() == "opus"
