"""The Photo tool's section of the right panel: put a photo on a plane, then set its size, turn, opacity and lock."""
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QSlider, \
    QVBoxLayout, QWidget

from meshmaster import photos, settings, theme
from meshmaster.operation_panels import _number, _Panel
from meshmaster.status import UNIT_SHORT
from meshmaster.widgets import FieldEdit

VIEW_LABELS = (("Front", "front"), ("Right", "right"), ("Top", "top"), ("Back", "back"), ("Left", "left"),
               ("Bottom", "bottom"))
PRIVACY = "The photo is saved inside the project file: anyone you send the project to gets the photo too."


class PhotoPanel(_Panel):
    def __init__(self, project, on_change, on_added=None, parent=None):
        super().__init__("Photo", parent)
        self.project = project
        self._on_change = on_change
        self._on_added = on_added or on_change
        self.on_points_changed = None  # the window shows the points, and sends clicks here while they are picked
        self.on_opacity_preview = None  # called with (plane, opacity) while the slider is dragged
        self._points = []
        self._shown_for = None  # the plane whose photo the fields are showing
        self._edited = set()  # the fields typed in since: "size", "turn"
        self._size_from = "height"  # which of the two sizes was typed last

        row = QHBoxLayout()
        self.view_label = QLabel("Seen from")
        self.view = QComboBox()
        for label, name in VIEW_LABELS:
            self.view.addItem(label, name)
        row.addWidget(self.view_label)
        row.addWidget(self.view, 1)

        self.settings_box = QWidget()  # everything about the selected photo
        box = QVBoxLayout(self.settings_box)
        box.setContentsMargins(0, 0, 0, 0)
        self.fields = {}
        self.units = []
        for name, label, unit in (("width", "Width", None), ("height", "Height", None), ("turn", "Turn", "°")):
            line = QHBoxLayout()
            words = QLabel(label)
            words.setMinimumWidth(60)
            edit = self.fields[name] = FieldEdit("")
            edit.setFixedWidth(80)
            edit.setAccessibleName(label)
            edit.textEdited.connect(lambda text, n=name: self._typed(n))
            after = QLabel(unit or "")
            if unit is None:
                self.units.append(after)
            line.addWidget(words)
            line.addWidget(edit)
            line.addWidget(after)
            line.addStretch(1)
            box.addLayout(line)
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
        self.two_points.setToolTip("Click two points on the photo, then type how far apart they really are")
        self.two_points.clicked.connect(self._toggle_picking)
        box.addWidget(self.two_points, alignment=Qt.AlignLeft)
        line = QHBoxLayout()
        self.distance_label = QLabel("Real distance")
        self.distance = FieldEdit("")
        self.distance.setFixedWidth(80)
        self.distance.setAccessibleName("Real distance")
        self.distance_unit = QLabel("")
        self.units.append(self.distance_unit)
        line.addWidget(self.distance_label)
        line.addWidget(self.distance)
        line.addWidget(self.distance_unit)
        line.addStretch(1)
        box.addLayout(line)
        self.layout_.addWidget(self.settings_box)

        self.hint = QLabel("")
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self.hint)
        self.layout_.addWidget(self.status)
        self.layout_.addLayout(row)
        self.another = QPushButton("Add another photo…")
        self.another.clicked.connect(lambda checked=False: self.choose())
        self.layout_.addWidget(self.another, alignment=Qt.AlignLeft)
        self.remove = QPushButton("Remove photo")
        self.remove.clicked.connect(self._remove)
        self.layout_.addWidget(self.remove, alignment=Qt.AlignLeft)
        self.privacy = QLabel(PRIVACY)
        self.privacy.setWordWrap(True)
        self.privacy.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self.privacy)
        self.button = self.primary = QPushButton("Choose a photo…")
        self.button.clicked.connect(self._press)
        self.update_enabled()

    # ---- what is selected

    def plane(self):
        """The one selected plane that holds a photo, or None."""
        planes = self.project.plane_selection
        return planes[0] if len(planes) == 1 and planes[0].photo is not None else None

    def _bare_plane(self):
        """The one selected plane without a photo, which a new photo goes on; or None."""
        planes = self.project.plane_selection
        return planes[0] if len(planes) == 1 and planes[0].photo is None else None

    def update_enabled(self):
        plane = self.plane()
        if plane is not self._shown_for:
            self._shown_for = plane
            self._edited.clear()
            self.status.setText("")
            self._stop()
        if self.two_points.isChecked() and plane.locked:
            self._stop()
        self.settings_box.setVisible(plane is not None)
        self.another.setVisible(plane is not None)
        self.remove.setVisible(plane is not None)
        self.view_label.setText("Seen from" if plane is None else "Next photo seen from")
        self.button.setText("Choose a photo…" if plane is None else "Apply")
        for label in self.units:
            label.setText(UNIT_SHORT.get(self.project.unit, ""))
        on_bare = self._bare_plane() is not None
        self.view_label.setVisible(not on_bare)
        self.view.setVisible(not on_bare)
        if plane is not None:
            self._show_photo(plane)
        self._show_picking()

    def _show_photo(self, plane):
        photo = plane.photo
        if "size" not in self._edited:
            self.fields["width"].setText(self._text(photo.width))
            self.fields["height"].setText(self._text(photo.height))
        if "turn" not in self._edited:
            self.fields["turn"].setText(f"{photo.turn:.{settings.get().angle_decimals}f}")
        for field in self.fields.values():
            field.setEnabled(not plane.locked)
        self.two_points.setEnabled(not plane.locked)
        self.lock.setChecked(plane.locked)
        if not self.opacity.isSliderDown():
            self.opacity.blockSignals(True)
            self.opacity.setValue(round(photo.opacity * 100))
            self.opacity.blockSignals(False)
            self.opacity_label.setText(f"{round(photo.opacity * 100)}%")

    def _show_picking(self):
        plane, picking = self.plane(), self.two_points.isChecked()
        for widget in (self.distance_label, self.distance, self.distance_unit):
            widget.setVisible(picking)
        self.distance.setEnabled(len(self._points) == 2)
        if picking:
            self.hint.setText({0: "Click a point on the photo.", 1: "Click a second point on the photo.",
                               2: "Type how far apart the two points really are, then press Apply."}[len(self._points)])
        elif plane is not None and plane.locked:
            self.hint.setText("The photo is locked: clicks in the 3D view go past it.")
        elif plane is not None:
            self.hint.setText("Use Move, Rotate and Scale to place the photo, or type its size here.")
        elif self._bare_plane() is not None:
            self.hint.setText("The photo goes on the selected plane.")
        else:
            self.hint.setText("The photo goes just behind your models, as tall as they are. Select a plane first to "
                              "put it on that plane instead.")

    @staticmethod
    def _text(value):
        return f"{value:.{settings.get().length_decimals}f}"

    # ---- adding and removing

    def _press(self):
        if self.plane() is None:
            self.choose()
        else:
            self.apply()

    def choose(self):
        """Ask for a picture and put it on a plane."""
        endings = " ".join(f"*{suffix}" for suffix in photos.SUFFIXES)
        path, _ = QFileDialog.getOpenFileName(self, "Choose a photo", "", f"Pictures ({endings})")
        if path:
            self.add(path)

    def add(self, path):
        plane = self._bare_plane()
        view = self.view.currentData()
        if plane is not None:  # the usual view of a plane that faces this way
            view = ("right", "front", "top")[int(np.argmax(np.abs(plane.normal)))]
        try:
            self.project.add_photo(path, view=view, plane=plane)
        except (OSError, ValueError) as error:
            self._show_error(error)
            return
        self.status.setText("")
        self._on_added()

    def _remove(self):
        plane = self.plane()
        if plane is not None:
            self.project.remove_photo(plane)
            self._on_change()

    # ---- size, turn, opacity and lock

    def _typed(self, name):
        if name == "turn":
            self._edited.add("turn")
            return
        self._edited.add("size")
        self._size_from = name
        other = "height" if name == "width" else "width"
        pixels = self.plane().photo.pixels
        shape = pixels[1] / pixels[0] if name == "width" else pixels[0] / pixels[1]
        try:
            self.fields[other].setText(self._text(float(self.fields[name].text()) * shape))
        except ValueError:
            self.fields[other].setText("")

    def apply(self):
        plane = self.plane()
        if plane is None:
            return
        try:
            if self.two_points.isChecked():
                if len(self._points) != 2:
                    raise ValueError("Click two points on the photo first.")
                self.project.resize_photo(plane, *self._points, _number(self.distance))
            else:
                changes = {}
                if "size" in self._edited:
                    changes[self._size_from] = _number(self.fields[self._size_from])
                if "turn" in self._edited:
                    changes["turn"] = _number(self.fields["turn"])
                if changes:
                    self.project.set_photo(plane, **changes)
        except ValueError as error:
            self._show_error(error)
            return
        self._edited.clear()
        self.status.setText("")
        self._stop()
        self._on_change()

    def _opacity_moved(self, value):
        self.opacity_label.setText(f"{value}%")
        if not self.opacity.isSliderDown():  # a key or a click on the slider: done at once
            self._set_opacity()
        elif self.on_opacity_preview is not None and self.plane() is not None:
            self.on_opacity_preview(self.plane(), value / 100)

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

    def add_point(self, point):
        """A point clicked on the photo. A third one starts again from it."""
        if len(self._points) == 2:
            self._points = []
        self._points.append(np.asarray(point, dtype=float))
        self.status.setText("")
        self._points_changed()
        if len(self._points) == 2:
            self.distance.setText(self._text(float(np.linalg.norm(self._points[1] - self._points[0]))))
            self.distance.setFocus()
            self.distance.selectAll()

    def missed(self):
        self.hint.setText("That click was beside the photo. Click on the photo.")

    def stop_picking(self):
        """Forget the points and stop picking them (another tool was chosen)."""
        if self.two_points.isChecked():
            self._stop()
            self._show_picking()

    def _toggle_picking(self, checked):
        self._points = []
        self._points_changed()

    def _stop(self):
        if self.two_points.isChecked() or self._points:
            self.two_points.setChecked(False)
            self._points = []
            if self.on_points_changed is not None:
                self.on_points_changed()

    def _points_changed(self):
        self._show_picking()
        if self.on_points_changed is not None:
            self.on_points_changed()
