"""Joints for a split: pegs and holes, or a dovetail, so the two pieces line up when put back together.

The pieces are exact solids (smlibpy Parts). Pegs stand on the cut face of the piece above the plane and point
down into the piece below, which gets matching holes; a dovetail is one tab on the piece above and a slot in
the piece below, running along the longest direction of the cut. Nothing is changed unless the joints fit: a
cut that is too small, or a hole that would break through the piece, is refused with a message.

A joints description is a dict (values in the project unit; a missing or None value is chosen from the cut):
  {"kind": "pegs", "count": 2, "diameter": ..., "length": ..., "clearance": ...}
  {"kind": "dovetail", "width": ..., "depth": ..., "clearance": ...}
`width` is the tab's widest part (at its tip). The default clearance is 0.2 millimeter."""
import math

import numpy as np
import smlibpy
from smlibpy import KernelError, ModelingError

from meshmaster.model import UNIT_TO_CM

DEFAULT_CLEARANCE_MM = 0.2
FLANK = math.radians(15)  # how far each side of a dovetail leans out from straight
_VOLUME_TOLERANCE = 2e-3  # relative: how closely a volume added or taken away must match what was meant


class Cut:
    """The cut face of the piece above a plane: where it is, its longest direction and its size."""

    def __init__(self, above, origin, normal):
        self.origin = np.asarray(origin, dtype=float)
        self.normal = np.asarray(normal, dtype=float) / np.linalg.norm(normal)
        mesh = above.mesh(angle=10.0)
        vertices = np.asarray(mesh.vertices, dtype=float)
        triangles = np.asarray(mesh.triangles, dtype=int)
        size = float(np.ptp(vertices, axis=0).max()) or 1.0
        flat = (np.abs((vertices[triangles] - self.origin) @ self.normal) < 1e-6 * size).all(axis=1)
        if not flat.any():
            raise ValueError("The cut is too small for joints.")
        points = vertices[triangles[flat]]  # (t, 3, 3)
        axes = np.eye(3) - np.outer(np.eye(3) @ self.normal, self.normal)  # the world axes, flattened into the cut
        along = axes[int(np.argmax(np.linalg.norm(axes, axis=1)))]  # the one most in the cut: ties settle on it
        along = along / np.linalg.norm(along)
        basis = np.array([along, np.cross(self.normal, along)])
        corners = vertices[np.unique(triangles[flat])]  # each corner once, so the triangulation does not tilt the axes
        coordinates = (corners - self.origin) @ basis.T
        values, vectors = np.linalg.eigh(np.cov(coordinates.T))
        direction = vectors[:, 1] @ basis if values[1] - values[0] > 1e-6 * values[1] else along
        self.direction = direction / np.linalg.norm(direction)
        self.across = np.cross(self.normal, self.direction)
        self.triangles = (points - self.origin) @ np.array([self.direction, self.across]).T  # (t, 3, 2)
        self.low, self.high = float(self.triangles[..., 0].min()), float(self.triangles[..., 0].max())
        self.length = self.high - self.low
        self.width = float(self.triangles[..., 1].max() - self.triangles[..., 1].min())

    def middle_across(self, at):
        """The middle of the cut at a distance `at` along its length, measured across it."""
        found = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            p, q = self.triangles[:, a], self.triangles[:, b]
            span = q[:, 0] - p[:, 0]
            usable = ((p[:, 0] - at) * (q[:, 0] - at) <= 0) & (np.abs(span) > 1e-12)
            t = (at - p[usable, 0]) / span[usable]
            found.extend((p[usable, 1] + t * (q[usable, 1] - p[usable, 1])).tolist())
        if not found:
            raise ValueError("The cut is too small for joints.")
        return (min(found) + max(found)) / 2

    def point(self, along, across, up=0.0):
        return self.origin + along * self.direction + across * self.across + up * self.normal

    def frame(self, origin):
        """A plane at `origin`, its Z axis along the cut's normal."""
        return smlibpy.Plane(tuple(origin), x_dir=tuple(self.direction), z_dir=tuple(self.normal))


def normalized(joints, unit):
    """The joints description checked and completed: the kind, and the clearance in the project unit."""
    if not isinstance(joints, dict) or joints.get("kind") not in ("pegs", "dovetail"):
        raise ValueError("Choose round pegs or a dovetail for the joints.")
    joints = dict(joints)
    if joints.get("clearance") is None:
        joints["clearance"] = DEFAULT_CLEARANCE_MM / 10.0 / UNIT_TO_CM[unit]
    if joints["clearance"] < 0:
        raise ValueError("The clearance cannot be negative.")
    return joints


def join(low, high, plane_origin, plane_normal, joints, unit):
    """The two pieces of a split with joints: (low, high) Parts, `high` the piece above the plane."""
    joints = normalized(joints, unit)
    cut = Cut(high, plane_origin, plane_normal)
    try:
        if joints["kind"] == "pegs":
            return _pegs(low, high, cut, joints)
        return _dovetail(low, high, cut, joints)
    except (ModelingError, KernelError) as error:
        raise ValueError(f"The joints do not fit this cut: {error}") from error


def _positive(value, name):
    if value is not None and not value > 0:
        raise ValueError(f"The {name} must be more than zero.")


def _pegs(low, high, cut, joints):
    count = int(joints.get("count") or 2)
    if count < 1:
        raise ValueError("Pegs need a count of at least 1.")
    _positive(joints.get("diameter"), "peg diameter")
    _positive(joints.get("length"), "peg length")
    diameter = joints.get("diameter") or min(cut.length, cut.width) / 6
    length = joints.get("length") or diameter
    clearance = joints["clearance"]
    radius = diameter / 2
    along = [cut.low + (i + 1) * cut.length / (count + 1) for i in range(count)]
    centers = [cut.point(a, cut.middle_across(a)) for a in along]
    for center in centers:  # a disc one diameter wider than the peg all round must lie in the cut face
        _inside_cut(high, cut, center, 3 * radius)
    hole_length = length + 2 * clearance  # from `clearance` above the cut face to `length + clearance` below it
    pegs = [smlibpy.Cylinder(radius, length, align=None).translate((0, 0, -length / 2)).on(cut.frame(c))
            for c in centers]
    holes = [smlibpy.Cylinder(radius + clearance, hole_length, align=None)
             .translate((0, 0, clearance - hole_length / 2)).on(cut.frame(c)) for c in centers]
    new_high = high.fuse(*pegs)
    new_low = low.cut(*holes)
    _expect(new_high.volume - high.volume, count * math.pi * radius ** 2 * length,
            "The pegs do not fit on this cut.")
    _expect(low.volume - new_low.volume, count * math.pi * (radius + clearance) ** 2 * (length + clearance),
            "The holes would break through the piece or run into each other: use fewer, smaller or shorter pegs.")
    return _checked(new_low, low), _checked(new_high, high)


def _inside_cut(high, cut, center, radius):
    """Refuse when a flat disc of `radius` around `center`, on the cut, is not wholly part of the cut face."""
    thickness = radius / 20
    disc = smlibpy.Cylinder(radius, thickness, align=None).translate((0, 0, thickness / 2)).on(cut.frame(center))
    shared = high.intersect(disc)
    volume = shared.volume if shared is not None else 0.0
    whole = math.pi * radius ** 2 * thickness
    if abs(volume - whole) > 1e-3 * whole:
        raise ValueError("The cut is too small for these pegs: each peg needs room of at least one peg diameter "
                         "around it inside the cut. Use fewer or smaller pegs.")


def _dovetail(low, high, cut, joints):
    _positive(joints.get("width"), "dovetail width")
    _positive(joints.get("depth"), "dovetail depth")
    width = joints.get("width") or cut.width / 3
    depth = joints.get("depth") or width / 2
    clearance = joints["clearance"]
    neck = width / 2 - depth * math.tan(FLANK)  # half the width where the tab meets the cut face
    if neck <= 0:
        raise ValueError("The dovetail is too deep for its width: make it wider or shallower.")
    if width * 1.5 > cut.width:
        raise ValueError("The cut is too narrow for a dovetail of that width: leave room on both sides.")
    middle_along = (cut.low + cut.high) / 2
    middle = cut.middle_across(middle_along)
    start = cut.point(cut.low - cut.length * 0.05, middle)  # the tools run a little past both ends

    def prism(points):
        sketch = smlibpy.Polygon(*points).on(smlibpy.Plane(tuple(start), x_dir=tuple(cut.across),
                                                           z_dir=tuple(cut.direction)))
        return smlibpy.extrude(sketch, cut.length * 1.1)

    slot_depth = depth + clearance
    reach = depth * 0.1  # the slot tool reaches above the cut face, where there is nothing to cut

    def slot_half(z):  # half the slot's width at height z: the tab's flank moved out by the clearance
        return neck + (width / 2 - neck) * (-z / depth) + clearance

    tab = prism([(-neck, 0), (neck, 0), (width / 2, -depth), (-width / 2, -depth)])
    slot = prism([(-slot_half(reach), reach), (slot_half(reach), reach),
                  (slot_half(-slot_depth), -slot_depth), (-slot_half(-slot_depth), -slot_depth)])
    tab = tab.intersect(low)  # no more tab than there is piece below to fit it into
    if tab is None or tab.volume < 0.5 * (neck + width / 2) * depth * cut.length:
        raise ValueError("The cut is too small or too uneven for a dovetail: it must run across the whole cut.")
    if not low.contains(tuple(cut.point(middle_along, middle, -slot_depth - depth / 2))):
        raise ValueError("The piece is too thin for a dovetail of that depth.")
    return _checked(low.cut(slot), low), _checked(high.fuse(tab), high)


def _expect(actual, wanted, message):
    if abs(actual - wanted) > _VOLUME_TOLERANCE * wanted:
        raise ValueError(message)


def _checked(result, before):
    if result is None or not result.is_valid() or result.volume <= 0 or len(result.solids()) != len(before.solids()):
        raise ValueError("The joints do not fit this cut.")
    return result
