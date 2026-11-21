import numpy as np
import pytest

from meshmaster.project import Project


def volume(model):
    tris = model.triangles
    return float(np.einsum("ij,ij->i", tris[:, 0], np.cross(tris[:, 1], tris[:, 2])).sum() / 6.0)


def two_overlapping_boxes():
    project = Project.new()
    a = project.add_shape("box", size=(2, 2, 2))
    b = project.add_shape("box", size=(2, 2, 2))
    project.select([b])
    project.translate(x=1.0)
    return project, a, b


def test_union_joins_two_models_into_one_with_their_combined_volume():
    project, a, b = two_overlapping_boxes()
    project.select([a, b])

    project.boolean("union")

    assert len(project.models) == 1
    assert np.isclose(volume(project.models[0]), 12.0, atol=1e-3)


def test_intersection_keeps_the_overlap():
    project, a, b = two_overlapping_boxes()
    project.select([a, b])

    project.boolean("intersection")

    assert len(project.models) == 1
    assert np.isclose(volume(project.models[0]), 4.0, atol=1e-3)


def test_difference_subtracts_the_others_from_the_first():
    project, a, b = two_overlapping_boxes()
    project.select([a, b])

    project.boolean("difference")

    assert len(project.models) == 1
    assert np.isclose(volume(project.models[0]), 4.0, atol=1e-3)


def test_keep_originals_leaves_the_inputs_in_the_project():
    project, a, b = two_overlapping_boxes()
    project.select([a, b])

    project.boolean("union", keep_originals=True)

    assert len(project.models) == 3
    assert project.selection == [project.models[2]]


def test_result_becomes_the_selection():
    project, a, b = two_overlapping_boxes()
    project.select([a, b])

    project.boolean("union")

    assert project.selection == [project.models[0]]


def test_undo_restores_the_inputs():
    project, a, b = two_overlapping_boxes()
    project.select([a, b])
    project.boolean("union")

    project.undo()

    assert project.models == [a, b]
    assert np.isclose(volume(a), 8.0, atol=1e-3)


def test_boolean_needs_at_least_two_models():
    project, a, b = two_overlapping_boxes()
    project.select([a])

    with pytest.raises(ValueError):
        project.boolean("union")


def test_difference_takes_an_explicit_base_model():
    from meshmaster.project import Project

    project = Project.new()
    a = project.add_shape("box")
    b = project.add_shape("box")
    project.select([b])
    project.translate(x=10)
    project.select([a, b])

    result = project.boolean("difference", base=b)

    pts = result.mesh.vertices
    assert np.isclose((pts[:, 0].max() + pts[:, 0].min()) / 2, 10)


def test_difference_with_a_base_outside_the_selection_is_refused():
    import pytest
    from meshmaster.project import Project

    project = Project.new()
    a = project.add_shape("box")
    b = project.add_shape("box")
    project.select([a])

    with pytest.raises(ValueError):
        project.boolean("difference", base=b)


def test_an_intersection_of_models_that_do_not_overlap_is_refused_and_changes_nothing():
    project = Project.new()
    a = project.add_shape("box")
    b = project.add_shape("box")
    project.select([b])
    project.translate(x=10)
    project.select([a, b])

    with pytest.raises(ValueError, match="do not overlap"):
        project.boolean("intersection")

    assert project.models == [a, b]


def test_subtract_can_keep_a_whole_group_as_the_base():
    from meshmaster.project import Project

    project = Project.new()
    a = project.add_shape("box")
    b = project.add_shape("box")
    project.select([b])
    project.translate(x=10)
    group = project.group([a, b])
    cutter = project.add_shape("box")
    project.select([a, b, cutter])
    project.translate(x=0.25)  # cutter now overlaps part of box A only
    project.select([a, b, cutter])

    result = project.boolean("difference", base=group)

    xs = result.mesh.vertices[:, 0]
    assert xs.max() > 10  # box B survives, so the group was kept whole


def test_a_base_group_must_be_fully_selected():
    import pytest
    from meshmaster.project import Project

    project = Project.new()
    a = project.add_shape("box")
    b = project.add_shape("box")
    group = project.group([a, b])
    cutter = project.add_shape("box")
    project.select([a, cutter])

    with pytest.raises(ValueError, match="every model in the base group"):
        project.boolean("difference", base=group)


def test_boolean_results_are_named_after_their_operation_and_numbered():
    from meshmaster.project import Project

    project = Project.new()
    a = project.add_shape("box")
    b = project.add_shape("box")
    project.select([b])
    project.translate(x=10)
    project.select([a, b])
    union = project.boolean("union")

    c = project.add_shape("box")
    project.select([union, c])
    subtraction = project.boolean("difference")

    d = project.add_shape("box")
    e = project.add_shape("box")
    project.select([d])
    project.translate(x=0.5)
    project.select([d, e])
    intersection = project.boolean("intersection")

    f = project.add_shape("box")
    g = project.add_shape("box")
    project.select([f, g])
    union_two = project.boolean("union")

    assert union.name == "Union 1"
    assert subtraction.name == "Subtraction 1"
    assert intersection.name == "Intersection 1"
    # The first union was consumed by the subtraction, so its number is free again (as with shapes).
    assert union_two.name == "Union 1"


def test_a_boolean_the_kernel_refuses_becomes_a_clear_message(monkeypatch):
    from smlibpy import Mesh, ModelingError

    from meshmaster.project import Project

    project = Project.new()
    project.add_shape("box")
    project.add_shape("box")
    project.select(project.models)

    def refuse(self, other):
        raise ModelingError("mesh difference: the kernel's mesh Boolean returned an open mesh")

    monkeypatch.setattr(Mesh, "__sub__", refuse)
    with pytest.raises(ValueError, match="could not be combined cleanly"):
        project.boolean("difference", base=project.models[0])
    assert len(project.models) == 2


def test_a_boolean_the_mesh_kernel_refuses_falls_back_to_exact_solids():
    """A small solid through a big flat face (a period of text through a box) can defeat the triangle boolean;
    the exact-solid route handles it (found with Text, ticket 39)."""
    import numpy as np
    from meshmaster import fonts
    from meshmaster.project import Project
    for operation in ("difference", "union"):
        project = Project.new()
        project.add_shape("box", size=(60, 20, 5), name="B")
        text = project.add_text("It's...", size=8, thickness=2, name="T")
        text.mesh.vertices[:, 2] -= 1  # the letters now cross the bottom face of the box
        project.select(["B", "T"])
        result = project.boolean(operation, base="B")
        assert len(result.mesh.triangles) > 12
        assert (result.volume < 6000) if operation == "difference" else (result.volume > 6000)
