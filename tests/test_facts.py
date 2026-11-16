import numpy as np
import pytest

from meshmaster.facts import FactsCard, facts_for, mesh_volume
from meshmaster.project import Project


def mm_project(size=(30, 30, 20)):
    project = Project.new()
    project.set_unit("millimeter")
    box = project.add_shape("box", size=size)
    project.select([box])
    return project, box


def test_nothing_selected_has_no_facts():
    project = Project.new()
    project.add_shape("box")
    project.select([])
    assert facts_for(project) is None


def test_a_box_in_millimeters_has_its_size_volume_triangles_and_a_closed_surface():
    project, _ = mm_project()
    facts = facts_for(project)
    assert facts.size_text() == "30.00 × 30.00 × 20.00 mm"
    assert facts.volume_text() == "18.0 cm³"
    assert facts.triangles_text() == "12"
    assert facts.surface_text() == "Closed"


def test_small_volumes_stay_in_cubic_millimeters():
    project, _ = mm_project((5, 5, 5))
    assert facts_for(project).volume_text() == "125.0 mm³"


def test_volume_is_in_the_project_unit_cubed_outside_millimeters():
    project = Project.new()
    project.select([project.add_shape("box", size=(2, 3, 4))])
    facts = facts_for(project)
    assert facts.volume_text() == "24.0 cm³"
    assert facts.size_text() == "2.00 × 3.00 × 4.00 cm"


def test_the_size_covers_everything_selected_and_the_volumes_add_up():
    project = Project.new()
    project.set_unit("millimeter")
    a = project.add_shape("box", size=(10, 10, 10))
    b = project.add_shape("box", size=(10, 10, 10))
    project.select([a, b])
    facts = facts_for(project)
    assert facts.triangles == 24
    assert facts.volume == pytest.approx(2000)


def test_an_open_surface_is_reported_open():
    project, box = mm_project()
    box.mesh = type(box.mesh)(box.mesh.vertices, box.mesh.triangles[:-1])
    assert facts_for(project).surface_text() == "Open"


def test_the_volume_formula_matches_a_known_tetrahedron():
    vertices = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=float)
    triangles = np.array([[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]])
    assert abs(mesh_volume(vertices, triangles)) == pytest.approx(1 / 6)


def test_the_card_is_hidden_until_something_is_selected_and_shows_the_facts(qapp):
    card = FactsCard()
    card.show_facts(None)
    assert card.isHidden()
    project, _ = mm_project()
    card.show_facts(facts_for(project))
    assert not card.isHidden()
    assert card.texts() == {"Size": "30.00 × 30.00 × 20.00 mm", "Volume": "18.0 cm³", "Triangles": "12",
                            "Surface": "Closed"}
