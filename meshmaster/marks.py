"""Marks drawn over the 3D view to show an assistant what is meant (no Qt): their shapes, what they cover, and
the words and pictures an assistant is given about them.

A mark belongs to the view (the camera) it was drawn in. Its points are kept as (u, v): how far right of and below
the middle of the view, in view heights. The camera's angle is a vertical one, so a mark stays on the same part of
the model when the window is given another size. When the person zooms or slides the view, it is drawn as if it lay
flat in space at the depth of what it was drawn on (carry); when the view turns, it is hidden. The drawing on screen and the mouse are in mark_layer.py."""
import json
from dataclasses import dataclass, field

import numpy as np

KINDS = ("pen", "circle", "arrow")
SMALLEST = 0.012  # view heights: a shorter drag than this was a click, not a mark
CIRCLE_STEPS = 64
GRID = 13  # a circled part is looked at on a grid of this many points each way
POINTS_GIVEN = 6  # how many points on a model's surface the assistant is given for each mark

EXPLAINED = """\
The person drew on the 3D view to show what they mean. Each mark has a number, which is next to it in the marked
picture. Its "note" is their own words, and "color" the ink they drew it in. "models" are the models under the mark, the ones in front first; "in_front"
false means the model is behind another one there, so it is probably not the one meant. "points" are places on that
model's surface under the mark, in project coordinates and units, the one nearest the middle of the mark first; for
an arrow it is the place its tip points at. Work on the part the marks show and leave the rest as it is. After a
change, draw the same view again (render with that view's "camera") and compare it with the plain picture."""


@dataclass(eq=False)
class Mark:
    """One thing drawn. points: every point of a pen line; two opposite corners of a circle's box; an arrow's tail
    and tip. view is the SavedView it was drawn in."""
    kind: str
    points: list = field(default_factory=list)
    view: object = None
    note: str = ""
    sent: bool = False  # it went to the assistant with a request already
    number: int = 0  # what it is called; it keeps this when others are deleted
    color: str = ""  # its own ink, #rrggbb; empty means the usual one
    depth: float = 0.0  # how far in front of the camera the thing it was drawn on is; 0 when that is not known
    hidden: bool = False  # its eye in the list is closed: not drawn and not sent

    @property
    def big_enough(self):
        return float(np.ptp(np.asarray(self.points), axis=0).max()) >= SMALLEST if len(self.points) > 1 else False


def same_view(a, b):
    """Whether two SavedViews show the same picture."""
    if a.parallel != b.parallel:
        return False
    near = 1e-4 * max(float(np.linalg.norm(np.subtract(a.position, a.focal_point))), 1e-9)
    return (np.allclose(a.position, b.position, rtol=0, atol=near)
            and np.allclose(a.focal_point, b.focal_point, rtol=0, atol=near)
            and np.allclose(a.view_up, b.view_up, rtol=0, atol=1e-4)
            and abs(a.view_angle - b.view_angle) < 1e-3
            and (not a.parallel or abs(a.parallel_scale - b.parallel_scale) <= 1e-4 * abs(a.parallel_scale)))


def _frame(view):
    """Which way a camera looks, and what is right and up in its picture."""
    forward = np.subtract(view.focal_point, view.position)
    forward = forward / max(float(np.linalg.norm(forward)), 1e-12)
    right = np.cross(forward, view.view_up)
    right = right / max(float(np.linalg.norm(right)), 1e-12)
    return forward, right, np.cross(right, forward)


def same_direction(a, b):
    """Whether two SavedViews look the same way: one is the other zoomed or slid, not turned."""
    return a.parallel == b.parallel and all(np.allclose(x, y, rtol=0, atol=1e-4) for x, y in zip(_frame(a), _frame(b)))


def carry(mark, now):
    """How to draw a mark in the camera `now`: (scale, shift), where a place of the mark goes to scale * place +
    shift. None when that camera looks another way, or has gone past what the mark is on."""
    then = mark.view
    if same_view(then, now):
        return 1.0, np.zeros(2)
    if not same_direction(then, now):
        return None
    forward, right, up = _frame(then)
    moved = np.subtract(then.position, now.position)
    if then.parallel:
        before, after = 2 * then.parallel_scale, 2 * now.parallel_scale  # how much of the space one view height shows
    else:
        depth = mark.depth or float(np.linalg.norm(np.subtract(then.focal_point, then.position)))
        left = depth + float(moved @ forward)
        if left <= 1e-3 * depth:
            return None
        before = 2 * depth * np.tan(np.radians(then.view_angle) / 2)
        after = 2 * left * np.tan(np.radians(now.view_angle) / 2)
    return before / after, np.array([moved @ right, -(moved @ up)]) / after


def by_view(marks, same=same_view):
    """The marks as [(view, [marks])], in the order the views were first drawn in. same: which views count as one."""
    sheets = []
    for mark in marks:
        for view, together in sheets:
            if same(view, mark.view):
                together.append(mark)
                break
        else:
            sheets.append((mark.view, [mark]))
    return sheets


# ---- shapes ------------------------------------------------------------------------------

def _ellipse(points):
    first, last = np.asarray(points[0], dtype=float), np.asarray(points[-1], dtype=float)
    turn = np.linspace(0, 2 * np.pi, CIRCLE_STEPS + 1)
    return (first + last) / 2 + np.abs(last - first) / 2 * np.column_stack([np.cos(turn), np.sin(turn)])


def strokes(mark):
    """The lines a mark is drawn with: a list of (n, 2) arrays."""
    points = np.asarray(mark.points, dtype=float)
    if mark.kind == "circle":
        return [_ellipse(points)]
    if mark.kind == "pen":
        return [points]
    tail, tip = points[0], points[-1]
    length = float(np.linalg.norm(tip - tail))
    if length == 0:
        return [points]
    back = (tail - tip) / length * min(0.035, length * 0.4)
    side = np.array([-back[1], back[0]]) * 0.55
    return [np.array([tail, tip]), np.array([tip + back + side, tip, tip + back - side])]


def encloses(mark):
    """The outline of the area a mark goes around, or None for an arrow or a line that does not close."""
    points = np.asarray(mark.points, dtype=float)
    if mark.kind == "circle":
        return _ellipse(points)
    if mark.kind == "pen" and len(points) > 4:
        across = float(np.linalg.norm(np.ptp(points, axis=0)))
        if float(np.linalg.norm(points[0] - points[-1])) < 0.3 * across:
            return points
    return None


def _inside(outline, point):
    x, y = point
    inside = False
    for (x1, y1), (x2, y2) in zip(outline, np.roll(outline, -1, axis=0)):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def samples(mark):
    """The places on the view to look under for a mark, the one nearest its middle first."""
    points = np.asarray(mark.points, dtype=float)
    if mark.kind == "arrow":
        return [tuple(points[-1])]
    outline = encloses(mark)
    if outline is None:  # a line: along it
        steps = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
        along = np.linspace(0, steps[-1], 40)
        places = np.column_stack([np.interp(along, steps, points[:, k]) for k in (0, 1)])
    else:
        low, high = outline.min(axis=0), outline.max(axis=0)
        grid = [low + (high - low) * ((i + 0.5) / GRID, (j + 0.5) / GRID) for i in range(GRID) for j in range(GRID)]
        places = np.array([p for p in grid if _inside(outline, p)] or [(low + high) / 2])
    middle = (places.min(axis=0) + places.max(axis=0)) / 2
    return [tuple(p) for p in places[np.argsort(np.linalg.norm(places - middle, axis=1), kind="stable")]]


def label_at(mark):
    """Where a mark's number and note go: by an arrow's tail, else at the right of the mark's top."""
    points = np.concatenate(strokes(mark))
    if mark.kind == "arrow":
        return tuple(np.asarray(mark.points[0], dtype=float))
    return float(points[:, 0].max()), float(points[:, 1].min())


def label(number, mark):
    return f"{number}: {mark.note}" if mark.note else str(number)


# ---- what a mark covers --------------------------------------------------------------------

def _rounded(point):
    return [float(f"{float(v):.5g}") for v in point]


def covered(mark, hits_at):
    """The models under a mark. hits_at(u, v) gives [(model name, point)] along the line of sight, nearest first."""
    found = {}
    places = samples(mark)
    for place in places:
        for depth, (name, point) in enumerate(hits_at(*place)):
            entry = found.setdefault(name, {"front": [], "behind": []})
            entry["front" if depth == 0 else "behind"].append(point)
    models = []
    for name, entry in sorted(found.items(), key=lambda kv: (-len(kv[1]["front"]), -len(kv[1]["behind"]))):
        points = entry["front"] or entry["behind"]
        chosen = points[::max(1, -(-len(points) // POINTS_GIVEN))][:POINTS_GIVEN]
        data = {"name": name, "in_front": bool(entry["front"]), "points": [_rounded(p) for p in chosen]}
        if len(points) > 1:
            data["from"] = _rounded(np.min(points, axis=0))
            data["to"] = _rounded(np.max(points, axis=0))
        models.append(data)
    return models


# ---- pictures and words for the assistant ------------------------------------------------

def to_pixels(points, width, height):
    points = np.asarray(points, dtype=float).reshape(-1, 2)
    return np.column_stack([width / 2 + points[:, 0] * height, height / 2 + points[:, 1] * height])


def draw_on(picture, numbered, color):
    """A copy of a picture (a PIL image of the view) with the marks, [(number, mark)], drawn on it. color: the ink
    of a mark that has none of its own."""
    from PIL import ImageDraw, ImageFont

    picture = picture.convert("RGB")
    drawing = ImageDraw.Draw(picture)
    width, height = picture.size
    thick = max(2, round(height / 200))
    font = ImageFont.load_default(size=max(12, round(height / 38)))
    for number, mark in numbered:
        lines = [[tuple(p) for p in to_pixels(line, width, height)] for line in strokes(mark)]
        for ink, extra in (("white", 2), (mark.color or color, 0)):
            for line in lines:
                drawing.line(line, fill=ink, width=thick + extra, joint="curve")
    for number, mark in numbered:  # last, so no line crosses the words
        text = label(number, mark)
        x, y = to_pixels([label_at(mark)], width, height)[0] + (6, -6)
        left, top, right, bottom = drawing.textbbox((x, y), text, font=font, anchor="ls")
        shift_x = min(0, width - 4 - right) if right - left < width - 8 else 4 - left
        shift_y = max(0, 4 - top) + min(0, height - 4 - bottom)
        x, y = x + shift_x, y + shift_y
        box = drawing.textbbox((x, y), text, font=font, anchor="ls")
        drawing.rectangle((box[0] - 3, box[1] - 3, box[2] + 3, box[3] + 3), fill="white", outline=mark.color or color)
        drawing.text((x, y), text, font=font, fill=mark.color or color, anchor="ls")
    return picture


def count(number):
    return f"{number} mark" + ("" if number == 1 else "s")


def without_files(report):
    """The report with the picture files left out, for an assistant that is given the pictures themselves."""
    return {**report, "views": [{k: v for k, v in view.items() if k not in ("marked", "plain")}
                                for view in report["views"]]}


def picture_files(report):
    """The picture files of a report, in order: each view with its marks, then the same view without them."""
    return [view[which] for view in report["views"] for which in ("marked", "plain")]


def explain(report, files=True):
    """The words that go with a request that has marks: what they are, then the marks as JSON. files: whether the
    assistant opens the pictures itself; otherwise they come along, in the order picture_files gives."""
    if files:
        where = 'Look at each view\'s "marked" and "plain" pictures (Read the files) before you change anything.'
    else:
        where = "The pictures come in pairs, one pair for each view in order: with the marks, then without them."
        report = without_files(report)
    return f"{EXPLAINED}\n{where}\n\n{json.dumps(report)}"
