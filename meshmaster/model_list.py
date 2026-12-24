"""The project list: the left column of the window.

A header (the word Project, a count, and an eye for hiding or showing everything), a filter line, and one
row per group, model and plane, and per mark drawn on the view for the assistant. Rows are selected the way rows are in any list: a click selects only that
row's item, Ctrl-click adds or removes it, Shift-click takes the range from the last plain or Ctrl click.
A group row stands for its members and the Planes row for all planes.

The list only shows the project and forwards what the user does; every change goes through the Project
(its selection methods, hide and show, rename, move_to_group). `on_change` is called after each change so
the window can bring everything up to date; it should end in `refresh`."""
from PySide6.QtCore import QEvent, QMimeData, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QAction, QColor, QDrag, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from meshmaster import colors, faces, marks, theme
from meshmaster.mark_layer import fill_color_menu

ROW_MIME = "application/x-meshmaster-row"
INDENT = 18
ROW_HEIGHT = 26

KEEP = "keep"
CUT = "cut away"
WIRE = "wire"
SECTION = "section"
SENT = "sent"
OTHER_VIEW = "other view"
OPEN_EDGES = "open edges"


def eye_icon(visible, color=None):
    """An open eye when visible, an eye with a slash when hidden."""
    if color is None:
        color = QColor(theme.current.icon)
    pixmap = QPixmap(18, 18)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(QPen(color, 1.6))
    painter.setBrush(Qt.NoBrush)
    painter.drawEllipse(QRectF(2, 5, 14, 8))
    if visible:
        painter.setBrush(color)
        painter.drawEllipse(QPointF(9, 9), 2.2, 2.2)
    else:
        painter.drawLine(QPointF(3, 15), QPointF(15, 3))
    painter.end()
    return QIcon(pixmap)


def _plural(count, word):
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


class _NameEdit(QLineEdit):
    """The inline editor over a name. Enter commits, Esc cancels, and leaving the box commits."""

    finished = Signal(object)  # the new text, or None when canceled

    def __init__(self, text, parent):
        super().__init__(text, parent)
        self._done = False
        self.returnPressed.connect(lambda: self._finish(self.text()))

    def _finish(self, value):
        if not self._done:
            self._done = True
            self.finished.emit(value)

    def event(self, event):
        # Esc and Enter belong to this box while it is open, not to the window's shortcuts for them.
        if event.type() == QEvent.ShortcutOverride and event.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter):
            event.accept()
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            event.accept()
            self._finish(None)
            return
        super().keyPressEvent(event)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self._finish(self.text())


class _Row(QWidget):
    """One line: fold arrow, color square, name, small labels, eye. It draws its own highlight."""

    def __init__(self, owner, index, name, level, foldable, expanded):
        super().__init__()
        self.owner = owner
        self.index = index
        self.selected = False
        self.eye_open = True
        self.swatch_color = ""
        self.label_texts = []
        self._press_at = None
        self._editor = None
        self.setFixedHeight(ROW_HEIGHT)
        self.fold = QToolButton()
        self.fold.setAutoRaise(True)
        self.fold.setFixedWidth(INDENT)
        self.fold.setToolTip("Collapse or expand")
        self.fold.setAccessibleName(f"Expand or collapse {name}")
        if foldable:
            self.fold.setText("▾" if expanded else "▸")
            self.fold.clicked.connect(lambda checked=False: owner._fold_clicked(self.index))
        else:
            self.fold.setEnabled(False)
            self.fold.setStyleSheet("border: none;")
        self.swatch = QFrame()
        self.swatch.setFixedSize(10, 10)
        self.name = QLabel(name)
        self.name.setTextInteractionFlags(Qt.NoTextInteraction)
        self.labels = QLabel("")
        self.labels.setStyleSheet(theme.hint_style())
        self.eye = QToolButton()
        self.eye.setAutoRaise(True)
        self.eye.setToolTip("Hide or show")
        self.eye.setAccessibleName(f"Show {name}")
        self.eye.clicked.connect(lambda checked=False: owner.toggle_eye(self.index))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4 + INDENT * level, 1, 4, 1)
        layout.setSpacing(6)
        layout.addWidget(self.fold)
        layout.addWidget(self.swatch)
        layout.addWidget(self.name, 1)
        layout.addWidget(self.labels)
        layout.addWidget(self.eye)

    def set_name_style(self, bold, muted):
        font = self.name.font()
        font.setBold(bold)
        self.name.setFont(font)
        self.name.setStyleSheet(theme.hint_style().replace("font-size: 12px;", "") if muted else "")

    def set_state(self, selected, eye_open, color, label_texts):
        self.selected = selected
        self.eye_open = eye_open
        self.eye.setIcon(eye_icon(eye_open))
        if color != self.swatch_color:
            self.swatch_color = color
            self.swatch.setStyleSheet(
                f"background: {color}; border: 1px solid {theme.current.muted_text}; border-radius: 2px;")
        self.label_texts = list(label_texts)
        self.labels.setText(" · ".join(self.label_texts))
        self.labels.setVisible(bool(self.label_texts))
        self.update()

    # ---- inline rename

    def begin_edit(self):
        if self._editor is not None:
            return
        editor = _NameEdit(self.owner.text_to_edit(self.index), self)
        editor.setGeometry(self.name.geometry())
        editor.finished.connect(self._edit_finished)
        editor.show()
        editor.setFocus()
        editor.selectAll()
        self._editor = editor

    def editor(self):
        return self._editor

    def _edit_finished(self, text):
        editor, self._editor = self._editor, None
        if editor is not None:
            editor.hide()
            editor.deleteLater()
        if text is not None:
            self.owner.rename_row(self.index, text)

    # ---- painting and mouse

    def paintEvent(self, event):
        if self.selected:
            QPainter(self).fillRect(self.rect(), QColor(theme.current.list_selection))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press_at = event.position().toPoint()
            self.owner.click_row(self.index, event.modifiers())
        elif event.button() == Qt.RightButton:
            self.owner.show_context_menu(self.index, event.globalPosition().toPoint())

    def mouseReleaseEvent(self, event):
        self._press_at = None

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton and self.name.geometry().contains(event.position().toPoint()):
            self.owner.begin_rename(self.index)

    def mouseMoveEvent(self, event):
        if self._press_at is None or not (event.buttons() & Qt.LeftButton):
            return
        if (event.position().toPoint() - self._press_at).manhattanLength() < QApplication.startDragDistance():
            return
        if self.owner.kind_of_row(self.index) != "model":
            return
        self._press_at = None
        mime = QMimeData()
        mime.setData(ROW_MIME, str(self.index).encode())
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.MoveAction)


class _Body(QWidget):
    """The widget inside the scroll area: the rows, and the empty space below them. It takes drops."""

    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.setAcceptDrops(True)
        self.rows_layout = QVBoxLayout(self)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(0)
        self.rows_layout.addStretch(1)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(ROW_MIME):
            event.acceptProposedAction()

    dragMoveEvent = dragEnterEvent

    def dropEvent(self, event):
        if not event.mimeData().hasFormat(ROW_MIME):
            return
        source = int(bytes(event.mimeData().data(ROW_MIME)).decode())
        child = self.childAt(event.position().toPoint())
        while child is not None and not isinstance(child, _Row):
            child = child.parentWidget()
        self.owner.drop_row(source, child.index if child is not None else None)
        event.acceptProposedAction()


class ModelList(QWidget):
    def __init__(self, project, on_change=None):
        super().__init__()
        self.project = project
        self._on_change = on_change
        self.active_group = None  # set when a click on a group row selected exactly its members
        self._collapsed_groups = []  # kept by identity, so a rename keeps the fold
        self._planes_collapsed = False
        self._marks_collapsed = []  # the first mark of each folded set
        self.mark_layer = None  # the MarkLayer whose marks are listed, once the window has a view
        self._anchor = None  # (kind, target) of the last plain or Ctrl click
        self._entries = []  # (kind, target) per visible row: group, model, plane, planes, mark or marks
        self._rows = []
        self._keys = None
        self._base = None
        self._cut = ()
        self._closed = {}  # id(mesh) -> (mesh, is_closed), so a refresh never rechecks a mesh
        self._menu_actions = {}
        self._menu = None

        self.title = QLabel("Project")
        font = self.title.font()
        font.setBold(True)
        self.title.setFont(font)
        self.count = QLabel("")
        self.count.setStyleSheet(theme.hint_style())
        self.header_eye = QToolButton()
        self.header_eye.setAutoRaise(True)
        self.header_eye.setToolTip("Hide all or show all models and planes")
        self.header_eye.setAccessibleName("Hide or show everything")
        self.header_eye.clicked.connect(lambda checked=False: self.toggle_all_eyes())
        header = QHBoxLayout()
        header.addWidget(self.title)
        header.addWidget(self.count, 1)
        header.addWidget(self.header_eye)

        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter…")
        self.filter.setClearButtonEnabled(True)
        self.filter.setAccessibleName("Filter the list")
        self.filter.textChanged.connect(lambda text: self._show_rows())

        self._body = _Body(self)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setWidget(self._body)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 4, 0)
        layout.addLayout(header)
        layout.addWidget(self.filter)
        layout.addWidget(self._scroll, 1)

    # ---- showing the project

    def refresh(self, base=None, cut=()):
        """Bring the rows up to date. `base` and `cut` are the models a Subtract is set up to keep and cut away."""
        self._base = base
        self._cut = tuple(cut)
        self._show_rows()

    def refresh_marks(self):
        """The marks changed, or which of them are in view."""
        if self._keys is not None:
            self._show_rows()

    def reset(self):
        """Forget folds and the anchor (a different project)."""
        self._collapsed_groups = []
        self._planes_collapsed = False
        self._anchor = None
        self.active_group = None

    def _changed(self):
        if self._on_change is not None:
            self._on_change()
        else:
            self.refresh(self._base, self._cut)

    def _matches(self, name, text):
        return not text or text in name.lower()

    def _visible_entries(self):
        """(kind, target, level, expanded) for each row now shown, after the filter and the folds."""
        project = self.project
        text = self.filter.text().strip().lower()
        entries = []
        grouped = set()
        for group in project.groups:
            grouped.update(id(m) for m in group.members)
            whole = self._matches(group.name, text)
            shown = group.members if whole else [m for m in group.members if self._matches(m.name, text)]
            if not whole and not shown:
                continue
            expanded = bool(text) or not self.is_collapsed(group)
            entries.append(("group", group, 0, expanded))
            if expanded:
                entries.extend(("model", m, 1, None) for m in shown)
        for model in project.models:
            if id(model) not in grouped and self._matches(model.name, text):
                entries.append(("model", model, 0, None))
        if project.planes:
            whole = self._matches("Planes", text)
            shown = project.planes if whole else [p for p in project.planes if self._matches(p.name, text)]
            if shown:
                expanded = bool(text) or not self._planes_collapsed
                entries.append(("planes", None, 0, expanded))
                if expanded:
                    entries.extend(("plane", p, 1, None) for p in shown)
        for drawn in self._mark_sets():
            whole = self._matches(self._name_of("marks", drawn[0]), text)
            shown = drawn if whole else [m for m in drawn if self._matches(self._mark_name(m), text)]
            if shown:
                expanded = bool(text) or drawn[0] not in self._marks_collapsed
                entries.append(("marks", drawn[0], 0, expanded))
                if expanded:
                    entries.extend(("mark", m, 1, None) for m in shown)
        return entries

    def _mark_sets(self):
        """The marks as one list for each way the view was turned. A set's row has its first mark as its target."""
        layer = self.mark_layer
        return [drawn for _, drawn in layer.sheets()] if layer is not None and layer.enabled else []

    @staticmethod
    def _mark_name(mark):
        return marks.label(mark.number, mark) if mark.note else f"{mark.number}: {mark.kind}"

    def _name_of(self, kind, target):
        if kind == "mark":
            return self._mark_name(target)
        if kind == "marks":
            sets = self._mark_sets()
            return "Marks" if len(sets) == 1 else f"Marks, view {[s[0] for s in sets].index(target) + 1}"
        return "Planes" if kind == "planes" else target.name

    def _show_rows(self):
        project = self.project
        entries = self._visible_entries()
        names = [self._name_of(kind, target) for kind, target, _, _ in entries]
        keys = [(kind, id(target), name, level, expanded)
                for (kind, target, level, expanded), name in zip(entries, names)]
        self._entries = [(kind, target) for kind, target, _, _ in entries]
        if keys != self._keys:
            self._rebuild(entries, names)
            self._keys = keys
        self._prune_closed_cache()
        selected_models = {id(m) for m in project.selection}
        selected_planes = {id(p) for p in project.plane_selection}
        for row, entry in zip(self._rows, self._entries):
            row.set_state(*self._state_of(entry, selected_models, selected_planes))
        if self._anchor is not None and self._anchor_index() is None and not self.filter.text():
            self._anchor = None
        models, planes = project.models, project.planes
        text = _plural(len(models), "model")
        if planes:
            text += " · " + _plural(len(planes), "plane")
        self.count.setText(text)
        everything_hidden = bool(models or planes) and all(m.hidden for m in models) and all(p.hidden for p in planes)
        self.header_eye.setIcon(eye_icon(not everything_hidden))

    def _rebuild(self, entries, names):
        layout = self._body.rows_layout
        for row in self._rows:
            layout.removeWidget(row)
            row.hide()
            row.deleteLater()
        self._rows = []
        for index, ((kind, target, level, expanded), name) in enumerate(zip(entries, names)):
            row = _Row(self, index, name, level, foldable=kind in ("group", "planes", "marks"),
                       expanded=bool(expanded))
            row.set_name_style(bold=kind in ("group", "planes", "marks"), muted=False)
            layout.insertWidget(layout.count() - 1, row)
            self._rows.append(row)

    def _closed_known(self, model):
        entry = self._closed.get(id(model.mesh))
        if entry is None or entry[0] is not model.mesh:
            entry = (model.mesh, faces.is_closed(model.mesh))
            self._closed[id(model.mesh)] = entry
        return entry[1]

    def _prune_closed_cache(self):
        live = {id(m.mesh) for m in self.project.models}
        for key in [k for k in self._closed if k not in live]:
            del self._closed[key]

    def _model_labels(self, model):
        labels = []
        if self._base is model:
            labels.append(KEEP)
        if any(model is m for m in self._cut):
            labels.append(CUT)
        if model.wireframe:
            labels.append(WIRE)
        if not self._closed_known(model):
            labels.append(OPEN_EDGES)
        return labels

    def _model_color(self, model, selected):
        if self._base is model:
            return theme.current.kept
        if any(model is m for m in self._cut):
            return theme.current.cut
        if model.color is not None:  # its own color, selected or not (the row's highlight shows the selection)
            return colors.hex_of(model.color)
        return theme.current.selected if selected else theme.current.model

    def _state_of(self, entry, selected_models, selected_planes):
        """(selected, eye open, swatch color, small labels) for a row."""
        kind, target = entry
        t = theme.current
        if kind == "model":
            selected = id(target) in selected_models
            return (selected, not target.hidden, self._model_color(target, selected), self._model_labels(target))
        if kind == "group":
            members = target.members
            selected = bool(members) and all(id(m) in selected_models for m in members)
            labels = [WIRE] if members and all(m.wireframe for m in members) else []
            return (selected, any(not m.hidden for m in members),
                    t.selected if selected else t.model, labels)
        if kind == "plane":
            selected = id(target) in selected_planes
            labels = [SECTION] if target.section != "off" else []
            return (selected, not target.hidden, t.plane_selected if selected else t.plane, labels)
        if kind == "mark":
            return (target in self.mark_layer.selected, not target.hidden, target.color or t.mark,
                    [SENT] if target.sent else [])
        if kind == "marks":
            drawn = self._marks_of(entry)
            # Not for a single mark, so that F2 has one row to work on.
            selected = len(drawn) > 1 and all(m in self.mark_layer.selected for m in drawn)
            return (selected, any(not m.hidden for m in drawn), t.mark,
                    [] if self.mark_layer.is_shown(target) else [OTHER_VIEW])
        planes = self.project.planes
        selected = bool(planes) and all(id(p) in selected_planes for p in planes)
        return (selected, any(not p.hidden for p in planes), t.plane_selected if selected else t.plane, [])

    def _items_of(self, entry):
        """The (models, planes) a row stands for."""
        kind, target = entry
        if kind == "model":
            return [target], []
        if kind == "plane":
            return [], [target]
        if kind == "group":
            return list(target.members), []
        if kind in ("mark", "marks"):
            return [], []
        return [], list(self.project.planes)

    def _marks_of(self, entry):
        """The marks a row stands for."""
        kind, target = entry
        if kind == "marks":
            return next((list(drawn) for drawn in self._mark_sets() if drawn[0] is target), [])
        return [target] if kind == "mark" else []

    # ---- folds

    def is_collapsed(self, group):
        return any(g is group for g in self._collapsed_groups)

    def toggle_group(self, group):
        """Fold or unfold a group in the list. Only the list changes; the group and its members do not."""
        if self.is_collapsed(group):
            self._collapsed_groups = [g for g in self._collapsed_groups if g is not group]
        else:
            self._collapsed_groups.append(group)
        self._show_rows()

    def toggle_planes_collapsed(self):
        self._planes_collapsed = not self._planes_collapsed
        self._show_rows()

    def _fold_clicked(self, index):
        kind, target = self._entries[index]
        if kind == "planes":
            self.toggle_planes_collapsed()
        elif kind == "marks":
            folded = self._marks_collapsed
            self._marks_collapsed = [m for m in folded if m is not target] if target in folded else [*folded, target]
            self._show_rows()
        else:
            self.toggle_group(target)

    def fold_button(self, index):
        return self._rows[index].fold

    # ---- reading the rows (tests and the window use these)

    def row_names(self):
        return [row.name.text() for row in self._rows]

    def row_kinds(self):
        return [kind for kind, _ in self._entries]

    def kind_of_row(self, index):
        return self._entries[index][0]

    def row_selected_states(self):
        return [row.selected for row in self._rows]

    def row_eye_open_states(self):
        return [row.eye_open for row in self._rows]

    def row_eye(self, index):
        return self._rows[index].eye

    def row_labels(self, index):
        """The small text labels on a row, such as ["wire", "open edges"]."""
        return list(self._rows[index].label_texts)

    def name_left(self, index):
        """Where a row's name starts, in pixels from the row's left edge (members sit to the right of groups)."""
        row = self._rows[index]
        return row.name.mapTo(row, row.name.rect().topLeft()).x()

    def row_swatch_color(self, index):
        return self._rows[index].swatch_color

    def plane_row_names(self):
        return [row.name.text() for row, (kind, _) in zip(self._rows, self._entries) if kind == "plane"]

    def rename_editor(self):
        """The inline editor that is open, or None."""
        return next((row.editor() for row in self._rows if row.editor() is not None), None)

    def header_texts(self):
        return self.title.text(), self.count.text()

    # ---- clicking

    def _anchor_index(self):
        if self._anchor is None:
            return None
        kind, target = self._anchor
        return next((i for i, (k, t) in enumerate(self._entries) if k == kind and t is target), None)

    def click_row(self, index, modifiers=Qt.NoModifier):
        """What a mouse click on a row does: plain selects only that row's item, Ctrl adds or removes it,
        Shift selects the visible rows from the anchor to this one."""
        entry = self._entries[index]
        kind, target = entry
        project = self.project
        anchor = self._anchor_index()
        if kind in ("mark", "marks"):
            self._click_mark(index, modifiers, anchor)
            return
        if modifiers & Qt.ShiftModifier and anchor is not None:
            low, high = sorted((anchor, index))
            models, planes = [], []
            for row_entry in self._entries[low:high + 1]:
                row_models, row_planes = self._items_of(row_entry)
                models += [m for m in row_models if not any(m is x for x in models)]
                planes += [p for p in row_planes if not any(p is x for x in planes)]
            project.select([*models, *planes])
            self.active_group = None
        elif modifiers & Qt.ControlModifier:
            self._anchor = entry
            self.active_group = None
            if kind in ("model", "plane"):
                project.pick(target, add=True)
            else:
                models, planes = self._items_of(entry)
                chosen_models = list(project.selection)
                chosen_planes = list(project.plane_selection)
                whole = all(any(m is x for x in chosen_models) for m in models) and \
                    all(any(p is x for x in chosen_planes) for p in planes)
                if whole:
                    chosen_models = [m for m in chosen_models if not any(m is x for x in models)]
                    chosen_planes = [p for p in chosen_planes if not any(p is x for x in planes)]
                else:
                    chosen_models += [m for m in models if not any(m is x for x in chosen_models)]
                    chosen_planes += [p for p in planes if not any(p is x for x in chosen_planes)]
                project.select([*chosen_models, *chosen_planes])
        else:
            self._anchor = entry
            self.active_group = None
            if kind in ("model", "plane"):
                project.pick(target)
            elif kind == "group":
                project.select(target.members)
                self.active_group = target
            else:
                project.select(project.planes)
        self._changed()

    def _click_mark(self, index, modifiers, anchor):
        """Marks are chosen by themselves, never together with models, so Delete always means one or the other."""
        entry = self._entries[index]
        mine, layer = self._marks_of(entry), self.mark_layer
        if modifiers & Qt.ShiftModifier and anchor is not None and self._entries[anchor][0] == "mark":
            low, high = sorted((anchor, index))
            chosen = [target for kind, target in self._entries[low:high + 1] if kind == "mark"]
        else:
            self._anchor = entry
            chosen = mine
            if modifiers & Qt.ControlModifier:
                if all(m in layer.selected for m in mine):
                    chosen = [m for m in layer.selected if m not in mine]
                else:
                    chosen = layer.selected + [m for m in mine if m not in layer.selected]
        self.active_group = None
        self.project.select([])
        layer.select(chosen)
        self._changed()

    def toggle_eye(self, index):
        """Hide the row's item (a group: all its members; Planes: all planes), or show it if it is all hidden.
        The selection is not touched."""
        drawn = self._marks_of(self._entries[index])
        if drawn:
            self.mark_layer.set_hidden(drawn, any(not m.hidden for m in drawn))
            return
        models, planes = self._items_of(self._entries[index])
        hide = any(not m.hidden for m in models) or any(not p.hidden for p in planes)
        self.set_hidden(models, planes, hide)
        self._changed()

    def toggle_all_eyes(self):
        """Hide every model and plane, or show them all when everything is hidden."""
        models, planes = self.project.models, self.project.planes
        hide = any(not m.hidden for m in models) or any(not p.hidden for p in planes)
        self.set_hidden(models, planes, hide)
        self._changed()

    def set_hidden(self, models, planes, hide):
        for model in models:
            if hide:
                self.project.set_appearance(model, visible=False)
            else:
                self.project.set_appearance(model, visible=True)
        if planes:
            self.project.set_appearance(planes, visible=not hide)

    # ---- renaming

    def begin_rename(self, index):
        if self._entries[index][0] not in ("planes", "marks"):
            self._rows[index].begin_edit()

    def text_to_edit(self, index):
        """What the inline editor starts with: a mark's note without its number, or else the name."""
        kind, target = self._entries[index]
        return target.note if kind == "mark" else target.name

    def double_click_row(self, index):
        self.begin_rename(index)

    def rename_selected(self):
        """F2: rename in place when one row is selected (or one whole group, whose members are selected too)."""
        chosen = [i for i, row in enumerate(self._rows) if row.selected]
        if len(chosen) != 1 and self.active_group is not None:
            group_rows = [i for i in chosen if self._entries[i][1] is self.active_group]
            others_inside = all(self._entries[i][0] == "model" and
                                any(self._entries[i][1] is m for m in self.active_group.members)
                                for i in chosen if i not in group_rows)
            if group_rows and others_inside:
                chosen = group_rows
        if len(chosen) == 1:
            self.begin_rename(chosen[0])

    def rename_row(self, index, name):
        """Give the row's group, model or plane a new name. An empty name changes nothing. For a mark it is the note,
        which may be empty."""
        kind, target = self._entries[index]
        if kind == "mark":
            self.mark_layer.set_note(target, name)
            return
        try:
            if kind in ("group", "model", "plane"):
                self.project.rename(target, name)
        except ValueError:
            pass
        self._changed()

    # ---- dragging

    def drop_row(self, source, target=None):
        """A model row was dropped on another row (or on empty space when `target` is None). On a group row,
        or on a row of a grouped model, the model joins that group; on empty space or an ungrouped row it
        leaves its group."""
        kind, model = self._entries[source]
        if kind != "model":
            return
        if target is None:
            self.project.ungroup(model)
        else:
            target_kind, thing = self._entries[target]
            if target_kind == "group":
                group = thing
            elif target_kind == "model":
                group = self.project.group_of(thing)
            else:
                return
            if group is None:
                self.project.ungroup(model)
            else:
                self.project.move_to_group(model, group)
        self._changed()

    # ---- the right-click menu

    def set_menu_actions(self, actions):
        """The window's actions the menu triggers, by key: rename, duplicate, show_only, hide, wireframe,
        color, group, ungroup, export, delete; for a plane row also photo, section and flip_section."""
        self._menu_actions = dict(actions)

    MENU_ITEMS = (("rename", "Rename"), ("duplicate", "Duplicate"), ("show_only", "Show only this"),
                  ("hide", "Hide"), ("wireframe", "Show as wireframe"), ("color", "Set color…"), ("group", "Group"),
                  ("ungroup", "Ungroup"), ("lay_flat", "Lay flat"), ("export", "Export…"),
                  ("delete", "Delete"))

    def context_menu(self, index):
        """The menu for a right-click on a row. A row that is not selected is selected on its own first.
        Each item carries its label, then a tab and its shortcut; `menu_label` gives just the label."""
        if not self._rows[index].selected:
            self.click_row(index)
        if self._entries[index][0] in ("mark", "marks"):
            return self._mark_menu(index)
        menu = QMenu(self)
        items = list(self.MENU_ITEMS)
        if self._entries[index][0] == "plane":
            at = [key for key, _ in items].index("group")
            photo = self._entries[index][1].photo
            items[at:at] = [("photo", "Add a photo…" if photo is None else "Edit photo…"), ("section", "Section view"), ("flip_section", "Flip section side")]
        for key, label in items:
            source = self._menu_actions.get(key)
            shortcut = source.shortcut().toString() if source is not None else ""
            action = QAction(f"{label}\t{shortcut}" if shortcut else label, menu)
            action.setData(label)
            if source is None:
                action.setEnabled(False)
            else:
                action.setEnabled(source.isEnabled() and (key != "rename" or self._can_rename()))
                action.triggered.connect(lambda checked=False, s=source: s.trigger())
            if key == "section" and source is not None:
                action.setCheckable(True)
                action.setChecked(source.isChecked())
            if key == "wireframe":
                models = self.project.selection
                action.setCheckable(True)
                action.setChecked(bool(models) and all(m.wireframe for m in models))
            menu.addAction(action)
        self._menu = menu
        return menu

    def _mark_menu(self, index):
        layer, chosen = self.mark_layer, self._marks_of(self._entries[index])
        here = chosen[0]
        if chosen[0] in layer.selected:
            chosen = list(layer.selected)
        menu = QMenu(self)
        if len(chosen) == 1:
            menu.addAction("Edit note\tF2", lambda: self.begin_rename(self._entries.index(("mark", chosen[0]))))
        menu.addAction("Go to its view", lambda: layer.show(here))
        fill_color_menu(menu.addMenu("Set color"), lambda color: layer.set_color(chosen, color), chosen[0].color)
        menu.addAction("Delete\tDel", lambda: layer.remove(chosen))
        for action in menu.actions():
            action.setData(action.text().split("\t")[0])
        self._menu = menu
        return menu

    @staticmethod
    def menu_label(action):
        return action.data()

    def _can_rename(self):
        return sum(1 for row in self._rows if row.selected) == 1 or self.active_group is not None

    def show_context_menu(self, index, global_pos):
        self.context_menu(index).exec(global_pos)
