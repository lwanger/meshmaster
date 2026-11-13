import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.measure import CENTRE_COLOR, MAXIMUM_COLOR, MINIMUM_COLOR
from meshmaster.project import Project


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(qapp):
    win = MainWindow(Project.new())
    win.resize(1280, 800)
    yield win
    win.close()


def face_index(model, direction):
    """A triangle whose normal points along direction (a unit vector)."""
    for i in range(len(model.mesh.triangles)):
        v = model.mesh.vertices[model.mesh.triangles[i]]
        n = np.cross(v[1] - v[0], v[2] - v[0])
        if np.dot(n / np.linalg.norm(n), direction) > 0.99:
            return i
    raise AssertionError("no triangle faces that way")


def select_faces(project, *faces):
    """Each face is (model, direction). The faces are added in order."""
    for model, direction in faces:
        project.select_face(model, face_index(model, direction), add=True)


def angled_pair(project):
    """A box of size 2 x 1 x 1 sitting on z = 0 to 1, and a second box moved to x 2 to 4, z 2 to 3.
    The top of the first is at z = 1 and the near side of the second at x = 2, so the two faces
    are perpendicular and do not touch."""
    first = project.add_shape("box", size=(2, 1, 1))
    second = project.add_shape("box", size=(2, 1, 1))
    project.select_items([second], [])
    project.translate(x=3, z=2)
    return first, second


def test_measuring_needs_exactly_two_faces():
    project = Project.new()
    box = project.add_shape("box", size=(2, 1, 1))
    assert project.measurement() is None

    select_faces(project, (box, [0, 0, 1]))
    assert project.measurement() is None

    select_faces(project, (box, [1, 0, 0]), (box, [0, 1, 0]))
    assert project.measurement() is None


def test_parallel_faces_give_zero_angle_and_one_centre_to_centre_distance():
    project = Project.new()
    box = project.add_shape("box", size=(2, 1, 1))  # sits on z = 0 to 1
    select_faces(project, (box, [0, 0, 1]), (box, [0, 0, -1]))

    m = project.measurement()
    assert m.parallel
    assert m.angle == pytest.approx(0.0)
    (distance,) = m.distances
    assert distance.label == "Centre to centre"
    assert distance.value == pytest.approx(1.0)  # top centre at z = 1, bottom centre at z = 0
    assert distance.color == CENTRE_COLOR
    assert np.allclose(distance.start, [0, 0, 1])
    assert np.allclose(distance.end, [0, 0, 0])


def test_perpendicular_touching_faces_give_three_distances():
    project = Project.new()
    box = project.add_shape("box", size=(2, 1, 1))
    select_faces(project, (box, [0, 0, 1]), (box, [1, 0, 0]))  # top and the x = 1 side

    m = project.measurement()
    assert not m.parallel
    assert m.angle == pytest.approx(90.0)
    labels = [d.label for d in m.distances]
    assert labels == ["Minimum", "Maximum", "Centre to centre"]
    minimum, maximum, centre = m.distances
    assert minimum.value == pytest.approx(0.0)  # they share an edge
    assert maximum.value == pytest.approx(np.sqrt(6))  # opposite corners: 2, 1 and 1 along each side
    assert centre.value == pytest.approx(np.sqrt(1.25))  # (0, 0, 1) to (1, 0, 0.5)
    assert [d.color for d in m.distances] == [MINIMUM_COLOR, MAXIMUM_COLOR, CENTRE_COLOR]


def test_minimum_distance_joins_the_closest_points_of_angled_faces():
    project = Project.new()
    first, second = angled_pair(project)
    select_faces(project, (first, [0, 0, 1]), (second, [-1, 0, 0]))

    minimum = project.measurement().distances[0]
    assert minimum.label == "Minimum"
    assert minimum.value == pytest.approx(np.sqrt(2))  # from (1, y, 1) to (2, y, 2)
    assert np.allclose(np.subtract(minimum.end, minimum.start), [1, 0, 1])


def test_maximum_distance_joins_the_farthest_corners():
    project = Project.new()
    first, second = angled_pair(project)
    select_faces(project, (first, [0, 0, 1]), (second, [-1, 0, 0]))

    maximum = project.measurement().distances[1]
    assert maximum.label == "Maximum"
    assert maximum.value == pytest.approx(np.sqrt(14))  # from x = -1 to x = 2, z = 1 to z = 3, y 1 apart
    corners_of_first = {(-1, -0.5, 1), (-1, 0.5, 1), (1, -0.5, 1), (1, 0.5, 1)}
    corners_of_second = {(2, -0.5, 2), (2, 0.5, 2), (2, -0.5, 3), (2, 0.5, 3)}
    assert tuple(np.round(maximum.start, 6)) in corners_of_first
    assert tuple(np.round(maximum.end, 6)) in corners_of_second


def test_centre_to_centre_joins_the_face_centres():
    project = Project.new()
    first, second = angled_pair(project)
    select_faces(project, (first, [0, 0, 1]), (second, [-1, 0, 0]))

    centre = project.measurement().distances[2]
    assert centre.value == pytest.approx(2.5)  # (0, 0, 1) to (2, 0, 2.5): sqrt(4 + 2.25)
    assert np.allclose(centre.start, [0, 0, 1])
    assert np.allclose(centre.end, [2, 0, 2.5])


def test_the_measurement_is_worked_out_from_the_selection_and_not_stored(tmp_path):
    project = Project.new()
    first, second = angled_pair(project)
    select_faces(project, (first, [0, 0, 1]), (second, [-1, 0, 0]))
    assert project.measurement() is not None
    project.save(tmp_path / "scene.json")
    assert "measure" not in (tmp_path / "scene.json").read_text()

    project.select_face(first, face_index(first, [0, 0, 1]))  # deselects the top, leaving one face
    assert project.measurement() is None


# The measure section in the right pane and the lines in the 3D view.

def test_the_measure_section_lists_values_in_the_project_unit_right_aligned(window):
    project = window.project
    box = project.add_shape("box", size=(2, 1, 1))
    select_faces(project, (box, [0, 0, 1]), (box, [1, 0, 0]))
    window.refresh()

    panel = window.measure_panel
    rows = [(name.text(), value.text()) for name, value in panel.rows]
    assert rows == [("Angle", "90.0°"), ("Minimum", "0.00 cm"),
                    ("Maximum", "2.45 cm"), ("Centre to centre", "1.12 cm")]
    for name, value in panel.rows:
        assert value.alignment() & Qt.AlignRight
    minimum_name, minimum_value = panel.rows[1]
    assert MINIMUM_COLOR in minimum_name.styleSheet()
    assert MINIMUM_COLOR in minimum_value.styleSheet()


def test_the_measure_section_asks_for_two_faces_when_there_are_not_two(window):
    window.refresh()
    assert window.measure_panel.rows == []
    assert window.measure_hint.text() == (
        "Shift-click two faces (polygons) to measure the angle and distances between them.")


def test_the_measure_hint_describes_parallel_and_other_faces(window):
    project = window.project
    box = project.add_shape("box", size=(2, 1, 1))
    select_faces(project, (box, [0, 0, 1]), (box, [0, 0, -1]))
    window.refresh()
    assert window.measure_hint.text() == (
        "Parallel faces: centre-to-centre distance, in cm. Angle is 0° when they're parallel.")

    project.select_face(box, face_index(box, [0, 0, 1]))  # a plain click replaces the selection
    project.select_face(box, face_index(box, [1, 0, 0]), add=True)  # top and the +x side
    window.refresh()
    assert window.measure_hint.text().startswith("Minimum is the closest gap")


def test_three_selected_faces_show_the_same_hint_as_no_faces(window):
    project = window.project
    box = project.add_shape("box", size=(2, 1, 1))
    select_faces(project, (box, [0, 0, 1]), (box, [0, 0, -1]), (box, [1, 0, 0]))
    window.refresh()
    assert window.measure_panel.rows == []
    assert window.measure_hint.text().startswith("Shift-click two faces (polygons)")


def hex_to_rgb(color):
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))


def test_the_measurement_lines_are_drawn_in_their_colours_and_cleared(window):
    project = window.project
    box = project.add_shape("box", size=(2, 1, 1))
    select_faces(project, (box, [0, 0, 1]), (box, [1, 0, 0]))
    window.refresh()

    actors = window.viewport._measure_actors
    assert len(actors) == 3
    for actor, color in zip(actors, [MINIMUM_COLOR, MAXIMUM_COLOR, CENTRE_COLOR]):
        assert np.allclose(actor.GetProperty().GetColor(), hex_to_rgb(color), atol=0.01)

    project.select_items()
    window.refresh()
    assert window.viewport._measure_actors == []


# Planes: a face and a plane, or two planes.

def test_a_face_and_a_parallel_plane_give_one_distance_from_the_face_centre_to_the_plane():
    project = Project.new()
    box = project.add_shape("box", size=(2, 1, 1))  # top face at z = 1
    plane = project.add_plane_at([0, 0, 3], [0, 0, 1])
    project.select_items([], [plane])
    project.select_face(box, face_index(box, [0, 0, 1]))

    m = project.measurement()
    assert m.kind == "face-plane"
    assert m.parallel and m.angle == pytest.approx(0.0)
    (distance,) = m.distances
    assert distance.label == "Centre to plane"
    assert distance.value == pytest.approx(2.0)  # z = 1 to z = 3
    assert np.allclose(distance.start, [0, 0, 1])
    assert np.allclose(distance.end, [0, 0, 3])


def test_a_face_tilted_to_a_plane_gives_only_the_angle():
    project = Project.new()
    box = project.add_shape("box", size=(2, 1, 1))
    plane = project.add_plane_at([3, 0, 0], [1, 0, 0])  # the top face is perpendicular to it
    project.select_items([], [plane])
    project.select_face(box, face_index(box, [0, 0, 1]))

    m = project.measurement()
    assert m.kind == "face-plane"
    assert m.angle == pytest.approx(90.0)
    assert not m.parallel
    assert m.distances == ()


def test_parallel_planes_give_the_distance_between_them():
    project = Project.new()
    first = project.add_plane_at([0, 0, 0], [0, 0, 1])
    second = project.add_plane_at([0, 0, 4], [0, 0, -1])
    project.select_items([], [first, second])

    m = project.measurement()
    assert m.kind == "planes"
    assert m.parallel and m.angle == pytest.approx(0.0)
    (distance,) = m.distances
    assert distance.label == "Between planes"
    assert distance.value == pytest.approx(4.0)


def test_planes_that_cross_give_only_an_angle():
    project = Project.new()
    first = project.add_plane_at([0, 0, 0], [0, 0, 1])
    second = project.add_plane_at([0, 0, 0], [1, 0, 0])
    project.select_items([], [first, second])

    m = project.measurement()
    assert m.angle == pytest.approx(90.0)
    assert not m.parallel
    assert m.distances == ()


def test_the_hint_describes_a_face_and_a_plane(window):
    project = window.project
    box = project.add_shape("box", size=(2, 1, 1))
    plane = project.add_plane_at([3, 0, 0], [1, 0, 0])
    project.select_items([], [plane])
    project.select_face(box, face_index(box, [0, 0, 1]))
    window.refresh()
    assert window.measure_hint.text() == "Planes cross the face at an angle, so only the angle is shown."

    project.select_items([], [plane, project.add_plane_at([0, 0, 0], [0, 0, 1])])
    window.refresh()
    assert window.measure_hint.text() == "Planes cross, so only the angle between them is shown."


# Drawing: the highlight is see-through, and the lines are drawn over the solid they cross.

def test_selected_faces_are_translucent(window):
    project = window.project
    box = project.add_shape("box", size=(2, 1, 1))
    select_faces(project, (box, [0, 0, 1]))
    window.refresh()
    assert window.viewport._face_actor.GetProperty().GetOpacity() < 1.0


def test_measurement_lines_are_drawn_over_the_solid_they_cross(window):
    """The line between two opposite faces runs through the box, so it is drawn in an overlay layer
    that is not hidden by the solid's surface."""
    project = window.project
    box = project.add_shape("box", size=(2, 1, 1))
    select_faces(project, (box, [0, 0, 1]), (box, [0, 0, -1]))
    window.refresh()
    overlay = window.viewport._overlay
    assert overlay.GetLayer() > window.viewport.renderer.GetLayer()
    assert overlay.GetActors().GetNumberOfItems() == 1  # the one centre-to-centre line
