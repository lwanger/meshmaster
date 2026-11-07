import numpy as np
import pytest

from meshmaster.shapes import close_holes


def test_a_square_hole_is_capped_with_a_fan_around_its_centre():
    vertices = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], dtype=float)
    triangles = np.array([[0, 1, 2], [0, 2, 3]])
    # the two triangles form a flat square with one open loop around it; capping adds 4 fan triangles
    new_vertices, new_triangles = close_holes(vertices, triangles)
    assert len(new_vertices) == 5
    assert len(new_triangles) == 6


def test_open_edges_that_meet_at_one_vertex_are_refused_instead_of_looping_forever():
    # Two separate triangles that touch only at vertex 0: its open edges do not form one simple loop.
    vertices = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0]], dtype=float)
    triangles = np.array([[0, 1, 2], [0, 3, 4]])
    with pytest.raises(ValueError, match="do not form a single closed loop"):
        close_holes(vertices, triangles)
