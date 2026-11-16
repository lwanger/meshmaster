import os
import zipfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.measure import CENTER_COLOR, MAXIMUM_COLOR, MINIMUM_COLOR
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


def test_parallel_faces_give_zero_angle_and_one_center_to_center_distance():
    project = Project.new()
    box = project.add_shape("box", size=(2, 1, 1))  # sits on z = 0 to 1
    select_faces(project, (box, [0, 0, 1]), (box, [0, 0, -1]))

    m = project.measurement()
    assert m.parallel
    assert m.angle == pytest.approx(0.0)
    (distance,) = m.distances
    assert distance.label == "Center to center"
    assert distance.value == pytest.approx(1.0)  # top center at z = 1, bottom center at z = 0
    assert distance.color == CENTER_COLOR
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
    assert labels == ["Minimum", "Maximum", "Center to center"]
    minimum, maximum, center = m.distances
    assert minimum.value == pytest.approx(0.0)  # they share an edge
    assert maximum.value == pytest.approx(np.sqrt(6))  # opposite corners: 2, 1 and 1 along each side
    assert center.value == pytest.approx(np.sqrt(1.25))  # (0, 0, 1) to (1, 0, 0.5)
    assert [d.color for d in m.distances] == [MINIMUM_COLOR, MAXIMUM_COLOR, CENTER_COLOR]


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


def test_center_to_center_joins_the_face_centers():
    project = Project.new()
    first, second = angled_pair(project)
    select_faces(project, (first, [0, 0, 1]), (second, [-1, 0, 0]))

    center = project.measurement().distances[2]
    assert center.value == pytest.approx(2.5)  # (0, 0, 1) to (2, 0, 2.5): sqrt(4 + 2.25)
    assert np.allclose(center.start, [0, 0, 1])
    assert np.allclose(center.end, [2, 0, 2.5])


def test_the_measurement_is_worked_out_from_the_selection_and_not_stored(tmp_path):
    project = Project.new()
    first, second = angled_pair(project)
    select_faces(project, (first, [0, 0, 1]), (second, [-1, 0, 0]))
    assert project.measurement() is not None
    project.save(tmp_path / "scene.meshmaster")
    with zipfile.ZipFile(tmp_path / "scene.meshmaster") as archive:
        assert "measure" not in archive.read("project.json").decode()

    project.select_face(first, face_index(first, [0, 0, 1]))  # deselects the top, leaving one face
    assert project.measurement() is None


# The measure section in the right pane and the lines in the 3D view.

STATUS_EMPTY = "Select two faces (polygons) or planes to measure."


def test_the_status_line_shows_each_reading_in_its_color_and_the_project_unit(window):
    project = window.project
    box = project.add_shape("box", size=(2, 1, 1))
    select_faces(project, (box, [0, 0, 1]), (box, [1, 0, 0]))
    window.refresh()

    text = window.measure_hint.text()
    assert "Angle 90.0°" in text
    assert "Minimum 0.00 cm" in text
    assert "Maximum 2.45 cm" in text
    assert "Center to center 1.12 cm" in text
    for color in (MINIMUM_COLOR, MAXIMUM_COLOR, CENTER_COLOR):
        assert color in text


def test_parallel_faces_show_the_angle_and_one_center_distance(window):
    project = window.project
    box = project.add_shape("box", size=(2, 1, 1))
    select_faces(project, (box, [0, 0, 1]), (box, [0, 0, -1]))
    window.refresh()
    assert "Angle 0.0°" in window.measure_hint.text()
    assert "Center to center 1.00 cm" in window.measure_hint.text()
    assert "Minimum" not in window.measure_hint.text()


def test_a_face_and_a_plane_show_the_gap_when_parallel_and_only_the_angle_otherwise(window):
    project = window.project
    box = project.add_shape("box", size=(2, 1, 1))
    plane = project.add_plane_at([0, 0, 3], [0, 0, 1])
    project.select_items([], [plane])
    project.select_face(box, face_index(box, [0, 0, 1]))
    window.refresh()
    assert "Center to plane 2.00 cm" in window.measure_hint.text()

    project.select_items([], [project.add_plane_at([3, 0, 0], [1, 0, 0])])
    project.select_face(box, face_index(box, [0, 0, 1]))
    window.refresh()
    assert "Angle 90.0°" in window.measure_hint.text()
    assert "Center to plane" not in window.measure_hint.text()


def test_the_status_line_asks_for_two_faces_or_planes_when_there_are_not_two(window):
    project = window.project
    window.refresh()
    assert window.measure_hint.text() == STATUS_EMPTY

    box = project.add_shape("box", size=(2, 1, 1))
    select_faces(project, (box, [0, 0, 1]), (box, [0, 0, -1]), (box, [1, 0, 0]))
    window.refresh()
    assert window.measure_hint.text() == STATUS_EMPTY


def test_the_status_line_has_room_for_three_digit_readings(window):
    from meshmaster.status import MEASURE_WIDTH_SAMPLE
    fits = window.measure_hint.fontMetrics().horizontalAdvance(MEASURE_WIDTH_SAMPLE)
    assert window.measure_hint.minimumWidth() >= fits


def test_the_measure_tool_lists_the_readings_one_per_line(window):
    window.choose_tool("measure")
    assert window.measure_panel.text() == "Click two faces or planes. Click a third to start again."


def test_ctrl_shift_click_adds_a_second_plane_to_the_selection(window, monkeypatch):
    from PySide6.QtCore import QPointF
    from PySide6.QtTest import QTest

    window.show()
    project = window.project
    first = project.add_plane_at([0, 0, 0], [0, 0, 1])
    second = project.add_plane_at([0, 0, 5], [0, 0, 1])
    viewport = window.viewport
    target = {"plane": first}
    monkeypatch.setattr(viewport, "pick_at", lambda x, y: ("plane", target["plane"]))
    monkeypatch.setattr(viewport, "pick_face_at", lambda x, y: (None, -1))
    center = QPointF(viewport.width() / 2, viewport.height() / 2).toPoint()
    both = Qt.ShiftModifier | Qt.ControlModifier

    QTest.mouseClick(viewport, Qt.LeftButton, both, center)
    target["plane"] = second
    QTest.mouseClick(viewport, Qt.LeftButton, both, center)

    assert len(project.plane_selection) == 2
    assert project.plane_selection[0] is first and project.plane_selection[1] is second


def hex_to_rgb(color):
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))


def test_the_measurement_lines_are_drawn_in_their_colors_and_cleared(window):
    project = window.project
    box = project.add_shape("box", size=(2, 1, 1))
    select_faces(project, (box, [0, 0, 1]), (box, [1, 0, 0]))
    window.refresh()

    actors = window.viewport._measure_actors
    assert len(actors) == 3
    for actor, color in zip(actors, [MINIMUM_COLOR, MAXIMUM_COLOR, CENTER_COLOR]):
        assert np.allclose(actor.GetProperty().GetColor(), hex_to_rgb(color), atol=0.01)
        assert actor.GetMapper().GetScalarVisibility() == 0  # one solid color, not a blend along the line

    project.select_items()
    window.refresh()
    assert window.viewport._measure_actors == []


# Planes: a face and a plane, or two planes.

def test_a_face_and_a_parallel_plane_give_one_distance_from_the_face_center_to_the_plane():
    project = Project.new()
    box = project.add_shape("box", size=(2, 1, 1))  # top face at z = 1
    plane = project.add_plane_at([0, 0, 3], [0, 0, 1])
    project.select_items([], [plane])
    project.select_face(box, face_index(box, [0, 0, 1]))

    m = project.measurement()
    assert m.kind == "face-plane"
    assert m.parallel and m.angle == pytest.approx(0.0)
    (distance,) = m.distances
    assert distance.label == "Center to plane"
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
    (line,) = window.viewport._measure_actors  # the one center-to-center line
    assert overlay.GetActors().IsItemPresent(line)


# Speed and the cases a faster method could get wrong.

def big_slab_and_tilted_box(project, lift):
    """A 10 x 10 slab with its top at z = 1, and a unit box tilted 30 degrees about x, its middle `lift` above z = 0."""
    slab = project.add_shape("box", size=(10, 10, 1))
    box = project.add_shape("box")
    project.select_items([box], [])
    project.rotate("x", 30)
    project.translate(z=lift)
    return slab, box


def tilted_bottom(box):
    """The face of the tilted box that was its bottom: the one facing mostly down."""
    best, lowest = None, 0.0
    for i in range(len(box.mesh.triangles)):
        v = box.mesh.vertices[box.mesh.triangles[i]]
        n = np.cross(v[1] - v[0], v[2] - v[0])
        n = n / np.linalg.norm(n)
        if n[2] < lowest:
            best, lowest = i, n[2]
    return best


def test_minimum_distance_from_a_corner_to_the_middle_of_a_larger_face():
    """The closest point on the big face is in its middle, not on its outline."""
    project = Project.new()
    slab, box = big_slab_and_tilted_box(project, lift=3)
    index = tilted_bottom(box)
    project.select_face(slab, face_index(slab, [0, 0, 1]))
    project.select_face(box, index, add=True)

    region = project.face_selection[1][1]
    corners = box.mesh.vertices[np.unique(box.mesh.triangles[list(region)])]
    expected = corners[:, 2].min() - 1.0  # the lowest corner of the tilted face, above the slab's top at z = 1

    minimum = project.measurement().distances[0]
    assert expected > 0.5
    assert minimum.value == pytest.approx(expected)
    assert minimum.start[2] == pytest.approx(1.0)  # on the slab's top


def test_minimum_distance_is_zero_when_one_face_passes_through_the_middle_of_another():
    project = Project.new()
    slab, box = big_slab_and_tilted_box(project, lift=0.7)  # the tilted box now pokes through the slab's top
    project.select_face(slab, face_index(slab, [0, 0, 1]))
    side = face_index(box, [1, 0, 0])  # a side face of the box, which crosses z = 1 well inside the slab's top
    project.select_face(box, side, add=True)

    minimum = project.measurement().distances[0]
    assert minimum.value == pytest.approx(0.0)
    assert minimum.start[2] == pytest.approx(1.0)


def test_measuring_between_two_round_caps_is_quick():
    import time

    from meshmaster import shapes

    project = Project.new()
    old = shapes.SEGMENTS
    shapes.SEGMENTS = 128
    try:
        first = project.add_shape("cylinder")
        second = project.add_shape("cylinder")
    finally:
        shapes.SEGMENTS = old
    project.select_items([second], [])
    project.rotate("x", 40)
    project.translate(x=3)
    project.select_face(first, face_index(first, [0, 0, 1]))
    project.select_face(second, tilted_bottom(second), add=True)
    assert len(project.face_selection[0][1]) == 128

    started = time.perf_counter()
    measurement = project.measurement()
    elapsed = time.perf_counter() - started

    assert not measurement.parallel
    assert elapsed < 0.5  # it was about 14 seconds before the review


def test_the_measurement_is_worked_out_once_for_the_same_selection(monkeypatch):
    import meshmaster.project as project_module

    project = Project.new()
    first, second = angled_pair(project)
    select_faces(project, (first, [0, 0, 1]), (second, [-1, 0, 0]))
    calls = []
    real = project_module.measure
    monkeypatch.setattr(project_module, "measure", lambda *items: (calls.append(1), real(*items))[1])

    one = project.measurement()
    two = project.measurement()
    assert one is two and calls == [1]

    project.select_items([second], [])
    project.translate(x=1)  # the geometry changed, so it is worked out again
    select_faces(project, (first, [0, 0, 1]), (second, [-1, 0, 0]))
    assert project.measurement() is not one
