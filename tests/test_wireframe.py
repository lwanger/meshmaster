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


def test_the_w_action_shows_the_selected_model_as_wireframe_and_the_row_says_wire(window):
    window.click_row(0)

    window.wire_selection_action.trigger()

    assert window.project.models[0].wireframe is True
    assert window.project.models[1].wireframe is False
    assert representation(window, window.project.models[0]) == VTK_WIREFRAME
    assert representation(window, window.project.models[1]) == VTK_SURFACE
    assert "wire" in window.model_list.row_labels(0)
    assert "wire" not in window.model_list.row_labels(1)


def test_the_w_action_again_shows_the_model_shaded(window):
    window.click_row(0)
    window.wire_selection_action.trigger()
    window.wire_selection_action.trigger()

    assert window.project.models[0].wireframe is False
    assert representation(window, window.project.models[0]) == VTK_SURFACE
    assert "wire" not in window.model_list.row_labels(0)


def test_wireframe_on_a_selected_group_switches_all_its_members_and_the_group_row_says_wire(window):
    project = window.project
    project.group(project.models, name="Pair")
    window.refresh()

    window.click_row(0)
    window.wire_selection_action.trigger()

    assert all(m.wireframe for m in project.models)
    assert all(representation(window, m) == VTK_WIREFRAME for m in project.models)
    assert "wire" in window.model_list.row_labels(0)


def test_wireframe_is_saved_with_the_project(window, tmp_path):
    window.project.set_appearance(window.project.models[1], wireframe=True)
    path = tmp_path / "wire.meshmaster"
    window.save_project_to(str(path))

    window.open_project_from(str(path))

    assert [m.wireframe for m in window.project.models] == [False, True]


def test_select_all_then_w_shows_every_model_as_wireframe(window):
    window.select_all_action.trigger()

    window.wire_selection_action.trigger()

    assert all(m.wireframe for m in window.project.models)
    assert all(representation(window, m) == VTK_WIREFRAME for m in window.project.models)


def test_a_boolean_of_wireframe_models_gives_a_wireframe_result():
    project = Project.new()
    first = project.add_shape("box")
    second = project.add_shape("box")
    project.select([second])
    project.translate(x=10)
    project.select([first, second])
    project.set_appearance(first, wireframe=True)
    project.set_appearance(second, wireframe=True)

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
    project.set_appearance(first, wireframe=True)

    result = project.boolean("union")

    assert result.wireframe is False


def test_wireframe_does_not_change_the_geometry_or_the_exported_file(tmp_path):
    project = Project.new()
    box = project.add_shape("box")
    project.select([box])
    shaded_path = tmp_path / "shaded.stl"
    project.export_stl(shaded_path)
    triangles = box.mesh.triangles.copy()

    project.set_appearance(box, wireframe=True)
    wire_path = tmp_path / "wire.stl"
    project.export_stl(wire_path)

    assert np.array_equal(box.mesh.triangles, triangles)
    assert shaded_path.read_bytes() == wire_path.read_bytes()
