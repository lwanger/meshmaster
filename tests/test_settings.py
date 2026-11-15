import json
import os
from dataclasses import asdict, fields
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMessageBox

from meshmaster import settings, theme
from meshmaster.app import MainWindow
from meshmaster.project import Project
from meshmaster.settings import Settings
from meshmaster.status import measure_status


@pytest.fixture
def window():
    QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box")
    project.select(project.models)
    win = MainWindow(project)
    yield win
    win.close()


def saved():
    return json.loads(settings.default_path().read_text())


def test_the_defaults():
    assert asdict(Settings()) == {
        "default_unit": "millimeter", "import_unit": "ask", "export_format": "binary", "export_unit": "project",
        "size_warning_mb": 25, "boolean_warning_triangles": 100_000, "shape_segments": 32,
        "single_triangle_picking": False, "single_triangle_above": 2_000_000, "key_turn_degrees": 5.0,
        "key_pan_pixels": 40, "key_zoom_factor": 0.9, "length_decimals": 2, "angle_decimals": 1, "theme": "light",
    }


def test_saving_then_loading_gives_back_every_field(tmp_path):
    path = tmp_path / "folder" / "settings.json"
    changed = Settings(default_unit="inch", import_unit="inch", export_format="text", export_unit="centimeter",
                       size_warning_mb=5, boolean_warning_triangles=7, shape_segments=64,
                       single_triangle_picking=True, single_triangle_above=9, key_turn_degrees=2.5,
                       key_pan_pixels=10, key_zoom_factor=0.8, length_decimals=4, angle_decimals=0, theme="dark")

    settings.save(changed, path)

    assert settings.load(path) == changed
    text = path.read_text()
    data = json.loads(text)
    assert list(data) == sorted(data)
    assert set(data) == {f.name for f in fields(Settings)}
    assert "\n  " in text  # indented, so a person can read it
    assert [p.name for p in path.parent.iterdir()] == ["settings.json"]  # no temporary file left


def test_a_missing_file_gives_the_defaults(tmp_path):
    assert settings.load(tmp_path / "nothing.json") == Settings()


@pytest.mark.parametrize("content", [b"this is not json {", b"[1, 2]", b"", b"\x00\xff\xfe"])
def test_a_file_that_is_not_a_settings_object_gives_the_defaults(tmp_path, content):
    path = tmp_path / "settings.json"
    path.write_bytes(content)
    assert settings.load(path) == Settings()


def test_unknown_keys_are_ignored_and_missing_keys_take_their_default(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"default_unit": "inch", "colour_of_the_moon": "green"}))

    assert settings.load(path) == Settings(default_unit="inch")


def test_a_wrong_type_or_unknown_unit_gives_the_default_for_that_key_only(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({
        "default_unit": "furlong", "import_unit": 3, "export_format": "pdf", "size_warning_mb": "big",
        "shape_segments": True, "key_turn_degrees": "fast", "single_triangle_picking": "yes",
        "length_decimals": 1.5, "key_pan_pixels": -4,
        "export_unit": "inch", "angle_decimals": 3, "key_zoom_factor": 1,
    }))

    assert settings.load(path) == Settings(export_unit="inch", angle_decimals=3, key_zoom_factor=1.0)


def test_the_environment_variable_decides_where_the_file_is(tmp_path, monkeypatch):
    elsewhere = tmp_path / "else" / "mine.json"
    monkeypatch.setenv("MESHMASTER_SETTINGS", str(elsewhere))
    assert settings.default_path() == elsewhere

    settings.save(Settings(theme="dark"))

    assert elsewhere.exists()
    assert settings.load().theme == "dark"


def test_without_the_variable_the_file_is_in_the_users_config_folder(tmp_path, monkeypatch):
    monkeypatch.delenv("MESHMASTER_SETTINGS")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr("sys.platform", "linux")
    assert settings.default_path() == tmp_path / "MeshMaster" / "settings.json"
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    monkeypatch.setattr("sys.platform", "win32")
    assert settings.default_path() == tmp_path / "roaming" / "MeshMaster" / "settings.json"


def test_get_loads_once_and_reset_makes_it_load_again():
    settings.save(Settings(theme="dark"))
    settings.reset()
    first = settings.get()
    assert first.theme == "dark"
    assert settings.get() is first

    settings.save(Settings(theme="light"))
    assert settings.get() is first
    settings.reset()
    assert settings.get().theme == "light"


def test_a_new_project_uses_the_default_unit_setting():
    settings.set_current(Settings(default_unit="inch"))
    assert Project.new().unit == "inch"
    settings.set_current(Settings())
    assert Project.new().unit == "millimeter"


def test_importing_an_stl_does_not_ask_when_the_import_unit_is_set(window, tmp_path, monkeypatch):
    path = tmp_path / "box.stl"
    window.project.export_stl(path, unit="millimeter")
    settings.set_current(Settings(import_unit="millimeter"))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(path), "")))

    def fail(*a, **k):
        raise AssertionError("the unit was asked")

    monkeypatch.setattr(QInputDialog, "getItem", staticmethod(fail))
    before = len(window.project.models)

    window._import_stl_dialog()

    assert len(window.project.models) == before + 1
    assert window.project.models[-1].load_unit == "millimeter"


def test_importing_an_stl_still_asks_when_the_import_unit_is_ask(window, tmp_path, monkeypatch):
    path = tmp_path / "box.stl"
    window.project.export_stl(path, unit="millimeter")
    asked = []
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(path), "")))
    monkeypatch.setattr(QInputDialog, "getItem",
                        staticmethod(lambda *a, **k: asked.append(a[2]) or ("inch", True)))

    window._import_stl_dialog()

    assert len(asked) == 1
    assert window.project.models[-1].load_unit == "inch"


def test_an_export_remembers_its_unit_and_format_in_the_settings_file(window, tmp_path, monkeypatch):
    monkeypatch.setattr(QInputDialog, "getItem", staticmethod(lambda *a, **k: ("inch", True)))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(
        lambda parent, caption, directory, filters: (str(tmp_path / "out.stl"), "Text STL (*.stl)")))

    window._export_selection_dialog()

    assert saved()["export_unit"] == "inch"
    assert saved()["export_format"] == "text"
    assert settings.get().export_unit == "inch"


def test_a_failed_export_remembers_nothing(window, tmp_path, monkeypatch):
    window.project.select([])  # nothing selected, so the export refuses
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: None))
    monkeypatch.setattr(QInputDialog, "getItem", staticmethod(lambda *a, **k: ("inch", True)))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(
        lambda parent, caption, directory, filters: (str(tmp_path / "out.stl"), "Text STL (*.stl)")))

    window._export_selection_dialog()

    assert not settings.default_path().exists()


def test_the_export_unit_prompt_starts_on_the_remembered_unit(window, monkeypatch):
    seen = []

    def fake_item(parent, title, label, items, current, editable):
        seen.append(items[current])
        return None, False

    monkeypatch.setattr(QInputDialog, "getItem", staticmethod(fake_item))

    window._ask_stl_unit()  # "project": the project's unit
    settings.set_current(Settings(export_unit="inch"))
    window._ask_stl_unit()

    assert seen == [window.project.unit, "inch"]


def test_toggling_single_triangle_picking_saves_the_setting(window):
    assert not window.single_triangle_action.isChecked()

    window.single_triangle_action.setChecked(True)
    assert saved()["single_triangle_picking"] is True

    window.single_triangle_action.setChecked(False)
    assert saved()["single_triangle_picking"] is False


def test_single_triangle_picking_starts_from_the_setting():
    QApplication.instance() or QApplication([])
    settings.set_current(Settings(single_triangle_picking=True))
    win = MainWindow(Project.new())
    try:
        assert win.single_triangle_action.isChecked()
    finally:
        win.close()


def test_measure_status_uses_the_decimals_settings():
    measurement = SimpleNamespace(angle=45.0, distances=[SimpleNamespace(label="Minimum", value=2 ** 0.5, color="#000")])
    settings.set_current(Settings(length_decimals=3, angle_decimals=0))

    text = measure_status(measurement, "cm")

    assert "Minimum 1.414 cm" in text
    assert "Angle 45°" in text


def test_the_size_warning_uses_the_size_warning_setting(window):
    settings.set_current(Settings(shape_segments=1000))  # a sphere of about 28,000 triangles: 1.4 MB
    window.project.select([window.project.add_shape("sphere")])
    settings.set_current(Settings(size_warning_mb=1))
    window.refresh()
    assert window._status_label.styleSheet() == theme.error_style()

    settings.set_current(Settings(size_warning_mb=25))
    window.refresh()
    assert window._status_label.styleSheet() == theme.text_style()


def test_shapes_use_the_segments_setting_unless_overridden(monkeypatch):
    from meshmaster import shapes
    settings.set_current(Settings(shape_segments=8))
    coarse = len(shapes.cylinder(1, 1)[0])
    settings.set_current(Settings(shape_segments=16))
    assert len(shapes.cylinder(1, 1)[0]) > coarse
    monkeypatch.setattr(shapes, "SEGMENTS", 8)
    assert len(shapes.cylinder(1, 1)[0]) == coarse


def test_the_boolean_warning_uses_its_setting_unless_overridden(monkeypatch):
    from meshmaster import project as project_module
    plan = project_module.BooleanPlan("union", False, [], [], [])
    plan.triangles = 500
    assert not plan.is_large
    settings.set_current(Settings(boolean_warning_triangles=100))
    assert plan.is_large
    settings.set_current(Settings())
    assert not plan.is_large
    assert Settings().boolean_warning_triangles == project_module.LARGE_BOOLEAN_TRIANGLES


def test_picking_one_triangle_above_the_setting():
    from meshmaster import faces
    project = Project.new()
    box = project.add_shape("box")
    settings.set_current(Settings(single_triangle_above=10))  # the box has 12 triangles
    assert len(faces.flat_face(box.mesh, 0)) == 1
    settings.set_current(Settings())
    assert len(faces.flat_face(box.mesh, 0)) > 1


def test_the_arrow_and_zoom_keys_use_the_settings():
    from meshmaster.viewport import Viewport
    turns, pans, zooms = [], [], []
    stub = SimpleNamespace(_held_letter=None, turn_by=lambda a, b: turns.append((a, b)),
                           pan_by=lambda a, b: pans.append((a, b)), zoom_by=zooms.append)
    settings.set_current(Settings(key_turn_degrees=7, key_pan_pixels=11, key_zoom_factor=0.5))

    def press(key, mods=Qt.NoModifier):
        Viewport.keyPressEvent(stub, QKeyEvent(QEvent.KeyPress, key, mods))

    press(Qt.Key_Right)
    press(Qt.Key_Down, Qt.ShiftModifier)
    press(Qt.Key_Equal)
    press(Qt.Key_Minus)

    assert turns == [(7, 0)]
    assert pans == [(0, 11)]
    assert zooms == [0.5, 2.0]
