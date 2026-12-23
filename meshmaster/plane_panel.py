"""The Plane tool's page: add a plane, with a photo on it or not, and change the photo on the selected plane."""
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QPushButton

from meshmaster import photos, theme
from meshmaster.operation_panels import AXIS_PLANES, PARALLEL, ShapePanel, _number
from meshmaster.photo_panel import PhotoPanel

ON_SELECTED = "The selected plane"
VIEWS = {"XY": ("top", "bottom"), "XZ": ("front", "back"), "YZ": ("right", "left")}  # which see a photo on it
PRIVACY = "The photo is saved inside the project file: anyone you send the project to gets the photo too."


class PlanePanel(ShapePanel):
    photo = None  # until the page is made

    def __init__(self, project, on_change, on_plane_added=None, parent=None):
        super().__init__(project, on_change, parent, on_plane_added=on_plane_added, kinds=["Plane"])
        self._wants_photo = False  # the Photo box, for a plane to be added
        self._adding = False  # adding another plane although one with a photo is selected
        self._kind_chosen = False  # the person chose which plane, so ticking Photo leaves it
        self._offset_typed = False  # likewise for the offset
        self._seen = None  # the plane that was selected when the page was last brought up to date
        self.plane_kind.addItem(ON_SELECTED)
        self.plane_kind.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)  # no wider than the page
        self.plane_kind.activated.connect(self._chose_kind)
        self.fields["offset"].textEdited.connect(self._typed_offset)

        self.with_photo = QCheckBox("Photo")
        self.with_photo.setToolTip("Show a picture on the plane, to work from")
        self.with_photo.clicked.connect(self._photo_clicked)
        view_row = QHBoxLayout()
        self.view_label = QLabel("Seen from")
        self.view = QComboBox()
        self.view.activated.connect(lambda _index: self.update_enabled())
        view_row.addWidget(self.view_label)
        view_row.addWidget(self.view, 1)
        self.photo = PhotoPanel(project, on_change)
        self.photo.on_edited = self._sync_button
        self.privacy = QLabel(PRIVACY)
        self.privacy.setWordWrap(True)
        self.privacy.setStyleSheet(theme.hint_style())
        self.another = QPushButton("Add another plane")
        self.another.clicked.connect(self._add_another)
        at = self.layout_.indexOf(self._hint)
        self.layout_.insertWidget(at, self.with_photo)
        self.layout_.insertLayout(at + 1, view_row)
        self.layout_.insertWidget(at + 2, self.photo)
        self.layout_.addWidget(self.privacy)
        self.layout_.addWidget(self.another, alignment=Qt.AlignLeft)
        self.update_enabled()

    # ---- what the page is for now

    def editing(self):
        """Whether the page shows the photo on the selected plane, and not a plane to add."""
        return self.photo.plane() is not None and not self._adding

    def _bare_plane(self):
        """The one selected plane without a photo, or None."""
        planes = self.project.plane_selection
        if len(planes) == 1 and not self.project.face_selection and planes[0].photo is None:
            return planes[0]
        return None

    def update_enabled(self):
        if self.photo is None:
            super().update_enabled()
            return
        planes = self.project.plane_selection
        selected = planes[0] if len(planes) == 1 else None
        newly = selected is not self._seen
        self._seen = selected  # first, as changing the choice below runs this again
        if newly:
            self._adding = False
            self.status.setText("")
        self.photo.update_enabled()
        super().update_enabled()
        bare = self._bare_plane() is not None
        itself = bare and self._wants_photo
        self.plane_kind.model().item(self.plane_kind.findText(ON_SELECTED)).setEnabled(itself)
        if itself and newly:
            self.plane_kind.setCurrentText(ON_SELECTED)
        elif not itself and self.plane_kind.currentText() == ON_SELECTED:
            self.plane_kind.setCurrentText(PARALLEL if bare else self._last_axis)
        self._show_page()

    def _show_page(self):
        editing, kind = self.editing(), self.plane_kind.currentText()
        on_axis = kind in AXIS_PLANES
        self.with_photo.setChecked(editing or self._wants_photo)
        self.with_photo.setText("Photo (untick to take it off the plane)" if editing else "Photo")
        for widget in (self.plane_label, self.plane_kind, self._hint):
            widget.setVisible(not editing)
        for widget in (self.labels["offset"], self.fields["offset"], self.offset_unit, self.size_reset):
            widget.setVisible(not editing and kind != ON_SELECTED)
        photo_to_add = self._wants_photo and not editing
        for widget in (self.view_label, self.view):
            widget.setVisible(photo_to_add and on_axis)
        if on_axis and self.view.itemData(0) != VIEWS[kind][0]:
            self.view.clear()
            for name in VIEWS[kind]:
                self.view.addItem(name.capitalize(), name)
        if photo_to_add:
            if on_axis and not self._offset_typed:
                self.fields["offset"].setText(self.photo._text(self.project.offset_behind(self.view.currentData())))
            if kind == ON_SELECTED:
                self._hint.setText("The photo goes on the selected plane, as tall as your models.")
            elif on_axis:
                self._hint.setText("The photo is centered on your models and as tall as they are."
                                   + ("" if self._offset_typed else " The offset puts it just behind them."))
        self.photo.setVisible(editing)
        self.another.setVisible(editing)
        self.privacy.setVisible(editing or self._wants_photo)
        self._sync_button()

    def _sync_button(self):
        if self.editing():
            self.button.setText("Apply")
            self.button.setEnabled(self.photo.can_apply())
        else:
            self.button.setText("Choose a photo…" if self._wants_photo else "Add plane")

    # ---- choices

    def _chose_kind(self, _index):
        self._kind_chosen = True
        self.update_enabled()

    def _typed_offset(self, _text):
        self._offset_typed = True
        self._show_page()

    def _reset_sizes(self):
        super()._reset_sizes()
        if self.photo is not None:
            self._offset_typed = False
            self._show_page()

    def _photo_clicked(self, checked):
        if self.editing():  # take the photo off; the plane stays, and Undo brings the photo back
            self._wants_photo = False
            self.project.remove_photo(self.photo.plane())
            self._on_change()
            return
        self._want_photo(checked)

    def _want_photo(self, wanted):
        self._wants_photo = wanted
        self.status.setText("")
        if not self._offset_typed:
            self.fields["offset"].setText(self._default_text("offset"))
        if wanted and self._bare_plane() is not None:
            self.update_enabled()  # first, so that the selected plane can be chosen
            self.plane_kind.setCurrentText(ON_SELECTED)
        elif not self._kind_chosen and self.plane_kind.currentText() in AXIS_PLANES:
            self.plane_kind.setCurrentText("XZ" if wanted else "XY")  # a photo is mostly worked from in front
        self.update_enabled()

    def _add_another(self):
        self._adding = True
        self.photo.leave()
        self.update_enabled()

    def start_photo(self):
        """Get ready to add a photo (Add > Photo)."""
        self._adding = self.photo.plane() is not None
        self.update_enabled()
        self._want_photo(True)

    def leave(self):
        """Another tool was chosen: forget what was typed and ticked."""
        self._adding = self._kind_chosen = False
        self.photo.leave()
        if self._offset_typed or self._wants_photo:
            self._offset_typed = False
            self._want_photo(False)
        self.update_enabled()

    # ---- adding

    def add(self):
        if self.editing():
            try:
                self.photo.apply()
            except ValueError as error:
                self._show_error(error)
                return
            self.status.setText("")
        elif self._wants_photo:
            self.choose()
        else:
            super().add()

    def choose(self):
        """Ask for a picture and add it."""
        endings = " ".join(f"*{suffix}" for suffix in photos.SUFFIXES)
        path, _ = QFileDialog.getOpenFileName(self, "Choose a photo", "", f"Pictures ({endings})")
        if path:
            self.add_photo(path)

    def add_photo(self, path):
        kind = self.plane_kind.currentText()
        try:
            if kind in AXIS_PLANES:
                offset = _number(self.fields["offset"]) if self._offset_typed else None
                self.project.add_photo(path, view=self.view.currentData(), offset=offset)
            elif kind == ON_SELECTED:
                self.project.add_photo(path, view=_view_of(self._bare_plane().normal), plane=self._bare_plane())
            else:
                self._add_photo_parallel(path, _number(self.fields["offset"]))
        except (OSError, ValueError) as error:
            self._show_error(error)
            return
        self.status.setText("")
        self._wants_photo = self._offset_typed = self._adding = False
        self._on_plane_added()

    def _add_photo_parallel(self, path, offset):
        faces = len(self.project.face_selection)
        if faces + len(self.project.plane_selection) != 1:
            raise ValueError("Select just one face or one plane.")
        with self.project.one_undo_step():
            if faces:
                plane = self.project.add_plane_on_face(offset=offset)
                view = _view_of(plane.normal, facing=True)  # read from outside the model
            else:
                plane = self.project.add_plane_parallel(offset=offset)
                view = _view_of(plane.normal)
            self.project.add_photo(path, view=view, plane=plane)


def _view_of(normal, facing=False):
    """The view that sees a plane best: right, front or top, or with `facing` the one on the normal's side."""
    index = int(np.argmax(np.abs(normal)))
    if facing:
        return next(name for name, (toward, _up) in photos.VIEWS.items() if toward[index] * normal[index] > 0)
    return ("right", "front", "top")[index]
