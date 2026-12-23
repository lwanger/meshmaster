"""The Reshape tool: bend, taper or twist the selection by dragging an end of the box around it, or by typing.

Three parts share one ReshapeSettings: the page in the right panel, the handles in the view, and the preview."""
import numpy as np
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton, QRadioButton,
                               QWidget)

from meshmaster import settings, theme
from meshmaster.gizmo import (AXES, EXTENT_FRACTION, GRAB_PIXELS, Handle, _axis_param, _distance_to_segment, _ray_plane,
                              _ring, _round_to, rotate_angle)
from meshmaster.operation_panels import _number, _Panel
from meshmaster.reshape import LEAST_TAPER
from meshmaster.widgets import FieldEdit

NEUTRAL = {"bend": 0.0, "taper": 1.0, "twist": 0.0}  # the amount that changes nothing
WORDS = {"bend": "Bend", "taper": "Taper", "twist": "Twist"}
ENDS = {0: ("Left end", "Right end"), 1: ("Front end", "Back end"), 2: ("Bottom end", "Top end")}
SIDES = {0: ("left", "right"), 1: ("front", "back"), 2: ("bottom", "top")}  # toward minus and toward plus
CURVES = {"taper": (("Straight", "straight"), ("Smooth, easing in and out", "smooth"), ("Bulging out", "bulge"),
                    ("Hollow, like a trumpet", "hollow")),
          "twist": (("Even", "straight"), ("Smooth, easing in and out", "smooth"))}
WAYS = ("X (left to right)", "Y (front to back)", "Z (bottom to top)")
LEAST_PART = 0.02  # the two markers of "Just part of it" stay at least this far apart


_ALLOWED = {(kind, curve) for kind, choices in CURVES.items() for _, curve in choices}


class ReshapeSettings:
    """What the tool would do now."""

    def __init__(self, project):
        self.project = project
        self.kind = "bend"
        self.amount = 0.0  # degrees, or for a taper the size of the far end (1: as it is)
        self.axis = None  # None: the longest way
        self.toward = None  # the side a bend goes to; None: the way the selection is thinnest
        self.hold = "start"
        self.only_part = False
        self.part = [0.25, 0.75]
        self.add_triangles = True
        self.curve = None  # how a taper or twist runs; None: smooth when it is only part of the length
        self._kept = None  # the last preview: (settings, meshes, answer)

    def reset_amount(self):
        self.amount = NEUTRAL[self.kind]

    def is_neutral(self):
        return abs(self.amount - NEUTRAL[self.kind]) < 1e-9

    def has_models(self):
        return any(len(m.mesh.triangles) for m in self.project.transform_targets())

    def plan(self, **changes):
        """The reshape as the project would do it. Raises ValueError, with the reason, when it cannot be done."""
        now = {"kind": self.kind, "amount": self.amount, "axis": self.axis, "toward": self.toward, "hold": self.hold,
               "part": tuple(self.part) if self.only_part else None, **changes}
        now.setdefault("curve", self.curve if (now["kind"], self.curve) in _ALLOWED else None)
        return self.project.plan_reshape(**now)

    def still(self):
        """A plan that changes nothing: for where the selection is and which way it is long. None when there is none."""
        try:
            return self.plan(kind="twist", amount=0.0)
        except ValueError:
            return None

    def preview(self):
        """[(model, mesh)] as the selection would become, or None when nothing would change or it cannot be done.
        The last answer is kept, since the view and the panel both ask for it at every step of a drag."""
        if self.is_neutral() or not self.has_models():
            return None
        meshes = [m.mesh for m in self.project.transform_targets()]
        key = (self.kind, self.amount, self.axis, self.toward, self.hold, self.only_part, tuple(self.part),
               self.add_triangles, self.curve)
        if self._kept is not None:
            old_key, old_meshes, answer = self._kept
            if key == old_key and len(meshes) == len(old_meshes) and all(a is b for a, b in zip(meshes, old_meshes)):
                return answer
        try:
            answer = self.project.reshaped(self.plan(), self.add_triangles)
        except ValueError:
            answer = None
        self._kept = (key, meshes, answer)
        return answer

    def apply(self):
        """Do it, as one undo step, and go back to an amount that changes nothing."""
        self.project.apply_reshape(self.plan(), self.add_triangles)
        self.reset_amount()


class ReshapeHandles:
    """The box around the selection and the handles on its ends. It answers the same calls as gizmo.Gizmo, so the
    view treats the two alike: begin, move, end and cancel a drag, and say what to draw."""

    def __init__(self, project, view, reshape):
        self.project = project
        self.view = view
        self.settings = reshape
        self.on_settings = lambda: None  # the panel shows what a drag has changed
        self.mode = None
        self.dragging = False
        self.last_error = ""
        self._grip = None
        self._hot = None
        self._before = None  # the settings a drag may change, to go back to
        self._start = None
        self._turned = 0.0

    # ---- the calls that only the other handles have a use for

    def lock_text(self):
        return ""

    def sweep(self):
        return None

    def set_mode(self, mode):
        self.mode = mode
        self._hot = None

    # ---- what is drawn

    def available(self):
        return self.mode == "reshape" and self.settings.has_models()

    def _frame(self):
        """(plan that changes nothing, low corner, high corner) of the selection."""
        points = np.vstack([m.mesh.vertices for m in self.project.transform_targets() if len(m.mesh.vertices)])
        return self.settings.still(), points.min(axis=0), points.max(axis=0)

    def _plan(self, still):
        """The reshape to draw the box with: the current one, or none at all when it cannot be done."""
        try:
            return self.settings.plan()
        except ValueError:
            return still

    def _thinnest(self):
        return self.settings.plan(kind="bend", amount=0.0, toward=None).toward

    def handles(self):
        if not self.available():
            return []
        still, low, high = self._frame()
        if still is None:
            return []
        plan, axis = self._plan(still), still.axis
        i, j = (axis + 1) % 3, (axis + 2) % 3
        reach = EXTENT_FRACTION * float(np.linalg.norm(high - low)) * 0.6
        grey, colors = theme.current.free_handle, (theme.current.axis_x, theme.current.axis_y, theme.current.axis_z)
        found = []

        def hot(name):
            return name == (self._grip.name if self.dragging else self._hot)

        def corners(level):
            ring = np.tile((low + high) / 2, (5, 1))
            ring[:, i] = [low[i], high[i], high[i], low[i], low[i]]
            ring[:, j] = [low[j], low[j], high[j], high[j], low[j]]
            ring[:, axis] = level
            return ring

        # The box, bent with the selection
        for corner in corners(0.0)[:4]:
            edge = np.tile(corner, (41, 1))
            edge[:, axis] = np.linspace(low[axis], high[axis], 41)
            found.append(Handle("box", ("none",), grey, plan.move(edge), "guide"))
        for level in (low[axis], high[axis]):
            found.append(Handle("box", ("none",), grey, plan.move(corners(level)), "guide"))
        if self.settings.only_part:
            for which, level in (("from", still.start), ("to", still.stop)):
                ring = plan.move(corners(level))
                found.append(Handle(which, ("part",), theme.current.selected, ring, "ring", hot(which)))

        middle = (low + high) / 2
        if self.settings.kind == "bend":  # the line it bends around, through the place that stays still
            around = 3 - axis - int(np.argmax(np.abs(plan.toward if any(plan.toward) else self._thinnest())))
            hinge = np.tile(middle, (2, 1))
            hinge[:, axis] = plan.start + plan.held * plan.length
            hinge[:, around] += np.array([-1.0, 1.0]) * max(0.9 * (high[around] - low[around]), reach)
            found.append(Handle("box", ("none",), colors[around], hinge, "hinge"))
        for end, level in (("low", low[axis]), ("high", high[axis])):
            center = middle.copy()
            center[axis] = level
            if self.settings.kind == "twist":
                radius = 0.6 * max(float(np.hypot(high[i] - low[i], high[j] - low[j])), 0.2 * reach)
                ring = _ring(center, radius, AXES[axis])
                found.append(Handle(end, ("twist", end), colors[axis], plan.move(ring), "ring", hot(end)))
                continue
            for k in (i, j):
                side = center.copy()
                name = f"{end} {'XYZ'[k]}"
                if self.settings.kind == "taper":
                    side[k] = high[k]
                    line = plan.move(np.array([center, side]))
                    found.append(Handle(name, ("taper", end, k), colors[k], line, "arm", hot(name)))
                else:
                    side[k] += max(reach, 0.7 * (high[k] - low[k]))
                    line = plan.move(np.array([center, side]))
                    found.append(Handle(name, ("bend", end, k), colors[k], line, "arrow", hot(name)))
        return found

    def hit(self, x, y):
        """The handle under the pointer, or None."""
        best, nearest = None, GRAB_PIXELS
        pointer = np.array([x, y], dtype=float)
        for handle in self.handles():
            if handle.kind in ("guide", "hinge"):  # only drawn
                continue
            points = [np.asarray(self.view.to_display(p), dtype=float) for p in handle.polyline]
            distance = min(_distance_to_segment(pointer, a, b) for a, b in zip(points, points[1:]))
            if distance < nearest or (best is None and distance <= nearest):
                best, nearest = handle, distance
        return best

    def hover(self, x, y):
        handle = None if self.dragging else self.hit(x, y)
        name = None if handle is None else handle.name
        changed, self._hot = name != self._hot, name
        return changed

    # ---- dragging

    def begin(self, x, y):
        if not self.available():
            return False
        now = self.settings
        if not now.is_neutral():  # an amount was typed: a drag starts afresh from the shape as it is
            typed, now.amount = now.amount, NEUTRAL[now.kind]
        else:
            typed = now.amount
        grip = self.hit(x, y)
        if grip is None:
            now.amount = typed
            return False
        self._grip = grip
        self._before = (typed, now.hold, now.toward, list(now.part))
        self._start = self._last = self.view.ray(x, y)
        self._turned = 0.0
        self._still, self._low, self._high = self._frame()
        if grip.constraint[0] != "part" and now.hold != "middle":
            now.hold = "start" if grip.constraint[1] == "high" else "end"
        self.dragging = True
        self.last_error = ""
        return True

    def move(self, x, y, letter=None, shift=False, snap=False):
        """A drag step. With `snap` (Ctrl held) the amount goes in steps from the settings."""
        if not self.dragging:
            return
        ray, now, grip = self.view.ray(x, y), self.settings, self._grip.constraint
        steps = settings.get()
        if grip[0] == "part":
            self._move_marker(ray)
        elif grip[0] == "twist":
            self._twist(ray, steps.snap_degrees if snap else 0.0)
        elif grip[0] == "taper":
            half = (self._high - self._low)[grip[2]] / 2
            center = self._end_middle()
            a = _axis_param(*self._start, center, AXES[grip[2]])
            b = _axis_param(*ray, center, AXES[grip[2]])
            if a is not None and b is not None and half > 1e-9:
                factor = float(_round_to((half + b - a) / half, steps.snap_scale if snap else 0.0))
                now.amount = max(factor, LEAST_TAPER, steps.snap_scale if snap else 0.0)
        else:
            self._bend(ray, grip[2], steps.snap_degrees if snap else 0.0)
        self._last = ray
        self.on_settings()

    def _end_middle(self):
        center = (self._low + self._high) / 2
        axis = self._still.axis
        center[axis] = (self._high if self._grip.constraint[1] == "high" else self._low)[axis]
        return center

    def _bend(self, ray, side, step):
        """The end follows the pointer: the straight line from the held place to the end of an arc leans by half the
        angle of the arc."""
        axis, now = self._still.axis, self.settings
        sign = 1.0 if self._grip.constraint[1] == "high" else -1.0
        held = (self._low + self._high) / 2
        if now.hold == "middle":
            held[axis] = (self._still.start + self._still.stop) / 2
        else:
            held[axis] = self._still.start if sign > 0 else self._still.stop
        across = 3 - axis - side
        first, here = (_ray_plane(*r, held, AXES[across]) for r in (self._start, ray))
        if first is None or here is None or abs(float(ray[1][across])) < 0.05:  # seen edge-on: only sideways counts
            first, here = (_axis_param(*r, self._end_middle(), AXES[side]) for r in (self._start, ray))
            if first is None or here is None:
                return
            out, along = here - first, abs(float(self._end_middle()[axis] - held[axis]))
        else:
            # The arrow is grabbed somewhere along its length; the end moves as much as the pointer does
            moved = here - first
            out = float(moved[side])
            along = abs(float(self._end_middle()[axis] - held[axis])) + sign * float(moved[axis])
        angle = 2 * float(np.degrees(np.arctan2(out, along)))
        if now.hold == "middle":
            angle *= 2  # each half takes half of it
        angle = float(_round_to(angle, step))
        now.toward = SIDES[side][1 if angle >= 0 else 0]
        now.amount = self._within(abs(angle))

    def _within(self, angle):
        """The angle, or the most that can be bent when that is less."""
        try:
            still = self.settings.plan(kind="bend", amount=0.0)
        except ValueError:
            return angle
        points = np.vstack([m.mesh.vertices for m in self.project.transform_targets() if len(m.mesh.vertices)])
        most = still.sharpest_bend(points)
        return min(angle, most if most >= 360 else float(int(most * 0.99)))

    def _twist(self, ray, step):
        """Follow the pointer around, over as many turns as it makes."""
        _, degrees = rotate_angle(("axis", self._still.axis), self._end_middle(), self.view.view_direction(),
                                  self._last, ray)
        self._turned = float(np.clip(self._turned + degrees, -3600, 3600))
        self.settings.amount = float(_round_to(self._turned, step))
        if self.settings.hold == "middle":  # the end under the pointer makes half of the twist
            self.settings.amount = 2 * self.settings.amount * (1 if self._grip.constraint[1] == "high" else -1)

    def _move_marker(self, ray):
        axis = self._still.axis
        middle = (self._low + self._high) / 2
        middle[axis] = self._low[axis]
        a, b = (_axis_param(*r, middle, AXES[axis]) for r in (self._start, ray))
        if a is None or b is None:
            return
        first, last = self._before[3]
        by = (b - a) / float(self._high[axis] - self._low[axis])
        if self._grip.name == "from":
            first = float(np.clip(first + by, 0.0, last - LEAST_PART))
        else:
            last = float(np.clip(last + by, first + LEAST_PART, 1.0))
        self.settings.part = [first, last]

    def end(self):
        """The drag was let go: do it, once. Moving a marker only changes what the next one acts on."""
        kind = self._grip.constraint[0]
        self.dragging, self._grip = False, None
        if kind == "part":
            self.settings.amount = self._before[0]
        elif not self.settings.is_neutral():
            try:
                self.settings.apply()
            except ValueError as error:
                self.last_error = str(error)
                self.settings.reset_amount()
        self.on_settings()

    def cancel(self):
        """Stop the drag without changing anything."""
        self.dragging, self._grip = False, None
        now = self.settings
        _, now.hold, now.toward, now.part = self._before
        now.reset_amount()
        self.on_settings()

    def preview(self):
        """[(model, mesh)] while an end is dragged, or None."""
        return self.settings.preview() if self.dragging else None

    def readout(self):
        """(text, color) beside the pointer during a drag, or None."""
        if not self.dragging:
            return None
        now, color = self.settings, theme.current.selected
        if self._grip.constraint[0] == "part":
            return f"{now.part[0]:.0%} to {now.part[1]:.0%}", color
        if now.kind == "taper":
            return f"Taper to {now.amount:.0%}", color
        words = f"{WORDS[now.kind]} {now.amount:.{settings.get().angle_decimals}f}°"
        return (f"{words} {now.toward}" if now.kind == "bend" and now.toward else words), color


class ReshapePanel(_Panel):
    """The page: which reshape, how much, and what it acts on."""

    def __init__(self, project, reshape, on_change, parent=None):
        super().__init__("Reshape", parent)
        self.project = project
        self.settings = reshape
        self._on_change = on_change
        self.on_preview = lambda: None  # the window draws the preview again
        self._showing = False  # while the fields are being filled in, not typed in
        row = QHBoxLayout()
        self.kinds, group = {}, QButtonGroup(self)
        for kind, word in WORDS.items():
            self.kinds[kind] = QRadioButton(word)
            self.kinds[kind].clicked.connect(lambda checked=False, k=kind: self._choose_kind(k))
            group.addButton(self.kinds[kind])
            row.addWidget(self.kinds[kind])
        row.addStretch(1)
        self.layout_.addLayout(row)

        self.amount, self.amount_label, self.amount_unit = FieldEdit("0"), QLabel("Angle"), QLabel("°")
        self.amount.setFixedWidth(80)
        self.amount.textEdited.connect(self._typed)
        self.toward = QComboBox()
        self.toward.activated.connect(lambda _: self._set(toward=self.toward.currentData()))
        self.axis = QComboBox()
        for label, axis in (("Longest way", None), *zip(WAYS, "xyz")):
            self.axis.addItem(label, axis)
        self.axis.setToolTip("Which way the shape is long. The change runs along this way.")
        self.axis.activated.connect(lambda _: self._set(axis=self.axis.currentData(), toward=None))
        self.hold = QComboBox()
        self.hold.activated.connect(lambda _: self._set(hold=self.hold.currentData()))
        self.toward_label = QLabel("Bend toward")
        self.toward.setToolTip("The side the shape bends to, and the axis it bends around. The view shows that axis as a "
                               "colored line.")
        self.curve = QComboBox()
        self.curve.setToolTip("Curved sides need extra triangles, so keep the triangles box below ticked")
        self.curve.activated.connect(lambda _: self._set(curve=self.curve.currentData()))
        self.curve_label = QLabel("Sides")
        for label, field, unit in ((self.amount_label, self.amount, self.amount_unit),
                                   (self.toward_label, self.toward, None), (self.curve_label, self.curve, None),
                                   (QLabel("Along"), self.axis, None),
                                   (QLabel("Keep still"), self.hold, None)):
            line = QHBoxLayout()
            label.setMinimumWidth(80)
            line.addWidget(label)
            line.addWidget(field)
            if unit is not None:
                line.addWidget(unit)
            line.addStretch(1)
            self.layout_.addLayout(line)

        self.only_part = QCheckBox("Just part of it")
        self.only_part.setToolTip("Two markers show on the box. Slide them to where the reshape starts and stops.")
        self.only_part.clicked.connect(lambda checked: self._set(only_part=checked))
        self.layout_.addWidget(self.only_part)
        self.part_box = QWidget()
        line = QHBoxLayout(self.part_box)
        line.setContentsMargins(0, 0, 0, 0)
        self.part_fields = []
        for word in ("From", "to"):
            field = FieldEdit("")
            field.setFixedWidth(55)
            field.setAccessibleName(f"{word} percent")
            field.textEdited.connect(self._typed)
            line.addWidget(QLabel(word))
            line.addWidget(field)
            self.part_fields.append(field)
        line.addWidget(QLabel("%"))
        line.addStretch(1)
        self.layout_.addWidget(self.part_box)
        self.add_triangles = QCheckBox("Add triangles for a smooth curve")
        self.add_triangles.setToolTip("Cuts long triangles into shorter ones, only where the curve needs them.")
        self.add_triangles.clicked.connect(lambda checked: self._set(add_triangles=checked))
        self.layout_.addWidget(self.add_triangles)
        self.count = QLabel("")
        self.count.setWordWrap(True)
        self.count.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self.count)
        self.hint = QLabel("")
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self.hint)
        self.layout_.addWidget(self.status)
        self.button = self.primary = QPushButton("Bend")
        self.button.clicked.connect(self.apply)
        self.show_settings()

    # ---- from the fields to the settings

    def _set(self, **changes):
        for name, value in changes.items():
            setattr(self.settings, name, value)
        self.show_settings()
        self.on_preview()

    def _choose_kind(self, kind):
        self.settings.kind = kind
        self.settings.reset_amount()
        self._set()

    def _typed(self, *_):
        """Read the typed numbers. Half-typed ones are left until they are whole."""
        try:
            amount = _number(self.amount)
            part = [_number(field) / 100 for field in self.part_fields]
        except ValueError:
            self.button.setEnabled(False)
            return
        self.settings.amount = amount / 100 if self.settings.kind == "taper" else amount
        if self.settings.only_part:
            self.settings.part = part
        self.update_enabled()
        self.on_preview()

    # ---- from the settings to the fields

    def show_settings(self):
        """Fill in every field from the settings (a drag, or a choice, has changed them)."""
        now, still = self.settings, self.settings.still()
        axis = still.axis if still is not None else "xyz".index(now.axis or "z")
        self.kinds[now.kind].setChecked(True)
        taper = now.kind == "taper"
        self.amount_label.setText(("Both ends" if now.hold == "middle" else "Far end") if taper else "Angle")
        self.amount_unit.setText("% of its size" if taper else "°")
        self.amount.setText(f"{now.amount * 100:.0f}" if taper else f"{now.amount:.{settings.get().angle_decimals}f}")
        for field, value in zip(self.part_fields, now.part):
            field.setText(f"{value * 100:.0f}")
        self.axis.setCurrentIndex(self.axis.findData(now.axis))
        long = "" if still is None else f": {'XYZ'[self._longest()]}"
        self.axis.setItemText(0, f"Longest way{long}")
        choices = CURVES.get(now.kind, ())
        self.curve.clear()
        for label, curve in choices:
            self.curve.addItem(label, curve)
        if choices:
            self.curve.setCurrentIndex(self.curve.findData(
                now.curve if (now.kind, now.curve) in _ALLOWED else "smooth" if now.only_part else "straight"))
        self.curve_label.setText("Sides" if taper else "Turning")
        for widget in (self.curve, self.curve_label):
            widget.setVisible(bool(choices))
        self.hold.clear()
        for label, hold in (*zip(ENDS[axis], ("start", "end")), ("The middle", "middle")):
            self.hold.addItem(label, hold)
        self.hold.setCurrentIndex(self.hold.findData(now.hold))
        sides = [side for k in range(3) if k != axis for side in reversed(SIDES[k])]
        if now.toward is not None and now.toward not in sides:
            now.toward = None  # the selection has changed and is long another way
        self.toward.clear()
        around = {side: "XYZ"[3 - axis - k] for k in range(3) if k != axis for side in SIDES[k]}
        thin = ""
        if still is not None:
            k = int(np.argmax(np.abs(now.plan(kind="bend", amount=0.0, toward=None).toward)))
            thin = f": {SIDES[k][1]}, around {around[SIDES[k][1]]}"
        self.toward.addItem(f"Thinnest way{thin}", None)
        for side in sides:
            self.toward.addItem(f"{side.capitalize()}, around {around[side]}", side)
        self.toward.setCurrentIndex(self.toward.findData(now.toward))
        for widget in (self.toward, self.toward_label):
            widget.setVisible(now.kind == "bend")
        self.only_part.setChecked(now.only_part)
        self.part_box.setVisible(now.only_part)
        self.add_triangles.setChecked(now.add_triangles)
        self.update_enabled()

    def update_enabled(self):
        now = self.settings
        ready = now.has_models()
        self.button.setText(WORDS[now.kind])
        problem = ""
        if ready and not now.is_neutral():
            try:
                now.plan()
            except ValueError as error:
                problem = str(error)
        self.status.setText(problem)
        self.button.setEnabled(ready and not now.is_neutral() and not problem)
        if not ready:
            self.hint.setText("Select one or more models. Several are reshaped together, as one.")
            self.count.setText("")
            return
        self.hint.setText({"bend": "Drag an arrow at either end of the box, or type an angle.",
                           "taper": "Drag a side of either end in or out, or type its size.",
                           "twist": "Drag the ring at either end around, or type an angle."}[now.kind]
                          + (" The middle stays still." if now.hold == "middle" else " The other end stays still.")
                          + " It cannot be edited afterward, but Undo takes it back.")
        self._show_count()

    def _longest(self):
        """0, 1 or 2: the way the selection is longest."""
        return self.settings.plan(kind="twist", amount=0.0, axis=None).axis

    def _show_count(self):
        before = sum(len(m.mesh.triangles) for m in self.project.transform_targets())
        done = self.settings.preview()
        after = before if done is None else sum(len(mesh.triangles) for _, mesh in done)
        self.count.setText(f"Triangles: {before:,}" + (f" now, {after:,} after" if done is not None else ""))

    def apply(self):
        try:
            self.settings.apply()
        except ValueError as error:
            self._show_error(error)
            return
        self.show_settings()
        self._on_change()
