import numpy as np
import pytest

from meshmaster.project import Project
from meshmaster.viewport import build_display, moved_display


def signature(display):
    """Every drawn vertex with its normal, rounded and sorted, so two drawings compare equal
    whatever order the split vertices were written in."""
    points = np.round(np.asarray(display.points, dtype=float), 5)
    normals = np.round(np.asarray(display.point_data["Normals"], dtype=float), 4)
    return sorted(zip(map(tuple, points), map(tuple, normals)))


def apply(project, operation):
    operation(project)


# (name, operation, does the move keep the 30-degree splits, so the old normals can be reused?)
MOVES = [
    ("translate", lambda p: p.translate(x=3, y=-2, z=1), True),
    ("rotate z", lambda p: p.rotate("z", 37), True),
    ("rotate x", lambda p: p.rotate("x", 90), True),
    ("uniform scale up", lambda p: p.scale(factor=2), True),
    ("uniform scale down", lambda p: p.scale(factor=0.5), True),
    ("mirror across x", lambda p: p.scale(x=-1), True),
    ("point reflection", lambda p: p.scale(factor=-1), True),
    ("non-uniform scale", lambda p: p.scale(x=2), False),
    ("non-uniform negative scale", lambda p: p.scale(x=-1, y=2), False),
]


@pytest.mark.parametrize("shape", ["box", "sphere"])
@pytest.mark.parametrize("name, operation, reusable", MOVES, ids=[m[0] for m in MOVES])
def test_the_drawing_after_a_move_matches_a_fresh_drawing(shape, name, operation, reusable):
    project = Project.new()
    model = project.add_shape(shape)
    project.select([model])
    old_mesh = model.mesh
    old_display = build_display(old_mesh)

    operation(project)

    reused = moved_display(old_mesh, old_display, model.mesh)
    fresh = build_display(model.mesh)
    assert (reused is not None) == reusable, name
    if reused is not None:
        assert len(reused.points) == len(fresh.points)
        assert signature(reused) == signature(fresh)


def test_a_change_of_vertex_count_is_never_reused():
    project = Project.new()
    box = project.add_shape("box")
    sphere = project.add_shape("sphere")
    display = build_display(box.mesh)

    assert moved_display(box.mesh, display, sphere.mesh) is None


def test_a_flat_shape_is_never_reused_because_its_move_is_not_recoverable_from_points():
    project = Project.new()
    box = project.add_shape("box")
    # A flat sheet: all points on z = 0, so the out-of-plane part of a move cannot be read back.
    flat = type(box.mesh)(box.mesh.vertices * [1, 1, 0], box.mesh.triangles)
    display = build_display(flat)
    moved = type(box.mesh)(flat.vertices + [1, 0, 0], flat.triangles)

    assert moved_display(flat, display, moved) is None


def test_moving_a_model_redraws_only_the_model_that_changed(monkeypatch):
    from PySide6.QtWidgets import QApplication

    import meshmaster.viewport as viewport_module
    from meshmaster.app import MainWindow

    QApplication.instance() or QApplication([])
    project = Project.new()
    first = project.add_shape("sphere")
    second = project.add_shape("box")
    project.select([second])
    project.translate(x=10)
    project.select([])
    window = MainWindow(project)
    builds = []
    real_build = viewport_module.build_display
    monkeypatch.setattr(viewport_module, "build_display",
                        lambda mesh: (builds.append(1), real_build(mesh))[1])
    try:
        window.viewport.show_project(project)  # cache already holds both models from the first draw
        assert builds == []

        project.select([second])
        project.rotate("z", 20)
        window.viewport.show_project(project)
        assert builds == []  # a rotation reuses the drawn normals

        project.scale(x=2)  # non-uniform: the normals must be worked out again
        window.viewport.show_project(project)
        assert builds == [1]
    finally:
        window.close()
