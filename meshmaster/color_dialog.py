"""The Set color window: one display color and opacity for the selected models, applied when OK is pressed."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QColorDialog, QDialog, QDialogButtonBox, QFrame, QGridLayout, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QSlider, QSpinBox, QVBoxLayout)

from meshmaster import colors, theme


def _text_on(rgb):
    """A readable text color on a swatch of `rgb`: the theme's dark text on light swatches, white on dark."""
    red, green, blue = rgb
    return theme.LIGHT.text if 0.299 * red + 0.587 * green + 0.114 * blue > 140 else theme.DARK.text


class ColorDialog(QDialog):
    """Pick a color (red, green and blue as 0 to 255 or as percentages, a hex code, a preset or the system
    picker) and an opacity.

    After exec(), `changes()` says what to change: a dict with "color" ((r, g, b), or "default" for the usual model
    color) and "opacity", each present only when the person changed it. Leaving a setting alone keeps the
    models' own values, so changing only the opacity of models with different colors keeps their colors."""

    def __init__(self, models, parent=None):
        super().__init__(parent)
        count = len(models)
        self.setWindowTitle("Set color" if count == 1 else f"Set color of {count} models")
        first = models[0]
        self._default = first.color is None
        self._rgb = first.color or self._theme_rgb()
        self._color_changed = False
        self._opacity_changed = False
        mixed_colors = any(m.color != first.color for m in models)
        mixed_opacity = any(m.opacity != first.opacity for m in models)

        self.swatch = QFrame()
        self.swatch.setFixedSize(64, 40)
        self.swatch_label = QLabel()
        self.spins = []  # each channel as a whole number, 0 to 255
        self.percent_spins = []  # the same channel as a percentage, 0 to 100
        channels = QGridLayout()
        for row, name in enumerate(("Red", "Green", "Blue")):
            spin = QSpinBox()
            spin.setRange(0, 255)
            spin.valueChanged.connect(self._spins_changed)
            percent = QSpinBox()  # whole percents: easy to type, and 100% is full
            percent.setRange(0, 100)
            percent.setSuffix("%")
            percent.valueChanged.connect(lambda value, channel=row: self._percent_changed(channel, value))
            channels.addWidget(QLabel(name), row, 0)
            channels.addWidget(spin, row, 1)
            channels.addWidget(percent, row, 2)
            self.spins.append(spin)
            self.percent_spins.append(percent)
        self.hex_edit = QLineEdit()
        self.hex_edit.setMaxLength(7)
        self.hex_edit.setPlaceholderText("#rrggbb")
        self.hex_edit.editingFinished.connect(self._hex_finished)
        channels.addWidget(QLabel("Hex"), 3, 0)
        channels.addWidget(self.hex_edit, 3, 1, 1, 2)
        self.pick_button = QPushButton("More colors…")
        self.pick_button.clicked.connect(self._pick)
        self.reset_button = QPushButton("Reset to default")
        self.reset_button.setToolTip("Use the usual model color and full opacity")
        self.reset_button.clicked.connect(self.reset_to_default)

        top = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(self.swatch)
        left.addWidget(self.swatch_label)
        left.addStretch(1)
        top.addLayout(left)
        top.addLayout(channels)
        buttons_column = QVBoxLayout()
        buttons_column.addWidget(self.pick_button)
        buttons_column.addWidget(self.reset_button)
        buttons_column.addStretch(1)
        top.addLayout(buttons_column)

        self.preset_buttons = {}
        presets = QVBoxLayout()
        presets.addWidget(self._preset_box("Colors", [(name.capitalize(), name, rgb) for name, rgb in colors.BASIC], 6))

        self.opacity_slider = QSlider(Qt.Horizontal)
        self.opacity_slider.setRange(0, 100)
        self.opacity_spin = QSpinBox()
        self.opacity_spin.setRange(0, 100)
        self.opacity_spin.setSuffix("%")
        self.opacity_slider.valueChanged.connect(self._opacity_moved)
        self.opacity_spin.valueChanged.connect(self._opacity_moved)
        opacity_row = QHBoxLayout()
        opacity_row.addWidget(QLabel("Opacity"))
        opacity_row.addWidget(self.opacity_slider, 1)
        opacity_row.addWidget(self.opacity_spin)

        self.note = QLabel()
        self.note.setStyleSheet(theme.hint_style())
        self.note.setWordWrap(True)
        notes = []
        if mixed_colors:
            notes.append("The selected models have different colors; they keep them unless you pick a color.")
        if mixed_opacity:
            notes.append("They have different opacities; they keep them unless you change the opacity.")
        self.note.setText(" ".join(notes))
        self.note.setVisible(bool(notes))

        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addLayout(presets)
        layout.addLayout(opacity_row)
        layout.addWidget(self.note)
        layout.addWidget(box)

        self._show_color()
        self._set_opacity_widgets(round(first.opacity * 100))

    @staticmethod
    def _theme_rgb():
        model = theme.current.model
        return tuple(int(model[i:i + 2], 16) for i in (1, 3, 5))

    def _preset_box(self, title, presets, columns):
        group = QGroupBox(title)
        grid = QGridLayout(group)
        grid.setSpacing(3)
        for index, (label, name, rgb) in enumerate(presets):
            button = QPushButton(label)
            button.setToolTip(f"{name.capitalize()} {colors.hex_of(rgb)}")
            button.setStyleSheet(f"background: {colors.hex_of(rgb)}; color: {_text_on(rgb)}; padding: 3px 6px;")
            button.clicked.connect(lambda checked=False, c=rgb: self.set_color(c))
            grid.addWidget(button, index // columns, index % columns)
            self.preset_buttons[name] = button
        return group

    # ---- the color

    def set_color(self, rgb):
        """Choose `rgb` as the models' color."""
        self._rgb = tuple(int(v) for v in rgb)
        self._default = False
        self._color_changed = True
        self._show_color()

    def reset_to_default(self):
        """Go back to the usual model color and full opacity."""
        self._default = True
        self._rgb = self._theme_rgb()
        self._color_changed = True
        self._show_color()
        self._set_opacity_widgets(100)
        self._opacity_changed = True

    def _show_color(self):
        for spin, percent, value in zip(self.spins, self.percent_spins, self._rgb):
            for widget, shown in ((spin, value), (percent, round(value / 255 * 100))):
                widget.blockSignals(True)
                widget.setValue(shown)
                widget.blockSignals(False)
        self.hex_edit.setText(colors.hex_of(self._rgb))
        self.swatch.setStyleSheet(f"background: {colors.hex_of(self._rgb)}; "
                                  f"border: 1px solid {theme.current.muted_text}; border-radius: 3px;")
        self.swatch_label.setText("Default" if self._default else "")

    def _spins_changed(self):
        self.set_color([spin.value() for spin in self.spins])

    def _percent_changed(self, channel, value):
        """Only the channel typed in changes, so a whole percent does not round the other two."""
        rgb = list(self._rgb)
        rgb[channel] = round(value / 100 * 255)
        self.set_color(rgb)

    def _hex_finished(self):
        try:
            rgb = colors.parse(self.hex_edit.text())
        except ValueError:
            self.hex_edit.setText(colors.hex_of(self._rgb))  # not a color: back to the one chosen
            return
        if rgb != self._rgb or self._default:
            self.set_color(rgb)

    def _pick(self):
        chosen = QColorDialog.getColor(QColor(*self._rgb), self, "Pick a color")
        if chosen.isValid():
            self.set_color((chosen.red(), chosen.green(), chosen.blue()))

    # ---- the opacity

    def set_opacity(self, percent):
        self._set_opacity_widgets(percent)
        self._opacity_changed = True

    def _set_opacity_widgets(self, percent):
        for widget in (self.opacity_slider, self.opacity_spin):
            widget.blockSignals(True)
            widget.setValue(int(percent))
            widget.blockSignals(False)

    def _opacity_moved(self, value):
        self.set_opacity(value)

    # ---- what to apply

    def changes(self):
        """What OK applies: {"color": (r, g, b) or "default", "opacity": 0.0 to 1.0}, only what was changed."""
        changes = {}
        if self._color_changed:
            changes["color"] = "default" if self._default else self._rgb
        if self._opacity_changed:
            changes["opacity"] = self.opacity_spin.value() / 100
        return changes
