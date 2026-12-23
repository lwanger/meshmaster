"""The settings of a photo on a plane: its size, turn, opacity and lock. They are part of the Plane tool's page.

What is typed shows in the view at once; Apply makes it one undo step."""
import math
from dataclasses import replace

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from meshmaster import settings, theme
from meshmaster.operation_panels import _number
from meshmaster.status import UNIT_SHORT
from meshmaster.widgets import FieldEdit, reset_button

SIZES = ("width", "height")
FACTORS = ("scale", "scale_width", "scale_height")


class PhotoPanel(QWidget):
    def __init__(self, project, on_change, parent=None):
        super().__init__(parent)
        self.project = project
        self._on_change = on_change
        self.on_points_changed = None  # the window shows the points, and sends clicks here while they are picked
        self.on_preview = None  # called with (plane, Photo) to show it like that, or (plane, None) as it is
        self.on_edited = None  # called when can_apply may have changed
        self._points = []
        self._plane = None  # the plane whose photo the fields are showing
        self._shape = None  # the size and turn that photo had when the fields were last filled in
        self._size = {}  # what was typed since: "width", "height" or both, exact
        self._turn = None  # the turn typed since
        self._bad = None  # the field that holds something that cannot be used

        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        self.fields, self.labels, self.units = {}, {}, []
        size_row = QHBoxLayout()
        for name, label in (("width", "Width"), ("height", "Height")):
            size_row.addWidget(self._label(name, label, 60 if name == "width" else 0))
            size_row.addWidget(self._field(name, label, 60))
        self.units.append(QLabel(""))
        size_row.addWidget(self.units[0])
        size_row.addStretch(1)
        box.addLayout(size_row)

        scale_row = QHBoxLayout()
        scale_row.addWidget(self._label("scale", "Scale by", 60))
        scale_row.addWidget(self._field("scale", "Scale by", 52))
        for name, label in (("scale_width", "Width"), ("scale_height", "Height")):
            scale_row.addWidget(self._label(name, label))
            scale_row.addWidget(self._field(name, f"Scale {label.lower()} by", 48))
        self.uniform = QCheckBox("Uniform")
        self.uniform.setChecked(True)
        self.uniform.setToolTip("Keep the photo's proportions. Untick to stretch it.")
        self.uniform.toggled.connect(self._uniform_toggled)
        self.size_reset = reset_button(self.reset_size, "Put the size back as it was")
        scale_row.addWidget(self.uniform)
        scale_row.addWidget(self.size_reset)
        scale_row.addStretch(1)
        box.addLayout(scale_row)
        self.unstretch = QPushButton("Back to the picture's proportions")
        self.unstretch.setToolTip("Show the photo unstretched, at this width")
        self.unstretch.clicked.connect(self._unstretch)
        box.addWidget(self.unstretch, alignment=Qt.AlignLeft)

        turn_row = QHBoxLayout()
        turn_row.addWidget(self._label("turn", "Turn", 60))
        turn_row.addWidget(self._field("turn", "Turn", 60))
        turn_row.addWidget(QLabel("°"))
        turn_row.addWidget(reset_button(self._reset_turn, "Turn the photo upright"))
        turn_row.addStretch(1)
        box.addLayout(turn_row)

        line = QHBoxLayout()
        words = QLabel("Opacity")
        words.setMinimumWidth(60)
        self.opacity = QSlider(Qt.Horizontal)
        self.opacity.setRange(5, 100)  # never quite invisible, so it cannot be lost
        self.opacity.setToolTip("Drag left to see through the photo")
        self.opacity_label = QLabel("100%")
        self.opacity.valueChanged.connect(self._opacity_moved)
        self.opacity.sliderReleased.connect(self._set_opacity)
        line.addWidget(words)
        line.addWidget(self.opacity, 1)
        line.addWidget(self.opacity_label)
        box.addLayout(line)
        self.lock = QCheckBox("Lock the photo in place")
        self.lock.setToolTip("Clicks and drags in the 3D view then go past the photo. To unlock it, select it in the "
                             "model list.")
        self.lock.clicked.connect(self._set_lock)
        box.addWidget(self.lock)

        self.two_points = QPushButton("Resize by two points")
        self.two_points.setCheckable(True)
        self.two_points.setToolTip("For when you know how big something in the photo really is. Click its two ends, "
                                   "type its real size, and the whole photo is resized to match.")
        self.two_points.clicked.connect(self._toggle_picking)
        box.addWidget(self.two_points, alignment=Qt.AlignLeft)
        line = QHBoxLayout()
        self.distance_label = QLabel("Real distance")
        self.distance = FieldEdit("")
        self.distance.setFixedWidth(80)
        self.distance.setAccessibleName("Real distance")
        self.distance.textEdited.connect(self._distance_typed)
        self.distance_unit = QLabel("")
        self.units.append(self.distance_unit)
        line.addWidget(self.distance_label)
        line.addWidget(self.distance)
        line.addWidget(self.distance_unit)
        line.addStretch(1)
        box.addLayout(line)
        self.hint = QLabel("")
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet(theme.hint_style())
        box.addWidget(self.hint)
        self._show_factors()

    def _label(self, name, text, width=0):
        label = self.labels[name] = QLabel(text)
        label.setMinimumWidth(width)
        return label

    def _field(self, name, label, width):
        edit = self.fields[name] = FieldEdit("1" if name in FACTORS else "")
        edit.setFixedWidth(width)
        edit.setAccessibleName(label)
        edit.textEdited.connect(lambda text, n=name: self._typed(n))
        return edit

    # ---- what is selected

    def plane(self):
        """The one selected plane that holds a photo, or None."""
        planes = self.project.plane_selection
        return planes[0] if len(planes) == 1 and planes[0].photo is not None else None

    def update_enabled(self):
        plane = self.plane()
        shape = None if plane is None else (plane.photo.width, plane.photo.stretch, plane.photo.across, plane.photo.up)
        if plane is not self._plane:
            self._drop_edits()
            self._stop()
        elif shape != self._shape or (plane is not None and plane.locked):  # changed elsewhere, undone, or locked
            self._drop_edits()
        self._plane, self._shape = plane, shape
        for label in self.units:
            label.setText(UNIT_SHORT.get(self.project.unit, ""))
        if plane is None:
            return
        if self.two_points.isChecked() and plane.locked:
            self._stop()
        self._show_photo(plane)
        self._show_picking()

    def _show_photo(self, plane):
        self._fill()
        for widget in (*self.fields.values(), self.uniform, self.size_reset, self.unstretch, self.two_points):
            widget.setEnabled(not plane.locked)
        self.lock.setChecked(plane.locked)
        if not self.opacity.isSliderDown():
            self.opacity.blockSignals(True)
            self.opacity.setValue(round(plane.photo.opacity * 100))
            self.opacity.blockSignals(False)
            self.opacity_label.setText(f"{round(plane.photo.opacity * 100)}%")

    def _fill(self, keep=()):
        """Show the size and turn as they would become, except in the fields named (being typed in)."""
        photo = self.draft()
        texts = {"width": self._text(photo.width), "height": self._text(photo.height),
                 "turn": f"{photo.turn:.{settings.get().angle_decimals}f}"}
        for name, text in texts.items():
            if name not in keep and name != self._bad:
                self.fields[name].setText(text)
        self.unstretch.setVisible(abs(photo.stretch - 1) > 1e-6)

    @staticmethod
    def _text(value):
        return f"{value:.{settings.get().length_decimals}f}"

    def _show_picking(self):
        plane, picking = self.plane(), self.two_points.isChecked()
        for widget in (self.distance_label, self.distance, self.distance_unit):
            widget.setVisible(picking)
        self.distance.setEnabled(len(self._points) == 2)
        if picking:
            self.hint.setText({
                0: "Step 1 of 3: think of something in the photo whose real size you know, such as a height of 120. "
                   "Click one end of it.",
                1: "Step 2 of 3: click its other end.",
                2: "Step 3 of 3: type its real size. The whole photo is resized to match, and the first point stays "
                   "where it is. Press Apply to keep it."}[len(self._points)])
        elif plane is not None and plane.locked:
            self.hint.setText("The photo is locked: clicks in the 3D view go past it.")
        else:
            self.hint.setText("The view shows a new size or turn as you type; Apply keeps it. Move, Rotate and Scale "
                              "work on the photo too. Know the real size of something in it? Use Resize by two points.")

    # ---- size and turn: shown while they are typed, set by apply

    def draft(self):
        """The selected photo as what is typed would make it."""
        photo = self.plane().photo
        if self._size:
            photo = photo.sized(**self._size)
        if self._turn is not None:
            photo = photo.turned_to(self._turn)
        return photo

    def can_apply(self):
        if self.two_points.isChecked():
            return len(self._points) == 2
        return bool(self._size or self._turn is not None or self._bad)

    def _typed(self, name):
        if self.two_points.isChecked():
            self._stop()
            self._show_picking()
        self._bad = None
        try:
            value = float(self.fields[name].text())
            if not math.isfinite(value) or (name != "turn" and value <= 0):
                raise ValueError
        except ValueError:  # not a number yet, or not one that can be used: the view waits for one
            self._bad = name
            self._edited()
            return
        if name == "turn":
            self._turn = value
        elif name in SIZES:
            if self.uniform.isChecked():
                self._size = {name: value}
            else:
                now = self.draft()
                self._size = {"width": now.width, "height": now.height, name: value}
            self._reset_factors()
        else:
            photo = self.plane().photo
            if name == "scale":
                self._size = {"width": photo.width * value}
            else:
                now = self.draft()
                side = name.removeprefix("scale_")
                self._size = {"width": now.width, "height": now.height, side: getattr(photo, side) * value}
                other = "scale_height" if side == "width" else "scale_width"
                other_side = other.removeprefix("scale_")
                self.fields[other].setText(f"{getattr(now, other_side) / getattr(photo, other_side):.4g}")
        self._fill(keep=(name,))
        self._edited()

    def _edited(self):
        self.show_preview()
        if self.on_edited is not None:
            self.on_edited()

    def show_preview(self):
        """Show the photo in the view as what is typed would make it."""
        if self.on_preview is None or self._plane is None:
            return
        if len(self._points) == 2:
            photo, a = self._plane.photo, self._points[0]
            self.on_preview(self._plane, photo.sized(width=photo.width * self._grown()),
                            a + (self._plane.origin - a) * self._grown())
        elif self._size or self._turn is not None:
            self.on_preview(self._plane, self.draft())

    def _drop_edits(self):
        edited = bool(self._size or self._turn is not None)
        self._size, self._turn, self._bad = {}, None, None
        self._reset_factors()
        if edited and self.on_preview is not None:
            self.on_preview(self._plane, None)

    def _reset_factors(self):
        for name in FACTORS:
            self.fields[name].setText("1")

    def reset_size(self):
        if self._bad != "turn":
            self._bad = None
        self._size = {}
        self._reset_factors()
        self._show_as_it_is()

    def _show_as_it_is(self):
        self._fill()
        if self.on_preview is not None:
            self.on_preview(self._plane, self.draft())
        if self.on_edited is not None:
            self.on_edited()

    def _reset_turn(self):
        if self.plane().locked:
            return
        if self._bad == "turn":
            self._bad = None
        self._turn = None if abs(self.plane().photo.turn) < 1e-9 else 0.0
        self._show_as_it_is()

    def _unstretch(self):
        photo = self.draft()
        self._size = {"width": photo.width, "height": photo.width * photo.pixels[1] / photo.pixels[0]}
        self._bad = None
        self._reset_factors()
        self._show_as_it_is()

    def _uniform_toggled(self, checked):
        self._show_factors()
        if self.plane() is None:
            return
        if self._bad in (*SIZES, *FACTORS):
            self._bad = None
        if checked and len(self._size) == 2:  # stretched since: the width stays, the height follows it again
            self._size = {"width": self._size["width"]}
        self._reset_factors()
        self._show_as_it_is()

    def _show_factors(self):
        uniform = self.uniform.isChecked()
        self.fields["scale"].setVisible(uniform)
        for name in ("scale_width", "scale_height"):
            self.labels[name].setVisible(not uniform)
            self.fields[name].setVisible(not uniform)

    def apply(self):
        """Set what was typed, as one undo step. Raises ValueError when it cannot be used."""
        plane = self.plane()
        if plane is None:
            return
        if self.two_points.isChecked():
            if len(self._points) != 2:
                raise ValueError("Click two points on the photo first.")
            self.project.resize_photo(plane, *self._points, _number(self.distance))
        elif self._bad is not None:
            _number(self.fields[self._bad])
            raise ValueError("Enter a number of degrees." if self._bad == "turn" else
                             "A photo's size must be more than zero.")
        else:
            changes = dict(self._size)
            if self._turn is not None:
                changes["turn"] = self._turn
            if changes:
                self.project.set_photo(plane, **changes)
        self._size, self._turn = {}, None  # they are the photo's own now
        self._reset_factors()
        self._stop()
        self._on_change()

    # ---- opacity and lock: set at once

    def _opacity_moved(self, value):
        self.opacity_label.setText(f"{value}%")
        if not self.opacity.isSliderDown():  # a key or a click on the slider: done at once
            self._set_opacity()
        elif self.on_preview is not None and self.plane() is not None:
            self.on_preview(self.plane(), replace(self.draft(), opacity=value / 100))

    def _set_opacity(self):
        plane = self.plane()
        if plane is not None and round(plane.photo.opacity * 100) != self.opacity.value():
            self.project.set_photo(plane, opacity=self.opacity.value() / 100)
            self._on_change()

    def _set_lock(self, checked):
        if self.plane() is not None:
            self.project.set_photo(self.plane(), locked=checked)
            self._on_change()

    # ---- resizing by two points

    def picking_on(self):
        """The plane whose photo is waiting for clicks, or None."""
        return self.plane() if self.two_points.isChecked() else None

    def points(self):
        return list(self._points)

    def shown_points(self):
        """The points where the view shows them: the second one moves with the real distance typed."""
        if len(self._points) == 2 and self._grown() != 1:
            a, b = self._points
            return [a, a + (b - a) * self._grown()]
        return self.points()

    def _grown(self):
        """How many times larger the real distance typed makes the photo; 1 while there is none that can be used."""
        try:
            distance = float(self.distance.text())
        except ValueError:
            return 1.0
        apart = float(np.linalg.norm(self._points[1] - self._points[0]))
        return distance / apart if apart > 1e-9 and math.isfinite(distance) and distance > 0 else 1.0

    def _distance_typed(self, _text):
        if len(self._points) == 2 and self.on_points_changed is not None:
            self.show_preview()
            self.on_points_changed()

    def add_point(self, point):
        """A point clicked on the photo. A third one starts again from it."""
        if len(self._points) == 2:
            self._points = []
            self._show_as_it_is()
        self._points.append(np.asarray(point, dtype=float))
        if len(self._points) == 2:
            self.distance.setText(self._text(float(np.linalg.norm(self._points[1] - self._points[0]))))
        self._points_changed()
        if len(self._points) == 2:
            self.distance.setFocus()
            self.distance.selectAll()

    def missed(self):
        self.hint.setText("That click was beside the photo. Click on the photo.")

    def leave(self):
        """Forget what was typed and the points (another tool was chosen)."""
        self._drop_edits()
        self._stop()
        self.update_enabled()

    def _toggle_picking(self, checked):
        self._drop_edits()  # the points are clicked on the photo as it is
        self._fill()
        previewed, self._points = len(self._points) == 2, []
        if previewed:
            self._show_as_it_is()
        self._points_changed()

    def _stop(self):
        if self.two_points.isChecked() or self._points:
            self.two_points.setChecked(False)
            previewed, self._points = len(self._points) == 2, []
            if previewed and self.on_preview is not None and self._plane is not None:
                self.on_preview(self._plane, None)
            if self.on_points_changed is not None:
                self.on_points_changed()

    def _points_changed(self):
        self._show_picking()
        if self.on_points_changed is not None:
            self.on_points_changed()
        if self.on_edited is not None:
            self.on_edited()
