import numpy as np
import pytest

from meshmaster.project import Project
from meshmaster.viewport import build_display, move_display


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
    display = build_display(model.mesh)
    before = signature(display)

    operation(project)

    old_mesh, new_mesh, matrix = project.last_moves[id(model)]
    assert new_mesh is model.mesh
    moved = move_display(display, matrix)  # in place, when the move keeps the shape
    assert moved == reusable, name
    if moved:
        fresh = build_display(model.mesh)
        assert len(display.points) == len(fresh.points)
        assert signature(display) == signature(fresh)
    else:
        assert signature(display) == before  # left untouched


def test_a_flat_sheet_is_moved_too_because_the_move_is_known_not_guessed():
    project = Project.new()
    box = project.add_shape("box")
    box.mesh = type(box.mesh)(box.mesh.vertices * [1, 1, 0], box.mesh.triangles)  # every point on z = 0
    project.select([box])
    display = build_display(box.mesh)

    project.translate(x=1, z=2)

    assert move_display(display, project.last_moves[id(box)][2])
    assert signature(display) == signature(build_display(box.mesh))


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
