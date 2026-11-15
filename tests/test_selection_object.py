"""The selection: models, planes, faces and vertices in one place, changed by replace, toggle and clear."""
import pytest

from meshmaster.project import Project
from meshmaster.selection import Face, Vertex


@pytest.fixture
def scene():
    project = Project.new()
    box = project.add_shape("box")
    sphere = project.add_shape("sphere")
    cone = project.add_shape("cone")
    low = project.add_plane("z", 0)
    high = project.add_plane("z", 1)
    project.selected.clear()
    return project, box, sphere, cone, low, high


def test_replace_sets_exactly_the_items_given_of_every_kind(scene):
    project, box, sphere, cone, low, high = scene
    face = Face(box, (0, 1))
    project.selected.replace([sphere, high, face, Vertex(cone, 3)])

    assert project.selected.models == [sphere]
    assert project.selected.planes == [high]
    assert project.selected.faces == [face]
    assert project.selected.vertices == [Vertex(cone, 3)]

    project.selected.replace([box])
    assert project.selected.items() == [box]


def test_replace_can_be_limited_to_some_kinds_and_keeps_the_others(scene):
    project, box, sphere, cone, low, high = scene
    project.selected.replace([box, low, Face(box, (0, 1))])

    project.selected.replace([Face(sphere, (5,))], kinds={"face"})
    assert project.selected.models == [box] and project.selected.planes == [low]
    assert project.selected.faces == [Face(sphere, (5,))]

    project.selected.replace([high], kinds={"plane"})
    assert project.selected.planes == [high] and project.selected.faces == [Face(sphere, (5,))]


def test_toggle_adds_an_item_or_takes_it_away(scene):
    project, box, sphere, cone, low, high = scene
    for item in (sphere, low, Face(box, (2, 3)), Vertex(box, 1)):
        project.selected.toggle(item)
        assert project.selected.contains(item)
        project.selected.toggle(item)
        assert not project.selected.contains(item)


def test_models_and_planes_stay_in_project_order_and_faces_in_the_order_picked(scene):
    project, box, sphere, cone, low, high = scene
    project.selected.toggle(cone)
    project.selected.toggle(box)
    project.selected.toggle(high)
    project.selected.toggle(low)
    project.selected.toggle(Face(sphere, (9,)))
    project.selected.toggle(Face(box, (1,)))

    assert project.selected.models == [box, cone]  # the first selected model in project order is a boolean's base
    assert project.selected.planes == [low, high]
    assert project.selected.faces == [Face(sphere, (9,)), Face(box, (1,))]


def test_a_face_is_the_same_face_whichever_of_its_triangles_names_it(scene):
    project, box, *_ = scene
    project.selected.replace([Face(box, (4, 5))])
    assert project.selected.contains(Face(box, (4, 5)))
    project.selected.toggle(Face(box, (4, 5)))
    assert project.selected.faces == []


def test_clear_empties_everything_or_only_the_kinds_named(scene):
    project, box, sphere, cone, low, high = scene
    project.selected.replace([box, low, Face(box, (0,)), Vertex(box, 0)])
    project.selected.clear(kinds={"face", "vertex"})
    assert project.selected.items() == [box, low]
    project.selected.clear()
    assert project.selected.items() == [] and project.selected.is_empty()


def test_the_old_names_read_and_write_the_same_selection(scene):
    project, box, sphere, cone, low, high = scene
    project.selection = [sphere]
    project.plane_selection = [low]
    project.face_selection = [(box, (0, 1))]
    assert project.selected.models == [sphere] and project.selected.planes == [low]
    assert project.selected.faces == [Face(box, (0, 1))]
    model, region = project.face_selection[0]  # a face still unpacks as (model, triangles)
    assert model is box and region == (0, 1)


def test_items_of_deleted_models_and_planes_drop_out(scene):
    project, box, sphere, cone, low, high = scene
    project.selected.replace([box, sphere, low, Face(box, (0,)), Vertex(box, 2), Face(sphere, (1,))])
    project.delete([box])
    project.delete_planes([low])
    assert project.selected.items() == [sphere, Face(sphere, (1,))]


def test_every_change_is_reported_once_and_no_change_is_not_reported(scene):
    project, box, *_ = scene
    seen = []
    project.selected.on_change = lambda: seen.append(1)
    project.selected.replace([box])
    project.selected.replace([box])  # the same selection again
    project.selected.toggle(box)
    project.selected.clear()  # already empty
    assert seen == [1, 1]


def test_picking_a_vertex_replaces_or_toggles_vertices_only(scene):
    project, box, sphere, cone, low, high = scene
    project.selected.replace([box, low])
    project.select_vertex(box, 4)
    project.select_vertex(box, 6, add=True)
    assert project.selected.vertices == [Vertex(box, 4), Vertex(box, 6)]
    assert project.selected.models == [box] and project.selected.planes == [low]
    project.select_vertex(sphere, 0)
    assert project.selected.vertices == [Vertex(sphere, 0)]
