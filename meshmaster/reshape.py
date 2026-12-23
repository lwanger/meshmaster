"""Bend, taper and twist: changes that move every point of a model by its own amount (no Qt).

A reshape works along one axis, between two places on it (its span; the whole length unless told otherwise). Past
the span the model is carried along unchanged, so nothing tears. One end is held still, or the middle.

Only corners can move, so a long flat side would stay straight however far it is bent. `cut` therefore adds corners
where a side is too long to follow the curve, and nowhere else: a mesh that is fine enough is left as it is."""
from dataclasses import dataclass

import numpy as np

KINDS = ("bend", "taper", "twist")
HOLDS = ("start", "end", "middle")
CURVES = ("straight", "smooth", "bulge", "hollow")  # how a taper goes from one size to the other
TWIST_CURVES = CURVES[:2]  # a twist can only be even, or ease in and out
STEP = 3.0  # degrees a side may turn before it is cut into shorter ones
LEAST_CUTS = 16  # along the span of a curved taper, so that a gentle curve looks like one too
MOST_CUTS = 120  # along the span, however much a taper turns
LONGEST_SIDES = 3000  # how many sides are looked at to see how much a taper curves
MOST_ACROSS = 16  # cells a twisted side is divided into across its width, however wide it is
MOST_TWIST = 3600.0
LEAST_TAPER = 0.01  # an end tapered to nothing would leave triangles with no area


@dataclass(frozen=True)
class Reshape:
    """One bend, taper or twist, with everything worked out: ready to move points.

    start and stop are where it acts, along the axis. middle is a point on the line down the middle of the shape.
    toward is the direction a bend curves to, at a right angle to the axis. curve is how a taper or a twist goes from
    one end to the other: "straight" (evenly), "smooth" (starting and ending gently, so there is no edge where it
    starts and stops), and for a taper "bulge" (rounded out) or "hollow" (like the bell of a trumpet)."""
    kind: str
    amount: float
    axis: int
    start: float
    stop: float
    middle: tuple
    toward: tuple = (0.0, 0.0, 0.0)
    hold: str = "start"
    curve: str = "straight"

    @property
    def length(self):
        return self.stop - self.start

    @property
    def held(self):
        """The part of the span, from 0 to 1, that stays where it is."""
        return {"start": 0.0, "end": 1.0, "middle": 0.5}[self.hold]

    def ends(self):
        """Where the shape gets a corner, along the axis: where the reshape starts and stops, and the middle of a
        taper that goes both ways from there."""
        both_ways = self.kind == "taper" and self.hold == "middle"
        return np.array([self.start, (self.start + self.stop) / 2, self.stop] if both_ways else
                        [self.start, self.stop])

    def levels(self, vertices, triangles):
        """Where long sides are cut between the ends, along the axis, so that they can follow the curve."""
        if self.kind == "taper":
            turns = self._turning(vertices, triangles) / STEP
        else:
            turns = abs(self.amount) / STEP * (1.5 if self.kind == "twist" and self.curve == "smooth" else 1.0)
        turns = int(np.ceil(turns - 1e-6))
        if self.kind == "taper":
            turns = max(min(turns, MOST_CUTS), LEAST_CUTS if self.curve != "straight" else 0)
        return np.linspace(self.start, self.stop, turns + 1)[1:-1] if turns > 1 else np.zeros(0)

    def _turning(self, vertices, triangles):
        """How many degrees a side as long as the span would turn out of its surface, going by the side a taper
        curves the most. The flat sides of a box or cylinder stay flat in a straight taper, and so need no cuts."""
        corners = np.vstack([triangles[:, [0, 1, 2]], triangles[:, [1, 2, 0]], triangles[:, [2, 0, 1]]])
        run = np.abs(vertices[corners[:, 1], self.axis] - vertices[corners[:, 0], self.axis])
        most = np.argsort(run)[-LONGEST_SIDES:]  # shorter sides than these are not the ones that need cutting
        most = most[run[most] > 1e-6 * self.length]
        if not len(most):
            return 0.0
        corners, run = corners[most], run[most]
        first, last = vertices[corners[:, 0]], vertices[corners[:, 1]]
        a, b, c = (self.move(vertices[corners[:, k]]) for k in range(3))
        flat = np.cross(b - a, c - a)
        flat /= np.maximum(np.linalg.norm(flat, axis=1, keepdims=True), 1e-30)
        places = np.linspace(0, 1, 17)
        steps = np.diff(np.stack([self.move(first + (last - first) * t) for t in places]), axis=0)
        out = (steps * flat).sum(axis=2)
        lean = np.degrees(np.arctan2(out, np.linalg.norm(steps - out[..., None] * flat, axis=2)))
        turn = np.abs(np.diff(lean, axis=0))
        # At an end the shape gets a corner of its own, which is not a curve
        where = first[:, self.axis] + (last - first)[:, self.axis] * places[1:-1, None]
        if self.curve != "smooth":
            for end in self.ends():
                turn[np.abs(where - end) <= run / 16 * (1 + 1e-9)] = 0.0
        return float((turn.sum(axis=0) * np.maximum(self.length / run, 1.0)).max())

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
            angle = np.radians(self.amount) * (self._eased(part) - self._eased(self.held)) * (-1.0 if self.hold == "end" else 1.0)
            i, j = (self.axis + 1) % 3, (self.axis + 2) % 3
            across, up = points[:, i] - middle[i], points[:, j] - middle[j]
            moved = points.copy()
            moved[:, i] = middle[i] + across * np.cos(angle) - up * np.sin(angle)
            moved[:, j] = middle[j] + across * np.sin(angle) + up * np.cos(angle)
            return moved
        return self._bend(points, along, part, middle)

    def scale_at(self, part):
        """How a taper sizes the cross-section at a part of the span from 0 to 1."""
        away = {"start": part, "end": 1 - part, "middle": np.abs(2 * part - 1)}[self.hold]  # 0 where it is held
        if self.curve in ("bulge", "hollow"):
            outward = (self.amount < 1) == (self.curve == "bulge")
            away = away ** 2 if outward else away * (2 - away)
        else:
            away = self._eased(away)
        return 1 + (self.amount - 1) * away

    def _eased(self, part):
        return part * part * (3 - 2 * part) if self.curve == "smooth" else part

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
    ends = reshape.ends()  # the shape gets a corner there, so every side that crosses them is cut
    between = reshape.levels(vertices, triangles)
    step = reshape.length / (len(between) + 1)
    vertices, triangles = _slice(vertices, triangles, reshape.axis, ends, between, step)
    if reshape.kind == "twist" and len(between):
        # A flat side that is twisted curves both ways, so it is divided across too. What is past the span is only
        # turned, and stays flat.
        for across in range(3):
            low, high = vertices[:, across].min(), vertices[:, across].max()
            cells = min(MOST_ACROSS, int(np.ceil((high - low) / step - 1e-6)))
            if across != reshape.axis and cells > 1:
                vertices, triangles = _slice(vertices, triangles, across, np.zeros(0),
                                             np.linspace(low, high, cells + 1)[1:-1], (high - low) / cells,
                                             within=(reshape.axis, reshape.start, reshape.stop))
    return vertices, triangles


def _slice(vertices, triangles, axis, ends, between, longest, within=None):
    """The mesh with its sides cut where they cross a level along the axis: at `ends` always, and at `between` only
    when they are longer than `longest` that way. within=(axis, start, stop) leaves alone the sides that lie wholly
    at or past the start or the stop."""
    along = vertices[:, axis]
    longest, near = longest * (1 + 1e-6), 1e-7 * max(float(np.ptp(along)), 1e-30)
    low, high = along[triangles].min(axis=1), along[triangles].max(axis=1)
    touched = np.zeros(len(triangles), dtype=bool)
    for level in ends:
        touched |= (low < level - near) & (high > level + near)
    if len(between):
        touched |= (high - low > longest) & (low < between[-1] - near) & (high > between[0] + near)
    past = np.zeros(len(vertices), dtype=int)  # -1 at or before the start, 1 at or past the stop
    if within is not None:
        place, margin = vertices[:, within[0]], 1e-7 * max(float(np.ptp(vertices[:, within[0]])), 1e-30)
        past = np.where(place <= within[1] + margin, -1, np.where(place >= within[2] - margin, 1, 0))
        sides = past[triangles]
        touched &= ~((sides[:, 0] != 0) & (sides[:, 0] == sides[:, 1]) & (sides[:, 1] == sides[:, 2]))
    if not touched.any():
        return vertices, triangles

    added, cuts = [], {}
    every = np.sort(np.concatenate([ends, between]))

    def corners_on(a, b):
        """The new corners on the side from a up to b, made once for the two triangles that share it. They are worked
        out from the lower end up, so two copies of a side get exactly the same ones and no gap opens."""
        if (a, b) not in cuts:
            levels = every if along[b] - along[a] > longest else np.sort(ends)
            if past[a] and past[a] == past[b]:
                levels = levels[:0]
            levels = levels[(levels > along[a] + near) & (levels < along[b] - near)]
            share = (levels - along[a]) / (along[b] - along[a]) if len(levels) else levels
            first = len(vertices) + len(added)
            for level, part in zip(levels, share):
                point = vertices[a] + part * (vertices[b] - vertices[a])
                point[axis] = level
                added.append(point)
            cuts[a, b] = [(int(first + i), float(level)) for i, level in enumerate(levels)]
        return cuts[a, b]

    pieces = []
    for triangle in triangles[touched].tolist():
        a, b, c = sorted(triangle, key=lambda corner: (along[corner], corner))
        # Two chains of corners from the lowest up to the highest: the long side, and the two others
        left = [(a, along[a])] + corners_on(a, c) + [(c, along[c])]
        lower, upper = corners_on(a, b), corners_on(b, c)
        flip = triangle[(triangle.index(a) + 1) % 3] != c
        if len(left) == 2:  # the long side is left alone; the others may be cut, so work outward from b
            if not lower and not upper:
                pieces.append(triangle)
                continue
            down = [corner for corner, _ in reversed(lower)] + [a]
            up = [corner for corner, _ in upper] + [c]
            found, i, j = [(b, down[0], up[0])], 0, 0
            while i < len(down) - 1 or j < len(up) - 1:
                if j == len(up) - 1 or (i < len(down) - 1 and (i + 1) * len(up) <= (j + 1) * len(down)):
                    found.append((down[i], down[i + 1], up[j]))
                    i += 1
                else:
                    found.append((down[i], up[j + 1], up[j]))
                    j += 1
            pieces += [(x, z, y) for x, y, z in found] if flip else found
            continue
        right = [(a, along[a])] + lower + [(b, along[b])] + upper + [(c, along[c])]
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
