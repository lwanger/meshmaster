import numpy as np
import pytest

from meshmaster.project import Project


def box_project():
    project = Project.new()
    box = project.add_shape("box")
    project.select([box])
    return project, box


def volume(model):
    v, t = model.mesh.vertices, model.mesh.triangles
    tri = v[t]
    return float(np.sum(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2]))) / 6)


def test_a_plane_is_added_with_an_axis_and_an_offset():
    project = Project.new()
    plane = project.add_plane("x", 2.5)

    assert plane.axis == "x"
    assert plane.offset == 2.5
    assert project.planes == [plane]


def test_a_plane_must_be_axis_aligned_to_start():
    with pytest.raises(ValueError, match="axis"):
        Project.new().add_plane("w", 0.0)


def test_splitting_a_box_gives_two_closed_halves_that_add_up_to_the_box():
    project, box = box_project()
    original_volume = volume(box)
    lo, hi = box.mesh.vertices[:, 0].min(), box.mesh.vertices[:, 0].max()
    plane = project.add_plane("x", (lo + hi) / 2)

    project.split(plane)

    assert box not in project.models
    assert len(project.models) == 2
    assert all(project.is_watertight(m) for m in project.models)
    assert sum(volume(m) for m in project.models) == pytest.approx(original_volume)
    assert project.selection == project.models


def test_splitting_leaves_the_other_models_alone():
    project, box = box_project()
    sphere = project.add_shape("sphere")
    project.select([box])
    lo, hi = box.mesh.vertices[:, 0].min(), box.mesh.vertices[:, 0].max()
    plane = project.add_plane("x", (lo + hi) / 2)

    project.split(plane)

    assert sphere in project.models


def test_a_model_that_is_not_closed_is_refused_and_nothing_changes():
    project, box = box_project()
    box.mesh.triangles = box.mesh.triangles[1:]
    plane = project.add_plane("x", 0.0)

    with pytest.raises(ValueError, match="closed"):
        project.split(plane)

    assert box in project.models


def test_undo_brings_back_the_model_that_was_split():
    project, box = box_project()
    lo, hi = box.mesh.vertices[:, 0].min(), box.mesh.vertices[:, 0].max()
    plane = project.add_plane("x", (lo + hi) / 2)
    project.split(plane)

    project.undo()

    assert box in project.models
    assert len(project.models) == 1


def test_planes_are_saved_with_the_project(tmp_path):
    project = Project.new()
    project.add_plane("y", -1.25)
    path = tmp_path / "planes.meshmaster"
    project.save(path)

    reopened = Project.open(path)

    assert [(p.axis, p.offset) for p in reopened.planes] == [("y", -1.25)]


def test_a_cut_that_leaves_an_open_half_is_refused_and_nothing_changes(monkeypatch):
    import pyvista

    def open_sheet(self, normal, origin, **kwargs):
        # a single triangle: not a closed surface
        return pyvista.PolyData(np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype=float),
                                np.array([3, 0, 1, 2]))

    monkeypatch.setattr(pyvista.PolyData, "clip_closed_surface", open_sheet)
    project, box = box_project()
    plane = project.add_plane("x", 0.0)

    with pytest.raises(ValueError, match="open"):
        project.split(plane)

    assert box in project.models
    assert len(project.models) == 1


def test_models_the_plane_does_not_cut_are_left_and_the_others_are_split():
    project = Project.new()
    cut = project.add_shape("box")
    far = project.add_shape("box")
    far_index = project.models.index(far)
    project.models[far_index].mesh = type(far.mesh)(far.mesh.vertices + [50.0, 0.0, 0.0], far.mesh.triangles)
    plane = project.add_plane("x", 0.0)
    project.select([cut, far])

    project.split(plane)

    assert project.last_skipped == [far.name]
    assert far in project.models
    assert len(project.models) == 3
    assert [m.name for m in project.selection] == [f"{cut.name} low", f"{cut.name} high"]


def test_keep_above_or_below_keeps_one_piece_under_the_same_name():
    for keep in ("above", "below"):
        project = Project.new()
        box = project.add_shape("box", size=(1, 1, 4))
        plane = project.add_plane("z", 1.0)
        project.select([box])
        project.split(plane, keep=keep)
        assert project.last_skipped == [] and len(project.models) == 1
        kept = project.models[0]
        assert kept.name == box.name and project.selection == [kept]
        assert volume(kept) == pytest.approx(3.0 if keep == "above" else 1.0)
        z = kept.mesh.vertices[:, 2]
        assert (z.min(), z.max()) == pytest.approx((1.0, 4.0) if keep == "above" else (0.0, 1.0))
        project.undo()
        assert project.models == [box]


def test_keep_leaves_a_model_the_plane_misses_alone():
    project = Project.new()
    box = project.add_shape("box")
    plane = project.add_plane("z", 50.0)
    project.select([box])
    with pytest.raises(ValueError, match="does not cut"):
        project.split(plane, keep="above")
    assert project.models == [box]


def test_split_panel_keep_choice_and_hint(make_window):
    project = Project.new()
    box = project.add_shape("box", size=(1, 1, 4))
    plane = project.add_plane("z", 1.0)
    project.select_items([box], [plane])
    panel = make_window(project).split_panel
    panel.update_enabled()
    assert [panel.keep.itemText(i) for i in range(3)] == ["Both pieces", "Above the plane", "Below the plane"]
    panel.keep.setCurrentIndex(1)
    assert plane.name in panel._hint.text() and "above" in panel._hint.text()
    panel.apply()
    assert len(project.models) == 1 and project.models[0].name == box.name
