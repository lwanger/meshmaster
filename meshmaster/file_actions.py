"""The two boxes for files: Export (one box for every question) and Import (which unit was the file made in)."""
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QRadioButton, QVBoxLayout, QWidget,
)

from meshmaster import color_files, colors, settings
from meshmaster.project import UNIT_TO_CM
from meshmaster.status import UNIT_NAMES, UNIT_SHORT, estimate_stl_bytes

PREVIEW_FILES = 3  # file names listed before "and N more"
PREVIEW_COLORS = 6  # colors listed before "and N more"
FILE_TYPES = {"binary": "stl", "text": "stl", "3mf": "3mf", "glb": "glb"}  # export format -> the file's ending
ENDINGS = tuple(f".{t}" for t in dict.fromkeys(FILE_TYPES.values()))


def format_number(value, decimals):
    text = f"{value:.{decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def format_size(extent, unit):
    """"62 × 40 × 18 mm" for an (x, y, z) extent given in `unit`."""
    decimals = settings.get().length_decimals
    return " × ".join(format_number(float(v), decimals) for v in extent) + " " + UNIT_SHORT[unit]


def format_bytes(count):
    if count < 1e6:
        return f"{max(count / 1e3, 0.1):.1f} KB"
    return f"{count / 1e6:.1f} MB"


def _extent(vertices):
    vertices = np.asarray(vertices)
    return np.ptp(vertices, axis=0) if len(vertices) else np.zeros(3)


class ExportDialog(QDialog):
    """Everything an export needs to know, in one box. Exporting never changes the project."""

    def __init__(self, window, parent=None):
        super().__init__(parent or window)
        self.window_ = window
        self.project = window.project
        self.setWindowTitle("Export")
        current = settings.get()
        self._folder = current.last_export_folder if Path(current.last_export_folder).is_dir() else ""

        self.one_file_radio = QRadioButton("One file")
        self.each_file_radio = QRadioButton("A file for each")
        self.one_file_radio.setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.one_file_radio)
        group.addButton(self.each_file_radio)
        self.count_label = QLabel()
        self.keep_groups_check = QCheckBox("Keep each group as one file")
        self.keep_groups_check.setChecked(True)

        self.format_combo = QComboBox()
        for value, label in settings.EXPORT_FORMATS:
            self.format_combo.addItem(label, value)
        self.format_combo.setCurrentIndex(max(0, self.format_combo.findData(current.export_format)))
        self.together_check = QCheckBox("Keep the parts together as one object")
        self.together_check.setToolTip("Each group becomes one object, and the models in no group one more.\n"
                                       "Off: each model can be moved by itself on the print bed.")
        self.together_check.setChecked(True)

        self.unit_combo = QComboBox()
        project_unit = self.project.unit
        for unit in [project_unit] + [u for u in settings.UNITS if u != project_unit]:
            label = UNIT_NAMES[unit] + (" (the project unit)" if unit == project_unit else "")
            self.unit_combo.addItem(label, unit)
        wanted = project_unit if current.export_unit == "project" else current.export_unit
        self.unit_combo.setCurrentIndex(max(0, self.unit_combo.findData(wanted)))

        self.file_edit = QLineEdit(self._default_file_path())
        self.file_browse_button = QPushButton("Browse...")
        self.folder_edit = QLineEdit(self._folder)
        self.folder_browse_button = QPushButton("Browse...")
        self.file_row = self._row(self.file_edit, self.file_browse_button)
        self.folder_row = self._row(self.folder_edit, self.folder_browse_button)
        self.destination_label = QLabel()

        self.files_label = QLabel()
        self.colors_label = QLabel()
        self.colors_label.setTextFormat(Qt.RichText)
        self.colors_label.setWordWrap(True)
        self.reading_label = QLabel()
        self.reading_label.setWordWrap(True)

        self.buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.export_button = self.buttons.addButton("Export", QDialogButtonBox.AcceptRole)
        self.export_button.setDefault(True)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("<b>What</b>"))
        layout.addWidget(self.one_file_radio)
        layout.addWidget(self.each_file_radio)
        layout.addWidget(self.count_label)
        layout.addWidget(self.keep_groups_check)
        self.form = form = QFormLayout()
        form.addRow("Format", self.format_combo)
        form.addRow("", self.together_check)
        form.addRow("Write sizes in", self.unit_combo)
        form.addRow(self.destination_label, self.file_row)
        form.addRow("", self.folder_row)
        layout.addLayout(form)
        layout.addWidget(QLabel("<b>Preview</b>"))
        layout.addWidget(self.files_label)
        layout.addWidget(self.colors_label)
        layout.addWidget(self.reading_label)
        layout.addWidget(self.buttons)

        self.one_file_radio.toggled.connect(self._refresh)
        self.keep_groups_check.toggled.connect(self._refresh)
        self.format_combo.currentIndexChanged.connect(self._format_changed)
        self.unit_combo.currentIndexChanged.connect(self._refresh)
        self.file_edit.textChanged.connect(self._refresh)
        self.folder_edit.textChanged.connect(self._refresh)
        self.file_browse_button.clicked.connect(lambda c=False: self.browse_for_file())
        self.folder_browse_button.clicked.connect(lambda c=False: self.browse_for_folder())
        self.buttons.rejected.connect(self.reject)
        self.buttons.accepted.connect(self.accept)
        self._refresh()

    @staticmethod
    def _row(edit, button):
        row = QWidget()
        box = QHBoxLayout(row)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(edit, 1)
        box.addWidget(button)
        return row

    # What is chosen -------------------------------------------------------------------------------------

    @property
    def each(self):
        return self.each_file_radio.isChecked()

    @property
    def binary(self):
        return self.format_combo.currentData() != "text"

    @property
    def file_type(self):
        """"stl", "3mf" or "glb"."""
        return FILE_TYPES[self.format_combo.currentData()]

    @property
    def together(self):
        return self.together_check.isChecked()

    def _with_ending(self, name):
        """The name with the chosen format's ending, in place of another format's."""
        ending = "." + self.file_type
        if name.lower().endswith(ending):
            return name
        if name.lower().endswith(ENDINGS):
            name = name[:-4]
        return name + ending

    @property
    def unit(self):
        return self.unit_combo.currentData()

    @property
    def keep_groups(self):
        return self.keep_groups_check.isChecked()

    def _items(self):
        """(file name without its ending, models) for what would be written; one item when exporting one file."""
        if self.each:
            return self.project.export_files(self.keep_groups)
        models = list(self.project.selection)
        return [(self._default_stem(), models)] if models else []

    def _default_stem(self):
        files = self.project.export_files(self.keep_groups)
        if not files:
            return "export"
        if len(files) == 1:
            return files[0][0]
        return f"{files[0][0]} and {len(files) - 1} more"

    def _default_file_path(self):
        return str(Path(self._folder or Path.home()) / f"{self._default_stem()}.{self.file_type}")

    def counts_text(self):
        selection = list(self.project.selection)
        if not self.keep_groups:
            return f"{len(selection)} selected"
        files = self.project.export_files(True)
        whole = [g.name for g in self.project.groups
                 if g.members and all(any(m is s for s in selection) for m in g.members)]
        text = f"{len(files)} selected"
        if len(whole) == 1:
            text += f" ({whole[0]} counts as one)"
        elif whole:
            text += f" ({', '.join(whole)} count as one each)"
        return text

    def file_count(self):
        return len(self._items())

    def destination(self):
        """The file path (One file) or the folder (A file for each) as typed."""
        return (self.folder_edit if self.each else self.file_edit).text().strip()

    def file_names(self):
        """The names that will be written, in order."""
        if self.each:
            return [f"{stem}.{self.file_type}" for stem, _ in self._items()]
        name = Path(self.file_edit.text().strip()).name or self._default_stem()
        return [self._with_ending(name)]

    def colors_text(self):
        """The colors of the selected models, as rich text: a swatch and a name for each."""
        names = {rgb: name for name, rgb in colors.BASIC}
        found = {}  # what to say -> its color
        for model in self.project.selection:
            rgb = color_files.color_of(model)
            found.setdefault(names.get(rgb, colors.hex_of(rgb)) if model.color else "light gray (no color set)", rgb)
        shown = [f'<span style="background-color: {colors.hex_of(rgb)};">&nbsp;&nbsp;&nbsp;&nbsp;</span>&nbsp;'
                 + name.replace(" ", "&nbsp;") for name, rgb in list(found.items())[:PREVIEW_COLORS]]
        if len(found) > PREVIEW_COLORS:
            shown.append(f"and {len(found) - PREVIEW_COLORS} more")
        return f"{len(found)} color{'' if len(found) == 1 else 's'}: " + "&nbsp; ".join(shown)

    def _color_count(self):
        """How many colors the selected models have been given."""
        return len({tuple(m.color) for m in self.project.selection if m.color})

    def _format_changed(self):
        if self.file_edit.text().strip():
            self.file_edit.setText(self._with_ending(self.file_edit.text().strip()))
        self._refresh()

    def _refresh(self):
        each, stl = self.each, self.file_type == "stl"
        self.form.setRowVisible(self.together_check, self.file_type == "3mf")
        self.form.setRowVisible(self.unit_combo, stl)
        self.keep_groups_check.setEnabled(each)
        self.file_row.setVisible(not each)
        self.folder_row.setVisible(each)
        self.destination_label.setText("Folder" if each else "File")
        self.count_label.setText(self.counts_text())
        items = self._items()
        count = len(items)
        self.export_button.setText(f"Export {count} file" + ("" if count == 1 else "s"))
        self.export_button.setEnabled(count > 0 and bool(self.destination()))
        names = self.file_names()
        lines = []
        for name, (_, models) in list(zip(names, items))[:PREVIEW_FILES]:
            triangles = sum(len(m.mesh.triangles) for m in models)
            size = f"   about {format_bytes(estimate_stl_bytes(triangles, self.binary))}" if stl else ""
            lines.append(name + size)
        if len(items) > PREVIEW_FILES:
            lines.append(f"and {len(items) - PREVIEW_FILES} more")
        self.files_label.setText("\n".join(lines))
        given = self._color_count()
        if stl:
            self.colors_label.setText("STL has no color. Choose 3MF to keep the "
                                      + ("color." if given == 1 else f"{given} colors."))
        else:
            self.colors_label.setText(self.colors_text())
        self.colors_label.setVisible(bool(items) and (not stl or given > 0))
        if not items:
            self.reading_label.setText("")
        elif self.file_type == "glb":
            self.reading_label.setText("See-through models stay see-through. Not meant for printing.")
        else:
            vertices = np.vstack([m.mesh.vertices for m in items[0][1]])
            extent = _extent(vertices) * UNIT_TO_CM[self.project.unit] / UNIT_TO_CM["millimeter" if self.file_type == "3mf" else self.unit]
            size = format_size(extent, "millimeter")
            self.reading_label.setText(f"{names[0]} opens at {size}. A 3MF file says its own unit."
                                       if self.file_type == "3mf" else
                                       f"Another program that reads millimeters will see {names[0]} as "
                                       f"{size}.")

    # Browsing -------------------------------------------------------------------------------------------

    def browse_for_file(self):
        path, _ = QFileDialog.getSaveFileName(self, f"Export {self.file_type.upper()}", self.file_edit.text(),
                                              f"{self.file_type.upper()} files (*.{self.file_type})")
        if path:
            self.file_edit.setText(self._with_ending(path))

    def browse_for_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Export to folder", self.folder_edit.text() or self._folder)
        if folder:
            self.folder_edit.setText(folder)

    # Exporting ------------------------------------------------------------------------------------------

    def accept(self):
        destination = self.destination()
        if not destination or not self._items():
            return
        binary, unit = self.binary, self.unit
        kind = {"file_type": self.file_type, "together": self.together}
        try:
            if self.each:
                self.window_.export_each_to(destination, keep_groups=self.keep_groups, binary=binary, unit=unit,
                                            **kind)
                folder = destination
            else:
                destination = self._with_ending(destination)
                self.window_.export_selection_to(destination, binary=binary, unit=unit, **kind)
                folder = str(Path(destination).parent)
        except (ValueError, OSError) as error:
            QMessageBox.warning(self, "MeshMaster", str(error))
            return
        settings.update(export_format=self.format_combo.currentData(), export_unit=unit,
                        last_export_folder=str(Path(folder).resolve()))
        super().accept()


class ImportDialog(QDialog):
    """Asks which unit an STL file was made in, showing what its size would be in each."""

    def __init__(self, path, mesh, project_unit, other_files=0, parent=None):
        super().__init__(parent)
        self.path = path
        self.setWindowTitle(f"Import {Path(path).name}")
        extent = _extent(mesh.vertices)
        remembered = settings.get().import_unit
        chosen = remembered if remembered in settings.UNITS else "millimeter"

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("What unit was this file made in?"))
        self.unit_buttons, self.project_size_labels = {}, {}
        group = QButtonGroup(self)
        for unit in settings.UNITS:
            button = QRadioButton(f"{UNIT_NAMES[unit]}   {format_size(extent, unit)}")
            group.addButton(button)
            self.unit_buttons[unit] = button
            row = QHBoxLayout()
            row.addWidget(button)
            hint = QLabel("")
            hint.setStyleSheet("color: gray;")
            if unit != project_unit:
                in_project = extent * UNIT_TO_CM[unit] / UNIT_TO_CM[project_unit]
                hint.setText(f"({format_size(in_project, project_unit)})")
            self.project_size_labels[unit] = hint
            row.addWidget(hint)
            row.addStretch(1)
            layout.addLayout(row)
        layout.addWidget(QLabel("Most STL files are in millimeters. Pick the size that looks right."))
        self.always_check = QCheckBox()
        layout.addWidget(self.always_check)
        self.use_for_others_check = None
        if other_files > 0:
            self.use_for_others_check = QCheckBox(
                f"Use this unit for the other {other_files} file" + ("" if other_files == 1 else "s"))
            self.use_for_others_check.setChecked(True)
            layout.addWidget(self.use_for_others_check)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.import_button = self.buttons.addButton("Import", QDialogButtonBox.AcceptRole)
        self.import_button.setDefault(True)
        layout.addWidget(self.buttons)

        for unit, button in self.unit_buttons.items():
            button.toggled.connect(lambda on, u=unit: on and self._update_always_text())
        self.unit_buttons[chosen].setChecked(True)
        self._update_always_text()
        self.buttons.rejected.connect(self.reject)
        self.buttons.accepted.connect(self.accept)

    def selected_unit(self):
        return next(u for u, b in self.unit_buttons.items() if b.isChecked())

    @property
    def use_for_other_files(self):
        return self.use_for_others_check is not None and self.use_for_others_check.isChecked()

    def _update_always_text(self):
        self.always_check.setText(f"Always use {UNIT_NAMES[self.selected_unit()].lower()} and do not ask")

    def accept(self):
        if self.always_check.isChecked():
            settings.update(import_unit=self.selected_unit())
        super().accept()
