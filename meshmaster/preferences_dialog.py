"""The Preferences window: edits the Settings and saves them all at once."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout,
                               QListWidget, QPushButton, QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

from meshmaster import settings
from meshmaster.status import UNIT_NAMES

THEME_NAMES = (("light", "Light"), ("dark", "Dark"), ("system", "Match system"))


def _combo(pairs):
    box = QComboBox()
    for value, label in pairs:
        box.addItem(label, value)
    return box


def _decimal(low, high, decimals, suffix=""):
    box = QDoubleSpinBox()
    box.setRange(low, high)
    box.setDecimals(decimals)
    box.setSuffix(suffix)
    return box


def _spin(low, high, suffix="", step=1):
    box = QSpinBox()
    box.setRange(low, high)
    box.setSingleStep(step)
    box.setSuffix(suffix)
    return box


class PreferencesDialog(QDialog):
    saved = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Preferences")
        units = [(u, UNIT_NAMES[u]) for u in settings.UNITS]

        self.theme_combo = _combo(THEME_NAMES)
        self.length_decimals_spin = _spin(0, 6)
        self.angle_decimals_spin = _spin(0, 6)
        self.default_unit_combo = _combo(units)
        self.import_unit_combo = _combo([("ask", "Ask each time")] + units)
        self.export_format_combo = _combo([("binary", "STL, binary"), ("text", "STL, text")])
        self.export_unit_combo = _combo([("project", "The project's unit")] + units)
        self.size_warning_spin = _spin(0, 100_000, " MB")
        self.boolean_warning_spin = _spin(0, 100_000_000, " triangles", 10_000)
        self.turn_spin = QDoubleSpinBox()
        self.turn_spin.setRange(0.1, 90.0)
        self.turn_spin.setDecimals(1)
        self.turn_spin.setSuffix("°")
        self.pan_spin = _spin(1, 1000, " pixels")
        self.zoom_spin = _spin(1, 99, " %")
        self.single_triangle_check = QCheckBox("Pick single triangles, not whole flat faces")
        self.single_triangle_above_spin = _spin(0, 100_000_000, " triangles", 100_000)
        self.segments_spin = _spin(3, 256)
        self.snap_move_spin = _decimal(0.001, 10_000, 3, " (project unit)")
        self.snap_degrees_spin = _decimal(0.1, 180, 1, "°")
        self.snap_scale_spin = _decimal(0.01, 10, 2, "×")

        pages = [
            ("General", [("Theme", self.theme_combo), ("Decimals for lengths", self.length_decimals_spin),
                         ("Decimals for angles", self.angle_decimals_spin)]),
            ("Units and files", [("Unit of a new project", self.default_unit_combo),
                                 ("Unit of imported files", self.import_unit_combo),
                                 ("Export format", self.export_format_combo),
                                 ("Export unit", self.export_unit_combo),
                                 ("Warn when a file is over", self.size_warning_spin),
                                 ("Warn before a boolean over", self.boolean_warning_spin)]),
            ("View and mouse", [("Arrow keys turn by", self.turn_spin), ("Pan step", self.pan_spin),
                                ("Zoom step", self.zoom_spin), ("", self.single_triangle_check),
                                ("Picks one triangle above", self.single_triangle_above_spin),
                                ("Ctrl-drag moves in steps of", self.snap_move_spin),
                                ("Ctrl-drag turns in steps of", self.snap_degrees_spin),
                                ("Ctrl-drag scales in steps of", self.snap_scale_spin)]),
            ("Shapes", [("Sides for round shapes", self.segments_spin)]),
        ]
        self.page_list = QListWidget()
        self.page_list.setFixedWidth(150)
        self.stack = QStackedWidget()
        for title, rows in pages:
            page = QWidget()
            form = QFormLayout(page)
            for label, widget in rows:
                form.addRow(label, widget)
            self.page_list.addItem(title)
            self.stack.addWidget(page)
        self.page_list.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.page_list.setCurrentRow(0)

        self.restore_button = QPushButton("Restore defaults")
        self.cancel_button = QPushButton("Cancel")
        self.save_button = QPushButton("Save")
        self.save_button.setDefault(True)
        self.restore_button.clicked.connect(lambda checked=False: self.show_settings(settings.Settings()))
        self.cancel_button.clicked.connect(self.reject)
        self.save_button.clicked.connect(lambda checked=False: self.save())
        buttons = QHBoxLayout()
        buttons.addWidget(self.restore_button)
        buttons.addStretch(1)
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.save_button)
        body = QHBoxLayout()
        body.addWidget(self.page_list)
        body.addWidget(self.stack, 1)
        outer = QVBoxLayout(self)
        outer.addLayout(body, 1)
        outer.addLayout(buttons)
        self.resize(640, 380)
        self.show_settings(settings.get())

    def show_settings(self, current):
        """Put these settings on screen. Nothing is saved until Save."""
        self.theme_combo.setCurrentIndex(max(0, self.theme_combo.findData(current.theme)))
        self.length_decimals_spin.setValue(current.length_decimals)
        self.angle_decimals_spin.setValue(current.angle_decimals)
        for combo, value in ((self.default_unit_combo, current.default_unit),
                             (self.import_unit_combo, current.import_unit),
                             (self.export_format_combo, current.export_format),
                             (self.export_unit_combo, current.export_unit)):
            combo.setCurrentIndex(max(0, combo.findData(value)))
        self.size_warning_spin.setValue(current.size_warning_mb)
        self.boolean_warning_spin.setValue(current.boolean_warning_triangles)
        self.turn_spin.setValue(current.key_turn_degrees)
        self.pan_spin.setValue(current.key_pan_pixels)
        self.zoom_spin.setValue(round((1 - current.key_zoom_factor) * 100))
        self.single_triangle_check.setChecked(current.single_triangle_picking)
        self.single_triangle_above_spin.setValue(current.single_triangle_above)
        self.segments_spin.setValue(current.shape_segments)
        self.snap_move_spin.setValue(current.snap_move)
        self.snap_degrees_spin.setValue(current.snap_degrees)
        self.snap_scale_spin.setValue(current.snap_scale)

    def values(self):
        """The settings the fields show, as keyword arguments for settings.update."""
        return {
            "theme": self.theme_combo.currentData(),
            "length_decimals": self.length_decimals_spin.value(),
            "angle_decimals": self.angle_decimals_spin.value(),
            "default_unit": self.default_unit_combo.currentData(),
            "import_unit": self.import_unit_combo.currentData(),
            "export_format": self.export_format_combo.currentData(),
            "export_unit": self.export_unit_combo.currentData(),
            "size_warning_mb": self.size_warning_spin.value(),
            "boolean_warning_triangles": self.boolean_warning_spin.value(),
            "key_turn_degrees": self.turn_spin.value(),
            "key_pan_pixels": self.pan_spin.value(),
            "key_zoom_factor": round(1 - self.zoom_spin.value() / 100, 4),
            "single_triangle_picking": self.single_triangle_check.isChecked(),
            "single_triangle_above": self.single_triangle_above_spin.value(),
            "shape_segments": self.segments_spin.value(),
            "snap_move": self.snap_move_spin.value(),
            "snap_degrees": self.snap_degrees_spin.value(),
            "snap_scale": self.snap_scale_spin.value(),
        }

    def save(self):
        settings.update(**self.values())
        self.saved.emit()
        self.accept()
