"""The Add plane tool: which plane is always a labeled choice, and the selection only suggests one."""
import pytest

from meshmaster.project import Project

ON_SELECTED = "The selected plane"
PARALLEL = "Parallel to the selected face or plane"


@pytest.fixture
def window(make_window):
    project = Project.new()
    project.add_shape("box")
    project.select([])
    window = make_window(project)
    window.show()
    window.choose_tool("add_plane")
    return window


def choices(panel):
    return [panel.plane_kind.itemText(i) for i in range(panel.plane_kind.count())]


def enabled(panel, text):
    return panel.plane_kind.model().item(choices(panel).index(text)).isEnabled()


def test_the_choice_is_labeled_and_always_shown(window):
    panel = window.plane_panel
    assert choices(panel) == ["XY", "XZ", "YZ", PARALLEL, ON_SELECTED]
    assert panel.plane_label.text() == "Plane" and panel.plane_label.isVisible()
    assert panel.plane_kind.isVisible() and not enabled(panel, ON_SELECTED)  # only for a photo
    window.project.select_face(window.project.models[0], 0)
    window.refresh()
    assert panel.plane_kind.isVisible()


def test_parallel_can_be_chosen_only_with_one_face_or_plane(window):
    panel, box = window.plane_panel, window.project.models[0]
    assert not enabled(panel, PARALLEL)
    window.project.select_face(box, 0)
    window.refresh()
    assert enabled(panel, PARALLEL)


def test_selecting_one_face_suggests_parallel_and_clearing_it_goes_back(window):
    panel, box = window.plane_panel, window.project.models[0]
    panel.plane_kind.setCurrentText("XZ")
    window.project.select_face(box, 0)
    window.refresh()
    assert panel.plane_kind.currentText() == PARALLEL
    window.project.select([])
    window.refresh()
    assert panel.plane_kind.currentText() == "XZ"  # the axis chosen before


def test_an_axis_plane_can_be_added_while_a_face_is_selected(window):
    panel, project = window.plane_panel, window.project
    project.select_face(project.models[0], 0)
    window.refresh()
    panel.plane_kind.setCurrentText("YZ")
    panel.fields["offset"].setText("2")
    window.apply_tool()
    [plane] = project.planes
    assert plane.axis == "x" and plane.offset == pytest.approx(2)


def test_parallel_with_two_faces_selected_cannot_run(window):
    panel, project = window.plane_panel, window.project
    box = project.models[0]
    project.select_face(box, 0)
    window.refresh()
    assert panel.plane_kind.currentText() == PARALLEL
    first = project.face_selection[0].triangles
    other = next(i for i in range(len(box.mesh.triangles)) if i not in first)  # a triangle of another face
    project.select_face(box, other, add=True)
    window.refresh()
    assert len(project.face_selection) == 2
    assert not panel.button.isEnabled()
    assert "just one" in panel.hint_text()


def test_the_offset_shows_the_project_unit(window):
    from meshmaster.status import UNIT_SHORT

    assert window.plane_panel.offset_unit.text() == UNIT_SHORT[window.project.unit]
