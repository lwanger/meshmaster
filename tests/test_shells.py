import numpy as np
import pytest
from smlibpy import Mesh

from meshmaster.project import Model, Project
from meshmaster.shells import overlapping_shells


def two_boxes_in_one_mesh(offset_x):
    """Two separate box surfaces stored as one mesh, the second moved along x by offset_x."""
    box = Project.new().add_shape("box").mesh
    count = len(box.vertices)
    vertices = np.vstack([box.vertices, box.vertices + [offset_x, 0, 0]])
    triangles = np.vstack([box.triangles, box.triangles + count])
    return Mesh(vertices, triangles)


def test_a_single_box_has_no_overlapping_parts():
    box = Project.new().add_shape("box").mesh

    assert overlapping_shells(box) == []


def test_parts_that_are_apart_do_not_count_as_overlapping():
    assert overlapping_shells(two_boxes_in_one_mesh(5)) == []


def test_parts_that_cut_through_each_other_are_reported():
    assert overlapping_shells(two_boxes_in_one_mesh(0.5)) == [(0, 1)]


def test_a_boolean_on_a_model_whose_parts_cut_through_each_other_says_why():
    project = Project.new()
    tangled = Model(two_boxes_in_one_mesh(0.5), load_unit="centimeter", name="Finger")
    project.models.append(tangled)
    other = project.add_shape("box")
    project.select([tangled, other])

    with pytest.raises(ValueError) as error:
        project.boolean("intersection")

    message = str(error.value)
    assert "Finger is made of parts that cut through each other" in message
    assert "part 1 and part 2" in message
    assert len(project.models) == 2  # nothing was changed


def test_a_boolean_still_works_when_the_parts_are_apart():
    project = Project.new()
    apart = Model(two_boxes_in_one_mesh(5), load_unit="centimeter", name="Pair")
    project.models.append(apart)
    other = project.add_shape("box")
    project.select([apart, other])

    project.boolean("union")

    assert len(project.models) == 1


def test_a_union_of_two_overlapping_copies_of_a_clean_model_works():
    project = Project.new()
    first = project.add_shape("sphere")
    second = project.add_shape("sphere")
    project.select([second])
    project.translate(x=2)
    project.select([first, second])

    result = project.boolean("union")

    assert len(result.mesh.triangles) > 0
    assert len(project.models) == 1
