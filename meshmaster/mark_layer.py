"""Drawing marks over the 3D view, the way commentators draw over a replay, to show an assistant what is meant.

MarkLayer belongs to the Viewport: while it is on, a left drag draws instead of turning the view. The marks are
drawn in the view's own overlay, flat on the screen, and only while the camera is where it was when they were made.
They are not models: nothing here touches the project or its undo. See marks.py for what an assistant is given."""
import re
from pathlib import Path

import numpy as np
from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QColorDialog, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton,
                               QVBoxLayout, QWidget)
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
from vtkmodules.vtkRenderingCore import vtkActor2D, vtkCoordinate, vtkPolyDataMapper2D, vtkTextActor

from meshmaster import marks, settings, theme

LARGEST_PICTURE = 1200  # pixels on the longer side of a picture for the assistant: enough to see, cheap to send
SENT_OPACITY = 0.5  # marks the assistant already has are drawn faintly
NEAR_MISS_PIXELS = (6, 12, 18)  # an arrow that stops just short of a model still points at it


def _rgb(color):
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))


def ink_icon(color):
    pixmap = QPixmap(14, 14)
    pixmap.fill(QColor(color))
    return QIcon(pixmap)


def fill_color_menu(menu, chosen, current=""):
    """Put the inks in a menu, and Other for any color at all. chosen(color) is called with the one picked."""
    for name, color in theme.MARK_COLORS:
        action = menu.addAction(ink_icon(color), name)
        action.setCheckable(True)
        action.setChecked(color == current)
        action.triggered.connect(lambda checked=False, c=color: chosen(c))

    def other():
        color = QColorDialog.getColor(QColor(current or theme.current.mark), menu.parentWidget(), "Pick a color")
        if color.isValid():
            chosen(color.name())

    menu.addSeparator()
    menu.addAction("Other…", other)
    return menu


class _NoteBox(QLineEdit):
    """The box beside a new mark for a short note. Enter keeps it; Esc leaves the mark without one."""

    finished = Signal(bool)  # whether to keep what was typed
    undo_mark = Signal()

    def event(self, event):
        if event.type() == QEvent.ShortcutOverride and event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape):
            event.accept()  # ahead of the window's Enter (apply the tool) and Esc (back to Select)
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.finished.emit(True)
        elif event.key() == Qt.Key_Escape:
            self.finished.emit(False)
        elif event.key() == Qt.Key_Z and event.modifiers() & Qt.ControlModifier and not self.text():
            self.undo_mark.emit()
        else:
            super().keyPressEvent(event)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        if self.isVisible():
            self.finished.emit(True)


class MarkBar(QWidget):
    """The Mark up button in the corner of the view and, while it is on, the pens and what to do with the marks."""

    TOOLS = (("pen", "Pen", "Draw freely. A loop means what is inside it."),
             ("circle", "Circle", "Drag across a part to circle it."),
             ("arrow", "Arrow", "Drag from where the arrow starts to what it points at."))

    def __init__(self, layer, parent):
        super().__init__(parent)
        self.photo_note = QLabel("The photo in this view will be in the picture the assistant gets.")
        self.photo_note.setStyleSheet(theme.mode_hint_style())
        self.up_button = self._button("Mark up", "Draw on the view to show the assistant what you mean "
                                                 "for. Marks are not part of the model. "
                                                 "Tools > Mark up hides this button (Ctrl+Shift+M).", True)
        self.tool_buttons = {}
        group = QButtonGroup(self)
        for name, text, tip in self.TOOLS:
            button = self.tool_buttons[name] = self._button(text, tip, True)
            group.addButton(button)
            button.clicked.connect(lambda checked=False, n=name: layer.set_tool(n))
        self.color_button = self._button("Color", "The color of the marks you draw from now on. To change one you "
                                                  "drew already, right-click it in the project list.")
        self.color_menu = QMenu(self.color_button)
        self.color_menu.aboutToShow.connect(lambda: (self.color_menu.clear(), fill_color_menu(
            self.color_menu, layer.set_ink, layer.ink)))
        fill_color_menu(self.color_menu, layer.set_ink, layer.ink)
        self.color_button.setMenu(self.color_menu)
        self.undo_button = self._button("Undo mark", "Take back the last mark (Ctrl+Z while marking up).")
        self.clear_button = self._button("Clear marks", "Take away every mark, in every view.")
        self.show_button = self._button("Show marks", "Go back to the view the marks were drawn in. "
                                                      "Press again for the next one.")
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(4)
        column.addWidget(self.photo_note, alignment=Qt.AlignRight)
        # Two rows, so the bar fits a view that is narrow because the side panels are open.
        for buttons in ((*self.tool_buttons.values(), self.color_button),
                        (self.show_button, self.undo_button, self.clear_button, self.up_button)):
            row = QHBoxLayout()
            row.setSpacing(2)
            row.addStretch(1)
            for button in buttons:
                row.addWidget(button)
            column.addLayout(row)
        self.up_button.clicked.connect(lambda checked=False: layer.set_on(checked))
        self.undo_button.clicked.connect(lambda checked=False: layer.undo_last())
        self.clear_button.clicked.connect(lambda checked=False: layer.clear())
        self.show_button.clicked.connect(lambda checked=False: layer.show_next())

    @staticmethod
    def _button(text, tip, checkable=False):
        button = QPushButton(text)
        button.setToolTip(tip)
        button.setCheckable(checkable)
        button.setFocusPolicy(Qt.NoFocus)  # keys stay with the view
        return button

    def update_from(self, layer):
        self.up_button.setChecked(layer.on)
        for name, button in self.tool_buttons.items():
            button.setVisible(layer.on)
            button.setChecked(name == layer.tool)
        self.color_button.setVisible(layer.on)
        self.color_button.setIcon(ink_icon(layer.ink))
        self.undo_button.setVisible(layer.on and bool(layer.marks))
        self.clear_button.setVisible(bool(layer.marks))
        self.show_button.setVisible(any(not layer.is_shown(m) for m in layer.visible()))
        self.photo_note.setVisible(layer.on and layer.photo_shown())
        self.setVisible(layer.enabled and layer.available)
        self.fit_parent()

    def fit_parent(self):
        parent = self.parentWidget()
        self.layout().activate()
        self.adjustSize()
        self.move(max(0, parent.width() - self.width() - 8), max(0, parent.height() - self.height() - 8))


class MarkLayer(QObject):
    """The marks on a Viewport."""

    changed = Signal()  # the marks, the tool, whether marking up is on, or which marks are in view
    _view_changed = Signal()

    def __init__(self, viewport):
        super().__init__(viewport)
        self.viewport = viewport
        self.marks = []
        self.selected = []  # the marks chosen in the project list
        self.enabled = settings.get().mark_up  # Tools > Mark up: without it there is no button and nothing drawn
        self.on = False
        self.tool = "circle"
        self.available = False  # there is something in the view to mark
        self._drawing = None  # the mark being dragged out
        self._noting = None  # the mark the note box is for
        self._actors = []  # (mark, actor) in the overlay
        self._shown = ()
        self.note_box = _NoteBox(viewport)
        self.note_box.setPlaceholderText("Add a note, or just carry on")
        self.note_box.setFixedWidth(210)
        self.note_box.hide()
        self.note_box.finished.connect(self._end_note)
        self.note_box.undo_mark.connect(self.undo_last)
        self.bar = MarkBar(self, viewport)
        self._view_changed.connect(self._after_view_change, Qt.QueuedConnection)
        # Every way of moving the camera ends in a drawing, so this is where marks of another view are hidden.
        viewport.renderer.AddObserver("StartEvent", self._before_drawing)
        self.changed.connect(lambda: self.bar.update_from(self))
        self.bar.update_from(self)

    # ---- on, off and the tools ---------------------------------------------------------

    def set_available(self, available):
        if available != self.available:
            self.available = available
            if not available:
                self.set_on(False)
            self.changed.emit()

    def set_enabled(self, enabled):
        """Show the Mark up button and the marks, or put them all away. Marks put away are kept, and not sent."""
        if enabled != self.enabled:
            if not enabled:
                self.set_on(False)
                self.selected = []
            self.enabled = enabled
            self.redraw()
            self.changed.emit()

    @property
    def ink(self):
        """The color new marks are drawn in."""
        color = settings.get().mark_color
        return color if re.fullmatch("#[0-9a-fA-F]{6}", color) else theme.current.mark

    def set_ink(self, color):
        settings.update(mark_color=color)
        self.changed.emit()

    def set_on(self, on):
        on = bool(on) and self.available and self.enabled
        if on == self.on:
            self.bar.update_from(self)  # a button pressed for nothing springs back
            return
        self.on = on
        self._drawing = None
        self._end_note(True)
        if on:
            self.viewport.setCursor(Qt.CrossCursor)
            self.viewport.setFocus()
        else:
            self.viewport.unsetCursor()
        self.redraw()
        self.changed.emit()

    def set_tool(self, tool):
        if tool not in marks.KINDS:
            raise ValueError(f"unknown mark {tool!r}")
        self.tool = tool
        self.changed.emit()

    # ---- the mouse and the keys (called by the Viewport) -----------------------------------

    def _place(self, x, y):
        width, height = self.viewport.width(), max(self.viewport.height(), 1)
        return (x - width / 2) / height, (y - height / 2) / height

    def press(self, x, y):
        self._end_note(True)
        self._drawing = marks.Mark(self.tool, [self._place(x, y)], self.viewport.camera_view(), color=self.ink)

    def drag(self, x, y):
        if self._drawing is None:
            return
        place = self._place(x, y)
        if self.tool == "pen":
            self._drawing.points.append(place)
        else:
            self._drawing.points[1:] = [place]
        self.redraw()

    def release(self, x, y):
        self.drag(x, y)
        mark, self._drawing = self._drawing, None
        if mark is None or not mark.big_enough:
            self.redraw()
            return
        mark.number = max((m.number for m in self.marks), default=0) + 1
        self.marks.append(mark)
        self.redraw()
        self.changed.emit()
        self._ask_note(mark)

    @property
    def dragging(self):
        return self._drawing is not None

    def takes_key(self, event):
        """Whether a key pressed in the view is for the marks while marking up."""
        undo = event.key() == Qt.Key_Z and event.modifiers() == Qt.ControlModifier
        return self.on and (undo or event.key() in (Qt.Key_Escape, Qt.Key_Delete, Qt.Key_Backspace))

    def key(self, event):
        if event.key() != Qt.Key_Escape:
            if self.selected and event.key() != Qt.Key_Z:
                self.remove(self.selected)
            else:
                self.undo_last()
        elif self._drawing is not None:
            self._drawing = None
            self.redraw()
        else:
            self.set_on(False)

    # ---- notes ---------------------------------------------------------------------------

    def _ask_note(self, mark):
        self._noting = mark
        x, y = marks.to_pixels([marks.label_at(mark)], self.viewport.width(), self.viewport.height())[0]
        self.note_box.clear()
        self.note_box.adjustSize()
        self.note_box.move(int(min(max(4, x + 8), self.viewport.width() - self.note_box.width() - 4)),
                           int(min(max(4, y + 6), self.viewport.height() - self.note_box.height() - 4)))
        self.note_box.show()
        self.note_box.raise_()
        self.note_box.setFocus()

    def _end_note(self, keep):
        mark, self._noting = self._noting, None
        if mark is None:
            return
        text = " ".join(self.note_box.text().split())
        typing = self.note_box.hasFocus()  # not when it ends because the person clicked somewhere else
        self.note_box.hide()
        if self.on and typing:
            self.viewport.setFocus()
        if keep and text:
            mark.note = text
            self.redraw()
            self.changed.emit()

    def finish_note(self):
        """Keep a note that is still being typed."""
        self._end_note(True)

    # ---- the marks -----------------------------------------------------------------------

    def undo_last(self):
        self._end_note(False)
        if self.marks:
            self.remove(self.marks[-1:])

    def clear(self):
        self._end_note(False)
        self._drawing = None
        self.remove(self.marks)

    def remove(self, some):
        """Delete marks. The others keep their numbers."""
        gone = list(some)
        if self._noting in gone:
            self._end_note(False)
        if gone:
            self.marks = [mark for mark in self.marks if mark not in gone]
            self.selected = [mark for mark in self.selected if mark not in gone]
            self.redraw()
            self.changed.emit()

    def select(self, some):
        """Choose marks (from the project list): they are drawn thicker."""
        some = list(some)
        if some != self.selected:
            self.selected = some
            self.redraw()
            self.changed.emit()

    def set_note(self, mark, text):
        """Change a mark's note. A mark that was sent goes again with the next request, as it says something new."""
        text = " ".join(text.split())
        if text != mark.note:
            mark.note, mark.sent = text, False
            self.redraw()
            self.changed.emit()

    def set_color(self, some, color):
        for mark in some:
            mark.color = color
        self.redraw()
        self.changed.emit()

    def set_hidden(self, some, hidden):
        for mark in some:
            mark.hidden = hidden
        self.redraw()
        self.changed.emit()

    def visible(self):
        """The marks that are drawn, in this view or in others."""
        return [mark for mark in self.marks if not mark.hidden] if self.enabled else []

    def unsent(self):
        return [mark for mark in self.visible() if not mark.sent]

    def set_sent(self, some, sent=True):
        for mark in some:
            mark.sent = sent
        self.redraw()
        self.changed.emit()

    def is_shown(self, mark):
        return marks.same_view(mark.view, self.viewport.camera_view())

    def show_next(self):
        """Go to the view of the marks; with marks in several views, the one after the view shown now."""
        views = [view for view, _ in marks.by_view(self.visible())]
        if views:
            now = self.viewport.camera_view()
            at = next((i for i, view in enumerate(views) if marks.same_view(view, now)), -1)
            self.viewport.apply_camera_view(views[(at + 1) % len(views)])
            self.redraw()
            self.changed.emit()

    def show(self, mark):
        """Go to the view a mark was drawn in."""
        if not self.is_shown(mark):
            self.viewport.apply_camera_view(mark.view)
            self.redraw()
            self.changed.emit()

    def photo_shown(self):
        return any(plane.photo is not None for plane in self.viewport.shown_planes())

    # ---- drawing ---------------------------------------------------------------------------

    def _before_drawing(self, *_):
        now = self.viewport.camera_view()
        shown = tuple(marks.same_view(mark.view, now) for mark, _ in self._actors)
        if shown != self._shown:
            self._shown = shown
            for (_, actor), visible in zip(self._actors, shown):
                actor.SetVisibility(visible)
            self._view_changed.emit()

    def _after_view_change(self):
        if self._noting is not None and not self.is_shown(self._noting):
            self._end_note(True)
        self.changed.emit()

    def redraw(self):
        """Draw the marks afresh."""
        overlay = self.viewport.overlay
        for _, actor in self._actors:
            overlay.RemoveActor(actor)
        self._actors = []
        scale = self.viewport.devicePixelRatioF()
        width, height = max(self.viewport.width(), 1), max(self.viewport.height(), 1)
        drawn = [(m.number, m) for m in self.visible()] + ([(None, self._drawing)] if self._drawing is not None else [])
        for number, mark in drawn:
            color = mark.color or theme.current.mark
            wider = 2 if mark in self.selected else 0
            opacity = SENT_OPACITY if mark.sent else 1.0
            if len(mark.points) > 1:
                lines = [marks.to_pixels(line, width, height) / (width, height) for line in marks.strokes(mark)]
                for ink, thick in ((theme.current.mark_edge, 5 + wider), (color, 3 + wider)):
                    self._actors.append((mark, self._line(lines, ink, thick * scale, opacity)))
            if number is not None:
                x, y = marks.to_pixels([marks.label_at(mark)], width, height)[0] / (width, height)
                self._actors.append((mark, self._words(marks.label(number, mark), x, y, color, scale, opacity)))
        for _, actor in self._actors:
            overlay.AddActor(actor)
        self._shown = None  # which of them show is worked out as the view is drawn
        self.viewport.render()

    @staticmethod
    def _line(lines, color, width, opacity):
        points, cells = vtkPoints(), vtkCellArray()
        for line in lines:
            cells.InsertNextCell(len(line))
            for x, y in line:
                cells.InsertCellPoint(points.InsertNextPoint(x, 1 - y, 0))
        data = vtkPolyData()
        data.SetPoints(points)
        data.SetLines(cells)
        place = vtkCoordinate()
        place.SetCoordinateSystemToNormalizedViewport()
        mapper = vtkPolyDataMapper2D()
        mapper.SetInputData(data)
        mapper.SetTransformCoordinate(place)
        actor = vtkActor2D()
        actor.SetMapper(mapper)
        actor.GetProperty().SetColor(*_rgb(color))
        actor.GetProperty().SetLineWidth(width)
        actor.GetProperty().SetOpacity(opacity)
        actor.PickableOff()
        return actor

    @staticmethod
    def _words(text, x, y, color, scale, opacity):
        actor = vtkTextActor()
        actor.SetInput(text)
        actor.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
        actor.SetPosition(min(x + 0.008, 0.97), min(max(1 - y, 0.02), 0.95))
        words = actor.GetTextProperty()
        words.SetFontSize(round(15 * scale))
        words.BoldOn()
        words.SetColor(*_rgb(color))
        words.SetOpacity(opacity)
        words.SetBackgroundColor(1, 1, 1)
        words.SetBackgroundOpacity(0.8 * opacity)
        actor.PickableOff()
        return actor

    # ---- for the assistant -------------------------------------------------------------------

    def _hits(self, u, v):
        x, y = marks.to_pixels([(u, v)], self.viewport.width(), self.viewport.height())[0]
        return [(model.name, point) for model, point in self.viewport.models_under(x, y)]

    def _covered(self, mark):
        """(the models under a mark, whether it only comes close to them)."""
        found = marks.covered(mark, self._hits)
        if found or mark.kind != "arrow":
            return found, False
        u, v = mark.points[-1]
        for gap in NEAR_MISS_PIXELS:
            for turn in np.linspace(0, 2 * np.pi, 12, endpoint=False):
                step = gap / max(self.viewport.height(), 1) * np.array([np.cos(turn), np.sin(turn)])
                aside = marks.Mark("arrow", [mark.points[0], (u + step[0], v + step[1])])
                found = marks.covered(aside, self._hits)
                if found:
                    return found, True
        return [], False

    def _photos(self, mark):
        u, v = marks.samples(mark)[0]
        x, y = marks.to_pixels([(u, v)], self.viewport.width(), self.viewport.height())[0]
        found = []
        for plane in self.viewport.shown_planes():
            point = self.viewport.photo_point_at(x, y, plane) if plane.photo is not None else None
            if point is not None:
                found.append({"plane": plane.name, "point": marks._rounded(point)})
        return found

    def report(self, folder, project, some=None, prefix="marks"):
        """Write the pictures (each view with its marks and without) into folder, and give what an assistant needs
        to know about the marks, as plain data. some: only these marks (default: all but hidden ones). The view is put back."""
        from meshmaster.render import camera_data

        self.finish_note()
        chosen = self.visible() if some is None else some
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        before = self.viewport.camera_view()
        views = []
        try:
            for index, (view, together) in enumerate(marks.by_view(chosen), 1):
                if not marks.same_view(view, self.viewport.camera_view()):
                    self.viewport.apply_camera_view(view)
                plain = self._picture(project)
                numbered = [(mark.number, mark) for mark in together]
                files = {"marked": folder / f"{prefix}-view{index}-marked.png",
                         "plain": folder / f"{prefix}-view{index}-plain.png"}
                marks.draw_on(plain, numbered, theme.current.mark).save(files["marked"])
                plain.save(files["plain"])
                views.append({**{k: str(path) for k, path in files.items()}, "size": list(plain.size),
                              "camera": camera_data(view),
                              "marks": [self._data(number, mark) for number, mark in numbered]})
        finally:
            if not marks.same_view(before, self.viewport.camera_view()):
                self.viewport.apply_camera_view(before)
            self.redraw()
        return {"unit": project.unit, "views": views}

    def _data(self, number, mark):
        models, near = self._covered(mark)
        data = {"number": number, "kind": mark.kind, "note": mark.note,
                "color": self._color_name(mark), "models": models}
        if near:
            data["near"] = True  # the arrow stops just short of the model
        photos = self._photos(mark)
        if photos:
            data["photos"] = photos
        return data

    @staticmethod
    def _color_name(mark):
        color = mark.color or theme.current.mark
        return next((name.lower() for name, ink in theme.MARK_COLORS if ink == color), color)

    def _picture(self, project):
        """The view as it looks now, without marks, as a PIL image."""
        for _, actor in self._actors:
            self.viewport.overlay.RemoveActor(actor)
        self._actors, self._shown = [], ()
        picture = self.viewport.picture(project)
        picture.thumbnail((LARGEST_PICTURE, LARGEST_PICTURE))
        return picture
