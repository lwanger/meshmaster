"""Bend, taper and twist: changes that move every point of a model by its own amount (no Qt).

A reshape works along one axis, between two places on it (its span; the whole length unless told otherwise). Past
the span the model is carried along unchanged, so nothing tears. One end is held still, or the middle.

Only corners can move, so a long flat side would stay straight however far it is bent. `cut` therefore adds corners
where a side is too long to follow the curve, and nowhere else: a mesh that is fine enough is left as it is."""
from dataclasses import dataclass

import numpy as np

KINDS = ("bend", "taper", "twist")
HOLDS = ("start", "end", "middle")
STEP = 3.0  # degrees a side may turn before it is cut into shorter ones
MOST_TWIST = 3600.0
LEAST_TAPER = 0.01  # an end tapered to nothing would leave triangles with no area


@dataclass(frozen=True)
class Reshape:
    """One bend, taper or twist, with everything worked out: ready to move points.

    start and stop are where it acts, along the axis. middle is a point on the line down the middle of the shape.
    toward is the direction a bend curves to, at a right angle to the axis."""
    kind: str
    amount: float
    axis: int
    start: float
    stop: float
    middle: tuple
    toward: tuple = (0.0, 0.0, 0.0)
    hold: str = "start"

    @property
    def length(self):
        return self.stop - self.start

    @property
    def held(self):
        """The part of the span, from 0 to 1, that stays where it is."""
        return {"start": 0.0, "end": 1.0, "middle": 0.5}[self.hold]

    def levels(self):
        """Where long sides are cut, along the axis: (where the reshape starts and stops, between them)."""
        turns = 0 if self.kind == "taper" else int(np.ceil(abs(self.amount) / STEP - 1e-9))
        between = np.linspace(self.start, self.stop, turns + 1)[1:-1] if turns > 1 else np.zeros(0)
        return np.array([self.start, self.stop]), between

    def move(self, points):
        """Where the points go."""
        points = np.asarray(points, dtype=float)
        middle = np.asarray(self.middle, dtype=float)
        along = points[:, self.axis]
        part = np.clip((along - self.start) / self.length, 0.0, 1.0)
        if self.kind == "taper":
            scale = self.scale_at(part)[:, None]
            moved = middle + (points - middle) * scale
            moved[:, self.axis] = along
            return moved
        if self.kind == "twist":
            angle = np.radians(self.amount) * (part - self.held) * (-1.0 if self.hold == "end" else 1.0)
            i, j = (self.axis + 1) % 3, (self.axis + 2) % 3
            across, up = points[:, i] - middle[i], points[:, j] - middle[j]
            moved = points.copy()
            moved[:, i] = middle[i] + across * np.cos(angle) - up * np.sin(angle)
            moved[:, j] = middle[j] + across * np.sin(angle) + up * np.cos(angle)
            return moved
        return self._bend(points, along, part, middle)

    def scale_at(self, part):
        """How a taper sizes the cross-section at a part of the span from 0 to 1."""
        low, high = {"start": (1.0, self.amount), "end": (self.amount, 1.0),
                     "middle": (2 / (1 + self.amount), 2 * self.amount / (1 + self.amount))}[self.hold]
        return low + (high - low) * part

    def _bend(self, points, along, part, middle):
        total = np.radians(self.amount)
        if abs(total) < 1e-9:
            return points.copy()
        toward = np.asarray(self.toward, dtype=float)
        radius = self.length / total
        offset = (points - middle) @ toward
        angle = total * part
        past = along - np.clip(along, self.start, self.stop)  # beyond the span: straight on
        length = (radius - offset) * np.sin(angle) + past * np.cos(angle)
        height = radius - (radius - offset) * np.cos(angle) + past * np.sin(angle)
        # Turn it all back so that the held place has not moved
        held = total * self.held
        length, height = length - radius * np.sin(held), height - radius * (1 - np.cos(held))
        length, height = (length * np.cos(held) + height * np.sin(held), height * np.cos(held) - length * np.sin(held))
        axis = np.eye(3)[self.axis]
        return (points + (height - offset)[:, None] * toward
                + (self.start + self.held * self.length + length - along)[:, None] * axis)

    def sharpest_bend(self, points):
        """The most degrees the points can be bent this way before the inside of the bend folds into itself."""
        points = np.asarray(points, dtype=float)
        along = points[:, self.axis]
        offset = (points - np.asarray(self.middle)) @ np.asarray(self.toward) * (1.0 if self.amount >= 0 else -1.0)
        slack = 1e-6 * self.length
        inside = offset[(along >= self.start - slack) & (along <= self.stop + slack)]
        thick = float(inside.max()) if len(inside) else 0.0
        return 360.0 if thick <= 1e-12 else min(360.0, float(np.degrees(self.length / thick)))


def cut(vertices, triangles, reshape):
    """(vertices, triangles) with the sides that are too long to follow the reshape cut into shorter ones.

    The surface is the same, only divided more finely, and a closed mesh stays closed."""
    vertices, triangles = np.asarray(vertices, dtype=float), np.asarray(triangles, dtype=np.int64)
    ends, between = reshape.levels()  # at the ends the shape gets a corner, so every side that crosses them is cut
    along = vertices[:, reshape.axis]
    longest, near = reshape.length / (len(between) + 1) * (1 + 1e-6), 1e-7 * max(float(np.ptp(along)), 1e-30)
    low, high = along[triangles].min(axis=1), along[triangles].max(axis=1)
    touched = np.zeros(len(triangles), dtype=bool)
    for level in ends:
        touched |= (low < level - near) & (high > level + near)
    if len(between):
        touched |= (high - low > longest) & (low < between[-1] - near) & (high > between[0] + near)
    if not touched.any():
        return vertices, triangles

    added, cuts = [], {}

    def corners_on(a, b):
        """The new corners on the side from a up to b, made once for the two triangles that share it. They are worked
        out from the lower end up, so two copies of a side get exactly the same ones and no gap opens."""
        if (a, b) not in cuts:
            levels = np.concatenate([ends, between]) if along[b] - along[a] > longest else ends
            levels = np.sort(levels[(levels > along[a] + near) & (levels < along[b] - near)])
            share = (levels - along[a]) / (along[b] - along[a]) if len(levels) else levels
            first = len(vertices) + len(added)
            for level, part in zip(levels, share):
                point = vertices[a] + part * (vertices[b] - vertices[a])
                point[reshape.axis] = level
                added.append(point)
            cuts[a, b] = [(int(first + i), float(level)) for i, level in enumerate(levels)]
        return cuts[a, b]

    pieces = []
    for triangle in triangles[touched].tolist():
        a, b, c = sorted(triangle, key=lambda corner: (along[corner], corner))
        # Two chains of corners from the lowest up to the highest: the long side, and the two others
        left = [(a, along[a])] + corners_on(a, c) + [(c, along[c])]
        right = [(a, along[a])] + corners_on(a, b) + [(b, along[b])] + corners_on(b, c) + [(c, along[c])]
        if len(left) == 2 and len(right) == 3:
            pieces.append(triangle)
            continue
        flip = triangle[(triangle.index(a) + 1) % 3] != c
        i, j = 1, 1
        found = [(a, left[1][0], right[1][0])]
        while i < len(left) - 2 or j < len(right) - 2:  # climb both chains together
            if j == len(right) - 2 or (i < len(left) - 2 and left[i + 1][1] <= right[j + 1][1]):
                found.append((left[i][0], left[i + 1][0], right[j][0]))
                i += 1
            else:
                found.append((left[i][0], right[j + 1][0], right[j][0]))
                j += 1
        found.append((left[i][0], c, right[j][0]))
        pieces += [(x, z, y) for x, y, z in found] if flip else found
    vertices = np.vstack([vertices, added]) if added else vertices
    return vertices, np.vstack([triangles[~touched], np.array(pieces, dtype=np.int64)])
