"""The Export box and the Import box."""
import json

import numpy as np
import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox
from smlibpy import import_stl

from meshmaster import settings
from meshmaster.file_actions import ExportDialog, ImportDialog
from meshmaster.project import Project
from meshmaster.settings import Settings


def project_with(*names, unit="millimeter"):
    project = Project.new()
    project.set_unit(unit)
    for name in names:
        project.add_shape("box", size=(30.0, 30.0, 20.0) if unit == "millimeter" else (3.0, 3.0, 2.0))
        project.models[-1].name = name
    project.select(project.models)
    return project


def export_box(make_window, project):
    window = make_window(project)
    return window, ExportDialog(window)


def extent_of(path):
    v = import_stl(str(path)).vertices
    return np.ptp(v, axis=0)


# ---- Export: what is preselected ----------------------------------------------------------------------

def test_the_export_box_starts_on_the_remembered_format_and_unit(make_window):
    settings.set_current(Settings(export_format="text", export_unit="inch"))
    _, box = export_box(make_window, project_with("Box"))

    assert box.format_combo.currentText() == "STL, as text"
    assert box.unit == "inch"


def test_the_project_unit_comes_first_in_the_unit_list_and_is_the_default(make_window):
    _, box = export_box(make_window, project_with("Box", unit="centimeter"))

    assert box.unit_combo.itemText(0) == "Centimeters (the project unit)"
    assert [box.unit_combo.itemData(i) for i in range(3)] == ["centimeter", "millimeter", "inch"]
    assert box.unit == "centimeter"


def test_one_file_is_the_default_and_the_folder_field_is_for_a_file_for_each(make_window):
    _, box = export_box(make_window, project_with("Box"))

    assert not box.each
    assert box.file_edit.isVisibleTo(box) and not box.folder_edit.isVisibleTo(box)
    box.each_file_radio.setChecked(True)
    assert box.folder_edit.isVisibleTo(box) and not box.file_edit.isVisibleTo(box)


# ---- Export: counts, preview, button ----------------------------------------------------------------

def test_the_counts_line_and_main_button_follow_the_choice(make_window):
    _, box = export_box(make_window, project_with("A", "B", "C"))

    assert box.count_label.text() == "3 selected"
    assert box.export_button.text() == "Export 1 file"
    box.each_file_radio.setChecked(True)
    assert box.export_button.text() == "Export 3 files"


def test_a_fully_selected_group_counts_as_one_while_keeping_groups(make_window):
    project = project_with("A", "B", "C")
    project.group(project.models[:2], name="Mount")
    project.select(project.models)
    _, box = export_box(make_window, project)
    box.each_file_radio.setChecked(True)

    assert box.count_label.text() == "2 selected (Mount counts as one)"
    assert box.export_button.text() == "Export 2 files"
    assert box.file_names() == ["Mount.stl", "C.stl"]
    box.keep_groups_check.setChecked(False)
    assert box.count_label.text() == "3 selected"
    assert box.export_button.text() == "Export 3 files"


def test_the_keep_groups_checkbox_is_on_by_default_and_only_matters_for_a_file_for_each(make_window):
    _, box = export_box(make_window, project_with("A"))

    assert box.keep_groups_check.isChecked()
    assert not box.keep_groups_check.isEnabled()
    box.each_file_radio.setChecked(True)
    assert box.keep_groups_check.isEnabled()


def test_the_preview_lists_file_names_with_sizes_and_says_and_n_more(make_window):
    _, box = export_box(make_window, project_with("A", "B", "C", "D", "E"))
    box.each_file_radio.setChecked(True)

    lines = box.files_label.text().split("\n")

    assert len(lines) == 4
    assert lines[0].startswith("A.stl") and "KB" in lines[0]
    assert lines[3] == "and 2 more"


def test_the_preview_says_how_another_program_will_read_the_size_in_each_unit(make_window):
    _, box = export_box(make_window, project_with("Box"))  # 30 x 30 x 20 millimeters

    assert box.reading_label.text() == "Another program that reads millimeters will see Box.stl as 30 × 30 × 20 mm."
    box.unit_combo.setCurrentIndex(box.unit_combo.findData("centimeter"))
    assert box.reading_label.text().endswith("as 3 × 3 × 2 mm.")
    box.unit_combo.setCurrentIndex(box.unit_combo.findData("inch"))
    assert box.reading_label.text().endswith("as 1.18 × 1.18 × 0.79 mm.")


def test_the_estimated_size_is_larger_for_text_than_binary(make_window):
    _, box = export_box(make_window, project_with("Box"))
    binary = box.files_label.text()
    box.format_combo.setCurrentIndex(box.format_combo.findData("text"))

    assert box.files_label.text() != binary


# ---- Export: destination ----------------------------------------------------------------------------

def test_the_destination_starts_in_the_last_export_folder(make_window, tmp_path):
    settings.set_current(Settings(last_export_folder=str(tmp_path)))
    _, box = export_box(make_window, project_with("Box"))

    assert box.file_edit.text() == str(tmp_path / "Box.stl")
    assert box.folder_edit.text() == str(tmp_path)


def test_browse_fills_the_file_and_folder_fields(make_window, tmp_path, monkeypatch):
    _, box = export_box(make_window, project_with("Box"))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(tmp_path / "x"), "")))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(tmp_path)))

    box.file_browse_button.click()
    box.folder_browse_button.click()

    assert box.file_edit.text() == str(tmp_path / "x.stl")
    assert box.folder_edit.text() == str(tmp_path)


def test_a_file_for_each_needs_a_folder_before_it_can_export(make_window):
    _, box = export_box(make_window, project_with("Box"))
    box.each_file_radio.setChecked(True)

    assert box.folder_edit.text() == ""
    assert not box.export_button.isEnabled()


# ---- Export: accepting -------------------------------------------------------------------------------

def test_accepting_writes_one_file_in_the_chosen_format_and_unit_and_remembers_them(make_window, tmp_path):
    window, box = export_box(make_window, project_with("Box"))
    box.file_edit.setText(str(tmp_path / "out.stl"))
    box.format_combo.setCurrentIndex(box.format_combo.findData("text"))
    box.unit_combo.setCurrentIndex(box.unit_combo.findData("centimeter"))
    before = len(window.project.models)

    box.accept()

    assert b"facet normal" in (tmp_path / "out.stl").read_bytes()
    assert extent_of(tmp_path / "out.stl") == pytest.approx([3, 3, 2], rel=1e-4)
    saved = json.loads(settings.default_path().read_text())
    assert saved["export_format"] == "text"
    assert saved["export_unit"] == "centimeter"
    assert saved["last_export_folder"] == str(tmp_path.resolve())
    assert len(window.project.models) == before


def test_accepting_a_file_for_each_writes_into_the_folder(make_window, tmp_path):
    project = project_with("A", "B", "C")
    project.group(project.models[:2], name="Mount")
    project.select(project.models)
    _, box = export_box(make_window, project)
    box.each_file_radio.setChecked(True)
    box.folder_edit.setText(str(tmp_path))

    box.accept()

    assert sorted(p.name for p in tmp_path.glob("*.stl")) == ["C.stl", "Mount.stl"]
    assert settings.get().last_export_folder == str(tmp_path.resolve())


def test_a_failed_export_shows_a_message_and_remembers_nothing(make_window, tmp_path, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: shown.append(a[2])))
    _, box = export_box(make_window, project_with("Box"))
    box.file_edit.setText(str(tmp_path / "missing folder" / "out.stl"))

    box.accept()

    assert len(shown) == 1
    assert not settings.default_path().exists()
    assert box.result() == 0


def test_the_file_menu_has_one_export_action_that_opens_the_box(make_window, monkeypatch):
    window = make_window(project_with("Box"))
    opened = []

    class Fake:
        def exec(self):
            opened.append(True)

    monkeypatch.setattr(window, "build_export_dialog", lambda: Fake())
    window.export_action.trigger()

    assert opened == [True]
    assert not hasattr(window, "export_each_action")


def test_exporting_with_nothing_selected_warns_instead_of_opening_the_box(make_window, monkeypatch):
    window = make_window(project_with("Box"))
    window.project.select([])
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: shown.append(a[2])))
    monkeypatch.setattr(window, "build_export_dialog", lambda: pytest.fail("the box was opened"))

    window.export_action.trigger()

    assert shown == ["Select the models to export first."]


# ---- Import ------------------------------------------------------------------------------------------

@pytest.fixture
def stl(tmp_path):
    """An STL file whose numbers are 62 x 40 x 18, and the mesh read from it."""
    source = Project.new()
    source.set_unit("millimeter")
    source.add_shape("box", size=(62.0, 40.0, 18.0))
    source.select(source.models)
    path = tmp_path / "part.stl"
    source.export_stl(str(path))
    return str(path), Project.read_stl(str(path))


def test_the_import_box_shows_the_size_in_every_unit(stl):
    path, mesh = stl
    box = ImportDialog(path, mesh, "millimeter")

    assert box.windowTitle() == "Import part.stl"
    assert box.unit_buttons["millimeter"].text() == "Millimeters   62 × 40 × 18 mm"
    assert box.unit_buttons["centimeter"].text() == "Centimeters   62 × 40 × 18 cm"
    assert box.unit_buttons["inch"].text() == "Inches   62 × 40 × 18 in"


def test_the_import_box_shows_the_size_in_the_project_unit_when_it_differs(stl):
    path, mesh = stl
    box = ImportDialog(path, mesh, "centimeter")

    assert box.project_size_labels["millimeter"].text() == "(6.2 × 4 × 1.8 cm)"
    assert box.project_size_labels["centimeter"].text() == ""
    assert box.project_size_labels["inch"].text() == "(157.48 × 101.6 × 45.72 cm)"


def test_the_import_box_uses_the_length_decimals_setting(stl):
    path, mesh = stl
    settings.set_current(Settings(length_decimals=0))

    box = ImportDialog(path, mesh, "centimeter")

    assert box.project_size_labels["millimeter"].text() == "(6 × 4 × 2 cm)"


def test_millimeters_is_preselected_unless_a_unit_is_remembered(stl):
    path, mesh = stl
    assert ImportDialog(path, mesh, "inch").selected_unit() == "millimeter"
    settings.set_current(Settings(import_unit="inch"))
    assert ImportDialog(path, mesh, "inch").selected_unit() == "inch"


def test_the_always_checkbox_follows_the_chosen_unit_and_saves_it_on_accept(stl):
    path, mesh = stl
    box = ImportDialog(path, mesh, "millimeter")
    assert box.always_check.text() == "Always use millimeters and do not ask"
    box.unit_buttons["inch"].setChecked(True)
    assert box.always_check.text() == "Always use inches and do not ask"
    box.always_check.setChecked(True)

    box.accept()

    assert settings.get().import_unit == "inch"


def test_accepting_without_the_checkbox_leaves_the_settings_alone(stl):
    path, mesh = stl
    box = ImportDialog(path, mesh, "millimeter")
    box.unit_buttons["inch"].setChecked(True)

    box.accept()

    assert settings.get().import_unit == "ask"


def test_the_use_for_the_other_files_checkbox_only_appears_with_other_files(stl):
    path, mesh = stl
    assert ImportDialog(path, mesh, "millimeter").use_for_others_check is None
    box = ImportDialog(path, mesh, "millimeter", other_files=2)
    assert box.use_for_others_check.text() == "Use this unit for the other 2 files"
    assert box.use_for_others_check.isChecked()


# ---- Import: the window --------------------------------------------------------------------------------

@pytest.fixture
def three_files(tmp_path):
    paths = []
    for index in range(3):
        source = Project.new()
        source.set_unit("millimeter")
        source.add_shape("box", size=(10.0 + index, 10.0, 10.0))
        source.select(source.models)
        path = tmp_path / f"part{index}.stl"
        source.export_stl(str(path))
        paths.append(str(path))
    return paths


class FakeImportBox:
    """Stands in for ImportDialog: answers with the next unit in the list and records what it was asked."""
    def __init__(self, answers, asked):
        self.answers, self.asked = answers, asked

    def build(self, path, mesh, other_files=0):
        self.asked.append((path, other_files))
        answer = self.answers.pop(0)
        box = type("Box", (), {})()
        box.exec = lambda: answer is not None
        box.selected_unit = lambda: answer[0] if answer else None
        box.use_for_other_files = bool(answer and answer[1])
        return box


def test_the_import_menu_command_picks_several_files_at_once(make_window, three_files, monkeypatch):
    window = make_window(Project.new())
    seen = {}

    def fake_open_names(*args, **kwargs):
        seen["called"] = True
        return three_files, ""

    monkeypatch.setattr(QFileDialog, "getOpenFileNames", staticmethod(fake_open_names))
    settings.set_current(Settings(import_unit="millimeter"))

    window.import_action.trigger()

    assert seen["called"] and len(window.project.models) == 3
    assert window.project.selection == window.project.models


def test_a_remembered_import_unit_imports_without_asking(make_window, three_files, monkeypatch):
    window = make_window(Project.new())
    settings.set_current(Settings(import_unit="inch"))
    monkeypatch.setattr(window, "build_import_dialog", lambda *a, **k: pytest.fail("the unit was asked"))

    window.import_stl_files(three_files)

    assert [m.load_unit for m in window.project.models] == ["inch"] * 3


def test_the_first_answer_serves_the_other_files_when_asked_to(make_window, three_files, monkeypatch):
    window = make_window(Project.new())
    asked = []
    monkeypatch.setattr(window, "build_import_dialog", FakeImportBox([("inch", True)], asked).build)

    window.import_stl_files(three_files)

    assert asked == [(three_files[0], 2)]
    assert [m.load_unit for m in window.project.models] == ["inch"] * 3


def test_without_the_checkbox_every_file_is_asked_in_turn(make_window, three_files, monkeypatch):
    window = make_window(Project.new())
    asked = []
    answers = [("inch", False), ("centimeter", False), ("millimeter", False)]
    monkeypatch.setattr(window, "build_import_dialog", FakeImportBox(answers, asked).build)

    window.import_stl_files(three_files)

    assert [a[0] for a in asked] == three_files
    assert [m.load_unit for m in window.project.models] == ["inch", "centimeter", "millimeter"]


def test_canceling_the_box_stops_the_import(make_window, three_files, monkeypatch):
    window = make_window(Project.new())
    monkeypatch.setattr(window, "build_import_dialog", FakeImportBox([None], []).build)

    window.import_stl_files(three_files)

    assert window.project.models == []


def test_the_file_is_read_once_per_import(make_window, three_files, monkeypatch):
    window = make_window(Project.new())
    reads = []
    real = Project.read_stl
    monkeypatch.setattr(Project, "read_stl", staticmethod(lambda path: reads.append(path) or real(path)))
    monkeypatch.setattr(window, "build_import_dialog", FakeImportBox([("millimeter", True)], []).build)

    window.import_stl_files(three_files)

    assert reads == three_files


def test_import_stl_from_still_imports_one_file_in_a_unit(make_window, three_files):
    window = make_window(Project.new())

    window.import_stl_from(three_files[0], "millimeter")

    assert window.project.models[0].name == "part0"
    assert window.project.selection == window.project.models


# ---- Project helpers -----------------------------------------------------------------------------------

def test_add_stl_mesh_imports_an_already_read_mesh_in_the_given_unit(three_files):
    project = Project.new()
    project.set_unit("centimeter")
    mesh = Project.read_stl(three_files[0])

    model = project.add_stl_mesh(mesh, "part0", "millimeter")

    assert model.name == "part0" and model.load_unit == "millimeter"
    assert np.ptp(model.mesh.vertices, axis=0) == pytest.approx([1.0, 1.0, 1.0], rel=1e-4)


def test_export_files_lists_what_a_file_for_each_export_would_write():
    project = project_with("A", "B", "C")
    project.group(project.models[:2], name="Mount")
    project.select(project.models)

    assert [name for name, _ in project.export_files(True)] == ["Mount", "C"]
    assert [name for name, _ in project.export_files(False)] == ["A", "B", "C"]
