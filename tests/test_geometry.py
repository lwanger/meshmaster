"""The 4 x 4 matrices that move, turn and scale points. Each answer is worked out by hand."""
import numpy as np
import pytest

from meshmaster import geometry

POINTS = np.array([[1.0, 0.0, 0.0], [0.0, 2.0, 0.0], [0.0, 0.0, 3.0]])


def test_a_move_matrix_adds_the_vector():
    moved = geometry.apply(geometry.move_matrix([1, 2, 3]), POINTS)
    assert np.allclose(moved, [[2, 2, 3], [1, 4, 3], [1, 2, 6]])


def test_a_quarter_turn_about_z_through_a_center_carries_x_to_y():
    matrix = geometry.rotate_matrix([0, 0, 1], 90, center=[1, 1, 0])
    # (2, 1, 0) is one unit along x from the center; a quarter turn puts it one unit along y from it.
    assert np.allclose(geometry.apply(matrix, np.array([[2.0, 1.0, 0.0]])), [[1, 2, 0]])
    assert np.allclose(geometry.apply(matrix, np.array([[1.0, 1.0, 5.0]])), [[1, 1, 5]])  # on the axis: unmoved


def test_a_scale_matrix_scales_away_from_its_center():
    matrix = geometry.scale_matrix([2, 1, 3], center=[1, 0, 0])
    assert np.allclose(geometry.apply(matrix, np.array([[2.0, 5.0, 1.0]])), [[3, 5, 3]])


@pytest.mark.parametrize("matrix, same_every_way, flips", [
    (geometry.move_matrix([1, 2, 3]), True, False),
    (geometry.rotate_matrix([1, 1, 0], 37, [0, 0, 0]), True, False),
    (geometry.scale_matrix([2, 2, 2], [0, 0, 0]), True, False),
    (geometry.scale_matrix([-1, -1, -1], [0, 0, 0]), True, True),
    (geometry.scale_matrix([-1, 1, 1], [0, 0, 0]), True, True),   # a mirror keeps every length
    (geometry.scale_matrix([2, 1, 1], [0, 0, 0]), False, False),
    (geometry.scale_matrix([-1, 2, 1], [0, 0, 0]), False, True),
])
def test_a_matrix_knows_whether_it_keeps_shape_and_whether_it_mirrors(matrix, same_every_way, flips):
    assert geometry.is_similarity(matrix) == same_every_way
    assert geometry.reflects(matrix) == flips
