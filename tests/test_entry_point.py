import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np

from meshmaster.__main__ import demo_project


def centre(model):
    pts = model.mesh.vertices
    return (pts.max(axis=0) + pts.min(axis=0)) / 2


def test_the_demo_project_has_a_box_a_sphere_and_a_teapot():
    project = demo_project()

    assert [m.name for m in project.models] == ["Box 1", "Sphere 1", "Teapot 1"]


def test_the_demo_shapes_sit_apart_from_each_other():
    project = demo_project()
    centres = [centre(m) for m in project.models]

    for i in range(len(centres)):
        for j in range(i + 1, len(centres)):
            assert np.linalg.norm(centres[i] - centres[j]) > 3
