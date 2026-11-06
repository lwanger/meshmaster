import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project

VTK_WIREFRAME = 1
VTK_SURFACE = 2


@pytest.fixture
def window(qapp=None):
    app = QApplication.instance() or QApplication([])
    project = Project.new()
    project.add_shape("box")
    second = project.add_shape("box")
    project.select([second])
    project.translate(x=10)
    project.select([])
    win = MainWindow(project)
    win.resize(1280, 800)
    win.show()
    QApplication.processEvents()
    yield win
    win.close()


def representation(window, model):
    return window.viewport._actors[id(model)].GetProperty().GetRepresentation()


def test_models_are_shaded_by_default(window):
    assert not any(m.wireframe for m in window.project.models)
    assert representation(window, window.project.models[0]) == VTK_SURFACE


def test_a_model_row_button_shows_that_model_as_wireframe(window):
    window._rows[0].wire.click()

    assert window.project.models[0].wireframe is True
    assert window.project.models[1].wireframe is False
    assert representation(window, window.project.models[0]) == VTK_WIREFRAME
    assert representation(window, window.project.models[1]) == VTK_SURFACE
    assert window._rows[0].wire.isChecked()


def test_clicking_again_shows_the_model_shaded(window):
    window._rows[0].wire.click()
    window._rows[0].wire.click()

    assert window.project.models[0].wireframe is False
    assert representation(window, window.project.models[0]) == VTK_SURFACE


def test_a_group_row_button_switches_all_its_members(window):
    project = window.project
    project.group(project.models, name="Pair")
    window.refresh()

    group_row = next(row for row, entry in zip(window._rows, window._entries) if entry[0] == "group")
    group_row.wire.click()

    assert all(m.wireframe for m in project.models)
    assert all(representation(window, m) == VTK_WIREFRAME for m in project.models)


def test_wireframe_is_saved_with_the_project(window, tmp_path):
    window.project.set_wireframe(window.project.models[1], True)
    path = tmp_path / "wire.meshmaster"
    window.save_project_to(str(path))

    window.open_project_from(str(path))

    assert [m.wireframe for m in window.project.models] == [False, True]


def test_the_project_wire_button_shows_every_model_as_wireframe(window):
    window.all_wire.click()

    assert all(m.wireframe for m in window.project.models)
    assert all(representation(window, m) == VTK_WIREFRAME for m in window.project.models)
    assert window.all_wire.isChecked()


def test_the_project_wire_button_shades_everything_when_all_are_wireframe(window):
    window.all_wire.click()
    window.all_wire.click()

    assert not any(m.wireframe for m in window.project.models)
    assert not window.all_wire.isChecked()


def test_the_project_wire_button_turns_every_model_to_wireframe_when_some_are(window):
    window.project.set_wireframe(window.project.models[0], True)
    window.refresh()

    window.all_wire.click()

    assert all(m.wireframe for m in window.project.models)


def test_the_project_wire_button_follows_the_models(window):
    window.all_wire.click()

    window._rows[0].wire.click()

    assert not window.all_wire.isChecked()


def test_a_boolean_of_wireframe_models_gives_a_wireframe_result():
    project = Project.new()
    first = project.add_shape("box")
    second = project.add_shape("box")
    project.select([second])
    project.translate(x=10)
    project.select([first, second])
    project.set_wireframe(first, True)
    project.set_wireframe(second, True)

    result = project.boolean("union")

    assert result.wireframe is True


def test_a_boolean_of_shaded_models_gives_a_shaded_result():
    project = Project.new()
    first = project.add_shape("box")
    second = project.add_shape("box")
    project.select([second])
    project.translate(x=10)
    project.select([first, second])

    result = project.boolean("union")

    assert result.wireframe is False


def test_a_boolean_of_mixed_models_gives_a_shaded_result():
    project = Project.new()
    first = project.add_shape("box")
    second = project.add_shape("box")
    project.select([second])
    project.translate(x=10)
    project.select([first, second])
    project.set_wireframe(first, True)

    result = project.boolean("union")

    assert result.wireframe is False


def test_wireframe_does_not_change_the_geometry_or_the_exported_file(tmp_path):
    project = Project.new()
    box = project.add_shape("box")
    project.select([box])
    shaded_path = tmp_path / "shaded.stl"
    project.export_stl(shaded_path)
    triangles = box.mesh.triangles.copy()

    project.set_wireframe(box, True)
    wire_path = tmp_path / "wire.stl"
    project.export_stl(wire_path)

    assert np.array_equal(box.mesh.triangles, triangles)
    assert shaded_path.read_bytes() == wire_path.read_bytes()
