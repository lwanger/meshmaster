"""Moves, turns and scales as 4 x 4 matrices.

Every transform in MeshMaster is one of these. That lets the 3D view show a drag by changing only the matrix
on what is already drawn, and lets it move a drawn mesh to match the geometry without working it out again."""
import numpy as np


def move_matrix(vector):
    matrix = np.eye(4)
    matrix[:3, 3] = np.asarray(vector, dtype=float)
    return matrix


def rotate_matrix(axis, degrees, center):
    """A turn of `degrees` about the line through `center` along `axis` (counterclockwise seen from the axis's tip)."""
    k = np.asarray(axis, dtype=float)
    k = k / np.linalg.norm(k)
    theta = np.radians(degrees)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    turn = np.eye(3) + np.sin(theta) * K + (1 - np.cos(theta)) * (K @ K)
    return _about(turn, center)


def scale_matrix(factors, center):
    """A scale by a factor per axis, leaving `center` where it is."""
    return _about(np.diag(np.asarray(factors, dtype=float)), center)


def _about(linear, center):
    center = np.asarray(center, dtype=float)
    matrix = np.eye(4)
    matrix[:3, :3] = linear
    matrix[:3, 3] = center - linear @ center
    return matrix


def apply(matrix, points):
    """The points (n, 3) after the matrix."""
    return np.asarray(points, dtype=float) @ matrix[:3, :3].T + matrix[:3, 3]


def reflects(matrix):
    """True when the matrix mirrors: it turns a surface inside out unless the triangles are reversed."""
    return float(np.linalg.det(matrix[:3, :3])) < 0


def is_similarity(matrix):
    """True when the matrix keeps every shape: a move, a turn, a mirror, or the same scale in every direction."""
    stretch = np.linalg.svd(matrix[:3, :3], compute_uv=False)
    return bool(stretch[2] > 0 and np.allclose(stretch, stretch[0], rtol=1e-6))
