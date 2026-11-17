import numpy as np
import pytest

from meshmaster import faces, settings
from meshmaster.project import Project


def signed_volume(mesh):
    tri = mesh.vertices[mesh.triangles]
    return float(np.sum(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2]))) / 6)


def normals_and_centers(mesh):
    tri = mesh.vertices[mesh.triangles]
    return np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), tri.mean(axis=1)


def made(kind, **sizes):
    return Project.new().add_shape(kind, segments=64, **sizes).mesh


def test_tube_is_closed_standing_on_z0_with_the_right_volume():
    mesh = made("tube", outer_diameter=10, inner_diameter=6, height=4)
    assert faces.is_closed(mesh)
    assert np.isclose(mesh.vertices[:, 2].min(), 0) and np.isclose(mesh.vertices[:, 2].max(), 4)
    assert signed_volume(mesh) == pytest.approx(np.pi * (25 - 9) * 4, rel=0.01)
    normals, centers = normals_and_centers(mesh)
    radial = np.hypot(centers[:, 0], centers[:, 1])
    outward = np.einsum("ij,ij->i", normals[:, :2], centers[:, :2])
    assert np.all(outward[radial > 4.5] > 0)  # outer wall faces away from the axis
    assert np.all(outward[radial < 3.5] < 0)  # inner wall faces into the hole, out of the solid
    assert np.all(normals[np.isclose(centers[:, 2], 4), 2] > 0)
    assert np.all(normals[np.isclose(centers[:, 2], 0), 2] < 0)


def test_tube_needs_inner_smaller_than_outer():
    with pytest.raises(ValueError, match="inner diameter must be smaller"):
        Project.new().add_shape("tube", outer_diameter=5, inner_diameter=5, height=1)


def test_torus_is_closed_with_the_right_volume():
    mesh = made("torus", ring_diameter=10, thickness=2)
    assert faces.is_closed(mesh)
    assert mesh.vertices[:, 2].min() == pytest.approx(0, abs=1e-9)
    assert signed_volume(mesh) == pytest.approx(2 * np.pi**2 * 5 * 1, rel=0.03)
    normals, centers = normals_and_centers(mesh)
    flat = np.hypot(centers[:, 0], centers[:, 1])
    core = np.column_stack([5 * centers[:, 0] / flat, 5 * centers[:, 1] / flat, np.ones(len(centers))])
    assert np.all(np.einsum("ij,ij->i", normals, centers - core) > 0)


def test_torus_thickness_must_be_less_than_the_ring():
    with pytest.raises(ValueError, match="less than the ring diameter"):
        Project.new().add_shape("torus", ring_diameter=2, thickness=2)


def test_capsule_is_closed_with_the_right_volume_and_length():
    mesh = made("capsule", diameter=4, length=10)
    assert faces.is_closed(mesh)
    assert mesh.vertices[:, 2].min() == pytest.approx(0) and mesh.vertices[:, 2].max() == pytest.approx(10)
    assert signed_volume(mesh) == pytest.approx(np.pi * 4 * 6 + 4 / 3 * np.pi * 8, rel=0.02)
    normals, centers = normals_and_centers(mesh)
    spine = np.column_stack([np.zeros(len(centers)), np.zeros(len(centers)), np.clip(centers[:, 2], 2, 8)])
    assert np.all(np.einsum("ij,ij->i", normals, centers - spine) > 0)


def test_capsule_as_long_as_it_is_wide_is_a_sphere_and_shorter_is_refused():
    mesh = made("capsule", diameter=4, length=4)
    assert faces.is_closed(mesh) and signed_volume(mesh) > 0
    with pytest.raises(ValueError, match="at least the diameter"):
        Project.new().add_shape("capsule", diameter=4, length=3)


def test_sides_are_for_that_shape_only():
    project = Project.new()
    model = project.add_shape("cylinder", diameter=2, height=1, segments=8)
    assert len(model.mesh.triangles) == 8 * 4
    with pytest.raises(ValueError):
        project.add_shape("cylinder", diameter=2, height=1, segments=2)


def test_shape_panel_sides_field(make_window):
    project = Project.new()
    panel = make_window(project).shape_panel
    for kind in ("Sphere", "Cylinder", "Cone", "Tube", "Torus", "Capsule"):
        panel.kind.setCurrentText(kind)
        assert not panel.fields["sides"].isHidden() or not panel.isVisible()
        assert panel.fields["sides"].isVisibleTo(panel)
    for kind in ("Box", "Pyramid (3-sided)", "Pyramid (4-sided)"):
        panel.kind.setCurrentText(kind)
        assert not panel.fields["sides"].isVisibleTo(panel)
    panel.kind.setCurrentText("Cylinder")
    assert panel.fields["sides"].text() == str(settings.get().shape_segments)
    panel.fields["sides"].setText("8")
    panel.add()
    assert len(project.models[-1].mesh.triangles) == 8 * 4
    panel.fields["sides"].setText("300")
    panel.add()
    assert len(project.models) == 1 and "between 3 and 256" in panel.status.text()


def test_shape_panel_makes_the_new_shapes_and_shows_messages(make_window):
    project = Project.new()
    panel = make_window(project).shape_panel
    for kind, count in (("Tube", 1), ("Torus", 2), ("Capsule", 3)):
        panel.kind.setCurrentText(kind)
        panel.add()
        assert len(project.models) == count and faces.is_closed(project.models[-1].mesh)
    panel.kind.setCurrentText("Tube")
    panel.fields["inner"].setText("5")
    panel.add()
    assert "smaller than the outer" in panel.status.text() and len(project.models) == 3


def test_the_fields_say_they_are_diameters(make_window):
    panel = make_window(Project.new()).shape_panel
    panel.kind.setCurrentText("Torus")
    assert panel.labels["ring"].text() == "Ring diameter"
    assert "center line" in panel.labels["ring"].toolTip()
    assert panel.labels["thickness"].text() == "Thickness"
    panel.kind.setCurrentText("Tube")
    assert panel.labels["outer"].text() == "Outer diameter" and panel.labels["inner"].text() == "Inner diameter"
