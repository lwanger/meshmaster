"""The box for File > Save turning picture...: how an animated GIF of the turning model should be."""
from time import perf_counter

import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QHBoxLayout, QLabel, QSpinBox, QVBoxLayout, QWidget)

from meshmaster import colors
from meshmaster.file_actions import format_bytes, format_number
from meshmaster.render import Turntable, camera_data, estimate_orbit_bytes, orbit_plan, orbit_sample_bytes

AXES = (("z", "Upright (z)"), ("x", "Left to right (x)"), ("y", "Front to back (y)"))
STARTS = (("current", "The view on screen"), ("iso", "Front right, from above"), ("front", "Front"), ("back", "Back"),
          ("left", "Left"), ("right", "Right"), ("top", "Top"), ("bottom", "Bottom"))
OTHER = "other"
WHITE = colors.hex_of((255, 255, 255))
BACKGROUNDS = ((WHITE, "White"), (colors.hex_of((230, 230, 230)), "Light gray"), (colors.hex_of((32, 32, 32)), "Dark gray"),
               (colors.hex_of((188, 216, 238)), "Sky blue"), (None, "See-through"), (OTHER, "Other color..."))
PREVIEW = 360  # pixels along the longer side of the preview
REST = .8  # seconds the preview of a picture that plays once rests at its end before it starts again


def shown_photos(project):
    return [p for p in project.planes if p.photo is not None and not p.hidden]


class OrbitDialog(QDialog):
    """Asks how the picture should turn. `settings()` is what Project.render_orbit takes; `choices()` can be given
    back as `remembered`, to start from the same answers."""

    def __init__(self, window, remembered=None):
        super().__init__(window)
        self.window_ = window
        self.setWindowTitle("Save turning picture")
        self._sample = None  # the bytes of one small frame, once measured

        self.axis_combo = self._combo(AXES)
        self.degrees_spin = self._number(360, 1, 3600, 1, "\N{DEGREE SIGN}", 15)
        self.seconds_spin = self._number(5, .2, 120, 2, " seconds", .5)
        self.seconds_spin.setToolTip("The time for a full 360\N{DEGREE SIGN}. Half a turn takes half as long.")
        self.direction_combo = self._combo(((True, "Clockwise"), (False, "Counterclockwise")))
        self.direction_combo.setToolTip("The way the model turns, seen from above (from the + end of the axis).")
        self.centered_check = QCheckBox("Turn to both sides of it")
        self.centered_check.setToolTip("The starting view becomes the middle of the turn: 90\N{DEGREE SIGN} goes from 45\N{DEGREE SIGN} on one "
                                       "side of it to 45\N{DEGREE SIGN} on the other.")
        self.back_check = QCheckBox("Then turn back again")
        self.loop_check = QCheckBox("Repeat forever")
        self.loop_check.setChecked(True)
        self.start_combo = self._combo(STARTS)
        view = window.viewport
        self.width_spin = self._whole(600, 16, 4000, " px")
        self.height_spin = self._whole(round(600 * view.height() / max(1, view.width())), 16, 4000, " px")
        self.fps_spin = self._whole(12, 1, 50, " frames a second")
        self.fps_spin.setToolTip("More is smoother, and makes a larger file.")
        self.background_combo = self._combo(BACKGROUNDS)
        self._other = WHITE
        self.photos_check = QCheckBox("Show the pictures on planes")
        self.photos_check.setChecked(True)
        self.photos_check.setVisible(bool(shown_photos(window.project)))
        self.summary_label = QLabel()
        self.summary_label.setWordWrap(True)

        size = QWidget()
        row = QHBoxLayout(size)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.width_spin)
        row.addWidget(QLabel("\N{MULTIPLICATION SIGN}"))
        row.addWidget(self.height_spin)
        row.addStretch(1)
        form = QFormLayout()
        form.addRow("Axis", self.axis_combo)
        form.addRow("Turn by", self.degrees_spin)
        form.addRow("One full rotation takes", self.seconds_spin)
        form.addRow("Direction", self.direction_combo)
        form.addRow("", self.back_check)
        form.addRow("", self.loop_check)
        form.addRow("Start from", self.start_combo)
        form.addRow("", self.centered_check)
        form.addRow("Picture size", size)
        form.addRow("Smoothness", self.fps_spin)
        form.addRow("Background", self.background_combo)
        form.addRow("", self.photos_check)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.save_button = self.buttons.addButton("Save...", QDialogButtonBox.AcceptRole)
        self.save_button.setDefault(True)
        self.preview_label = QLabel("Drawing the preview...")
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setFixedSize(PREVIEW, PREVIEW)
        beside = QHBoxLayout()
        beside.addLayout(form)
        beside.addSpacing(12)
        beside.addWidget(self.preview_label, 0, Qt.AlignTop)
        layout = QVBoxLayout(self)
        layout.addLayout(beside)
        layout.addWidget(self.summary_label)
        layout.addWidget(self.buttons)
        self._table, self._pictures, self._look, self._began = None, {}, None, perf_counter()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._play)
        self.finished.connect(self._stop)
        self._measure_soon = QTimer(self)
        self._measure_soon.setSingleShot(True)
        self._measure_soon.setInterval(600)
        self._measure_soon.timeout.connect(self.measure)

        self._fields = {"axis": self.axis_combo, "degrees": self.degrees_spin, "seconds": self.seconds_spin,
                        "clockwise": self.direction_combo, "back_and_forth": self.back_check, "loop": self.loop_check,
                        "start": self.start_combo, "width": self.width_spin, "height": self.height_spin,
                        "fps": self.fps_spin,
                        "centered": self.centered_check, "photos": self.photos_check}
        self._restore(remembered or {})
        for field in self._fields.values():
            signal = (field.currentIndexChanged if isinstance(field, QComboBox)
                      else field.toggled if isinstance(field, QCheckBox) else field.valueChanged)
            signal.connect(self._refresh)
        self.photos_check.toggled.connect(self._measure_soon.start)
        self.background_combo.activated.connect(self._background_picked)
        self.buttons.rejected.connect(self.reject)
        self.buttons.accepted.connect(self.accept)
        self._refresh()
        QTimer.singleShot(0, self, self._begin)  # after the box shows: a large model takes a second

    @staticmethod
    def _combo(items):
        combo = QComboBox()
        for value, label in items:
            combo.addItem(label, value)
        return combo

    @staticmethod
    def _number(value, low, high, decimals, suffix, step):
        spin = QDoubleSpinBox()
        spin.setDecimals(decimals)
        spin.setRange(low, high)
        spin.setSingleStep(step)
        spin.setSuffix(suffix)
        spin.setValue(value)
        return spin

    @staticmethod
    def _whole(value, low, high, suffix):
        spin = QSpinBox()
        spin.setRange(low, high)
        spin.setSuffix(suffix)
        spin.setValue(value)
        return spin

    @staticmethod
    def _value(field):
        if isinstance(field, QComboBox):
            return field.currentData()
        return field.isChecked() if isinstance(field, QCheckBox) else field.value()

    def choices(self):
        return {name: self._value(field) for name, field in self._fields.items()} | {"background": self.background}

    def _restore(self, choices):
        for name, value in choices.items():
            field = self._fields.get(name)
            if isinstance(field, QComboBox):
                field.setCurrentIndex(field.findData(value))
            elif isinstance(field, QCheckBox):
                field.setChecked(value)
            elif field is not None:
                field.setValue(value)
        if "background" in choices:
            self._set_background(choices["background"])

    @property
    def background(self):
        """"#rrggbb", or None for see-through."""
        chosen = self.background_combo.currentData()
        return self._other if chosen == OTHER else chosen

    def _set_background(self, color):
        index = next((k for k, (value, _) in enumerate(BACKGROUNDS) if value == color), None)
        if index is None:
            self._other, index = color, len(BACKGROUNDS) - 1
            self.background_combo.setItemText(index, f"Other color ({color})...")
        self.background_combo.setCurrentIndex(index)

    def _background_picked(self, index):
        if self.background_combo.itemData(index) == OTHER:
            chosen = QColorDialog.getColor(QColor(self._other), self, "Background color")
            self._set_background(chosen.name() if chosen.isValid() else self._before)
        self._before = self.background
        self._refresh()

    _before = WHITE

    def settings(self):
        chosen = self.choices()
        start, size = chosen.pop("start"), (chosen.pop("width"), chosen.pop("height"))
        where = {"camera": camera_data(self.window_.viewport.camera_view())} if start == "current" else {"view": start}
        return chosen | {"size": size} | where

    def measure(self):
        """Draw a small sample, to be able to say about how large the file will be."""
        given = self.settings()
        photos = given["photos"]
        given = {name: given[name] for name in ("axis", "camera", "view") if name in given}
        try:
            self._sample = orbit_sample_bytes([m for m in self.window_.project.models if m.visible],
                                              (self.width_spin.value(), self.height_spin.value()),
                                              photo_planes=shown_photos(self.window_.project) if photos else (), **given)
        except (ValueError, OSError):
            self._sample = None  # Save will say what is wrong
        self._refresh()

    def _refresh(self, *_):
        given = self.settings()
        try:
            angles, order, durations = orbit_plan(*(given[k] for k in ("degrees", "seconds", "fps", "back_and_forth",
                                                                       "loop", "centered")))
        except ValueError as error:
            self.summary_label.setText(str(error)[:1].upper() + str(error)[1:] + ".")
            self.save_button.setEnabled(False)
            self._turns = None
            return
        self._turns = [angles[k] for k in order], np.cumsum(durations) / 1000
        text = ""
        if given["centered"]:
            text = f"{format_number(given['degrees'] / 2, 1)}\N{DEGREE SIGN} to each side, "
        text += f"{format_number(sum(durations) / 1000, 1)} seconds, {len(order)} frames"
        if self._sample is not None:
            text += f", roughly {format_bytes(estimate_orbit_bytes(self._sample, given['size'], len(order)))}"
        self.summary_label.setText(text)
        self.save_button.setEnabled(True)

    # The preview --------------------------------------------------------------------------------------------

    _turns = None  # (the angle of each frame, when each ends in seconds), or None while the answers cannot be used

    def _begin(self):
        """Start the preview, then work out the size."""
        if not self.isVisible():
            return
        self._timer.start(30)
        self._play()
        self.measure()

    def _play(self):
        """Show the frame that is due now. It keeps the real speed: a slow computer skips frames the first time
        around, and each one drawn is kept."""
        if self._turns is None or not self.isVisible():
            return
        angles, ends = self._turns
        rest = 0 if self.loop_check.isChecked() else REST
        now = (perf_counter() - self._began) % (ends[-1] + rest)
        angle = angles[min(int(np.searchsorted(ends, now, side="right")), len(angles) - 1)]
        self.preview_label.setPixmap(self._preview(angle))

    def _preview(self, angle):
        given = self.settings()
        scale = PREVIEW / max(given["size"])
        size = tuple(max(1, round(n * scale)) for n in given["size"])
        look = (size, given["axis"], given["clockwise"], given["background"], given["photos"], str(given.get("camera", given.get("view"))))
        if look != self._look:
            self._look, self._pictures = look, {}
        key = round(angle % 360, 3)
        if key not in self._pictures:
            self._pictures[key] = self._draw(size, angle, given)
        return self._pictures[key]

    def _draw(self, size, angle, given):
        project, photos = self.window_.project, given["photos"]
        if self._table is None or self._table_photos != photos:
            self._stop_table()
            self._table = Turntable([m for m in project.models if m.visible], size, shown_photos(project) if photos else ())
            self._table_photos = photos
        if self._table.size != size:
            self._table.resize(size)
        background = None if given["background"] is None else colors.parse(given["background"])
        camera = given.get("camera") or self._table.start(given["view"])
        drawn, empty = self._table.picture(camera, given["axis"], angle, given["clockwise"], background)
        pixels = np.array(drawn)
        if background is None:  # a checkerboard, the usual sign for see-through
            rows, columns = np.indices(empty.shape) // 8
            pixels[empty] = np.where((rows + columns) % 2, 205, 245)[empty][:, None]
        height, width = empty.shape
        return QPixmap.fromImage(QImage(pixels.tobytes(), width, height, 3 * width, QImage.Format_RGB888).copy())

    def _stop_table(self):
        if self._table is not None:
            self._table.close()
            self._table = None

    def _stop(self, *_):
        self._timer.stop()
        self._measure_soon.stop()
        self._stop_table()


def save_orbit(window, path, given):
    """Write the GIF with a progress box. False when the person pressed Cancel."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QProgressDialog

    from meshmaster.render import Stopped, render_orbit

    box = QProgressDialog("Drawing the turning picture.", "Cancel", 0, 0, window)
    box.setWindowTitle("Save turning picture")
    box.setWindowModality(Qt.WindowModal)
    box.setMinimumDuration(0)

    def progress(done, total):
        box.setMaximum(total + 1)  # one more for writing the file, or the box would close too soon
        box.setValue(done)
        QApplication.processEvents()
        return not box.wasCanceled()

    background, photos = given["background"], shown_photos(window.project) if given["photos"] else ()
    given = {name: value for name, value in given.items() if name != "photos"}
    try:
        render_orbit([m for m in window.project.models if m.visible], path, progress=progress, photo_planes=photos,
                     **(given | {"background": None if background is None else colors.parse(background)}))
        return True
    except Stopped:
        return False
    finally:
        box.close()
        box.deleteLater()
