import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from meshmaster.app import MainWindow
from meshmaster.project import Project
from meshmaster.status import format_status, summarize, watertight_report


def test_the_summary_for_nothing_selected_has_no_size_or_watertight_value():
    project = Project.new()
    project.add_shape("box")
    project.select([])

    summary = summarize(project)

    assert summary["selected"] == 0
    assert summary["polygons"] == 12
    assert summary["est_mb"] is None


def test_the_estimated_size_of_a_model_matches_its_binary_stl_size():
    project = Project.new()
    sphere = project.add_shape("sphere")
    project.select([sphere])

    summary = summarize(project)

    # 84-byte header plus 50 bytes per triangle is the size of the binary STL the export writes.
    assert summary["est_mb"] == round((84 + 50 * len(sphere.triangles)) / 1e6, 2)
    assert summary["est_mb"] == 0.05


def test_the_summary_does_not_check_watertight_so_refreshing_stays_fast():
    project = Project.new()
    box = project.add_shape("box")
    project.select([box])

    assert "watertight" not in summarize(project)
    assert "Watertight" not in format_status(summarize(project))


def test_the_watertight_report_names_each_model_and_its_result():
    project = Project.new()
    box = project.add_shape("box")
    box.name = "Closed box"
    # Drop one triangle so the surface has an open edge.
    open_model = project.add_shape("box")
    open_model.name = "Open box"
    open_model.mesh.triangles = open_model.mesh.triangles[1:]

    text = watertight_report(project, [box, open_model])

    assert text.splitlines() == [
        "Closed box: watertight",
        "Open box: NOT watertight (has open or non-manifold edges)",
    ]


def test_the_warning_flag_follows_the_size_threshold():
    project = Project.new()
    sphere = project.add_shape("sphere")
    project.select([sphere])

    assert summarize(project, warn_mb=25)["over_warning"] is False
    assert summarize(project, warn_mb=0.01)["over_warning"] is True


def test_the_status_line_reads_as_one_sentence_of_facts():
    project = Project.new()
    box = project.add_shape("box")
    project.select([box])

    text = format_status(summarize(project))

    assert "Unit: centimeter" in text
    assert "Selected: 1" in text
    assert "Polygons: 12" in text
    assert "Est. file size:" in text



@pytest.fixture
def window():
    app = QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box")
    project.select([])
    win = MainWindow(project)
    yield win
    win.close()


def test_the_check_watertight_item_is_in_the_tools_menu(window):
    assert "Tools" in [action.text() for action in window.menuBar().actions()]
    assert window.watertight_action.text() == "Check watertight..."


def test_check_watertight_reports_the_selection_and_all_models_when_nothing_is_selected(window, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "information", lambda parent, title, text: shown.append(text))
    box = window.project.models[0]

    window.project.select([box])
    window.watertight_action.trigger()
    window.project.select([])
    window.watertight_action.trigger()

    assert shown == [f"{box.name}: watertight", f"{box.name}: watertight"]


def test_the_watertight_report_is_right_after_moves_and_booleans():
    project = Project.new()
    first = project.add_shape("box")
    second = project.add_shape("box")
    project.select([second])
    project.translate(x=10)
    assert watertight_report(project, [second]) == f"{second.name}: watertight"

    project.select([first, second])
    project.scale(factor=2)
    assert watertight_report(project, [first, second]).splitlines() == [
        f"{first.name}: watertight", f"{second.name}: watertight"]

    result = project.boolean("union")
    assert watertight_report(project, [result]) == f"{result.name}: watertight"
