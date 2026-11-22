"""Script-friendly selection: a face by the way it points, and all of a model's edges."""
import numpy as np
import pytest

from meshmaster.project import Project


def normal_of(model, face):
    model_, region = face
    vertices, triangles = np.asarray(model_.mesh.vertices), np.asarray(model_.mesh.triangles)
    a, b, c = vertices[triangles[region[0]]]
    n = np.cross(b - a, c - a)
    return n / np.linalg.norm(n)


@pytest.mark.parametrize("name,expected", [
    ("top", (0, 0, 1)), ("bottom", (0, 0, -1)), ("front", (0, -1, 0)), ("back", (0, 1, 0)),
    ("left", (-1, 0, 0)), ("right", (1, 0, 0)),
])
def test_select_face_toward_a_named_side(name, expected):
    project = Project.new()
    box = project.add_shape("box", size=(30, 20, 10))

    project.select_face_toward(box, name)

    assert len(project.face_selection) == 1
    assert normal_of(box, project.face_selection[0]) == pytest.approx(expected)


def test_select_face_toward_takes_a_vector_and_picks_the_largest_such_face():
    project = Project.new()
    cake = project.add_shape("cylinder", diameter=100, height=40)

    project.select_face_toward(cake, (0, 0, 1))

    model, region = project.face_selection[0]
    assert len(region) > 10  # the whole round top, not one triangle


def test_select_face_toward_works_after_a_boolean_and_by_model_name():
    project = Project.new()
    box = project.add_shape("box", size=(40, 20, 20), name="Block")
    hole = project.add_shape("cylinder", diameter=8, height=30)
    project.select([box, hole])
    part = project.boolean("difference")

    project.run_source(f"project.select_face_toward({part.name!r}, 'top')")  # a script may give the name

    assert normal_of(part, project.face_selection[0]) == pytest.approx((0, 0, 1))


def test_select_face_toward_says_so_when_nothing_points_that_way():
    project = Project.new()
    sphere = project.add_shape("sphere")
    cone = project.add_shape("cone")
    with pytest.raises(ValueError, match="no face"):
        project.select_face_toward(cone, (1, 0, 0))
    with pytest.raises(ValueError, match="side"):
        project.select_face_toward(sphere, "sideways")


def test_select_all_edges_selects_every_edge_of_a_box_so_fillet_works():
    project = Project.new()
    plate = project.add_shape("box", size=(20, 20, 6))

    project.select_all_edges(plate)

    assert len(project.edge_selection) == 12
    project.fillet(0.9)
    assert project.describe()["models"][0]["closed"]


def test_select_all_edges_can_add_to_the_selection():
    project = Project.new()
    plate = project.add_shape("box", size=(20, 20, 6))
    project.select_edge(plate, 0)

    project.select_all_edges(plate)

    assert len(project.edge_selection) == 12
