"""The MeshMaster window. All operations go through the Project; this file only shows state and forwards clicks."""
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QKeySequence, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QScrollArea,
    QDialog,
    QComboBox,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QMessageBox,
    QProgressDialog,
    QTableWidget,
    QTableWidgetItem,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)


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


from meshmaster.booleans import BooleanWorker
from meshmaster.operation_panels import (SHAPE_KINDS, ArrayPanel, BooleanPanel, MirrorPanel, ShapePanel,
                                         SplitPanel)
from meshmaster import __version__, settings, theme
from meshmaster.project import Project
from meshmaster.gizmo import Gizmo
from meshmaster.icon import TASKBAR_RETRY_MS, app_icon, claim_taskbar_entry, give_window_our_icon, icon_pixmap
from meshmaster.status import MEASURE_WIDTH_SAMPLE, UNIT_SHORT, format_status, measure_status, summarize, watertight_report
from meshmaster.tools import BY_NAME, TOOLS, ToolPage, ToolRail
from meshmaster.transform_panel import TransformPanel
from meshmaster.viewport import Viewport


class NameLabel(QLabel):
    clicked = Signal()
    double_clicked = Signal()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        self.double_clicked.emit()


class ModelRow(QWidget):
    """One line of the model list: selection checkbox, name, and eye. Group rows are bold and not indented."""

    def __init__(self, name, selected, visible, indented=False, is_group=False, tag="", wireframe=False,
                 expanded=None):
        super().__init__()
        # Group rows get a fold button; `expanded` is None for rows that are not groups.
        self.fold = QToolButton()
        self.fold.setAutoRaise(True)
        self.fold.setFixedWidth(20)
        self.fold.setToolTip("Collapse or expand the group")
        self.fold.setAccessibleName(f"Expand or collapse {name}")
        if is_group:
            self.fold.setText("\u25be" if expanded else "\u25b8")
        else:
            # Hidden for models, but still takes its width, so every row's checkbox lines up the same way.
            policy = self.fold.sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            self.fold.setSizePolicy(policy)
            self.fold.setVisible(False)
        self.check = QCheckBox()
        self.check.setChecked(selected)
        self.label = NameLabel(name)
        if is_group:
            font = self.label.font()
            font.setBold(True)
            self.label.setFont(font)
        self.tag = QLabel(f"[{tag}]" if tag else "")
        self.tag.setStyleSheet(theme.hint_style())
        self.wire = QToolButton()
        self.wire.setText("Wire")
        self.wire.setCheckable(True)
        self.wire.setAutoRaise(True)
        self.wire.setChecked(wireframe)
        self.wire.setToolTip("Show as wireframe")
        self.wire.setAccessibleName(f"Wireframe {name}")
        self.eye = QToolButton()
        self.eye.setCheckable(True)
        self.eye.setAutoRaise(True)
        self.eye.setToolTip("Hide or show")
        self.eye.setAccessibleName(f"Show {name}")
        self.set_visible(visible)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4 + (18 if indented else 0), 2, 4, 2)
        layout.addWidget(self.fold)
        layout.addWidget(self.check)
        layout.addWidget(self.label, 1)
        layout.addWidget(self.tag)
        layout.addWidget(self.wire)
        layout.addWidget(self.eye)

    def set_visible(self, visible):
        self.eye.setChecked(visible)
        self.eye.setIcon(eye_icon(visible))


class MainWindow(QMainWindow):
    def __init__(self, project):
        super().__init__()
        self.project = project
        self._syncing = False
        self._active_group = None
        self._rows = []
        self._entries = []
        self.setWindowTitle("MeshMaster")
        claim_taskbar_entry()  # in case the app was not started through main()
        if QApplication.instance().windowIcon().isNull():
            QApplication.instance().setWindowIcon(app_icon())
        self.setWindowIcon(app_icon())

        self.select_all_box = QCheckBox("Models")
        self.select_all_box.setTristate(True)
        self.select_all_box.clicked.connect(self._toggle_all)

        self.all_wire = QToolButton()
        self.all_wire.setText("Wire")
        self.all_wire.setCheckable(True)
        self.all_wire.setAutoRaise(True)
        self.all_wire.setToolTip("Show every model as wireframe, or all shaded")
        self.all_wire.setAccessibleName("Wireframe all models")
        self.all_wire.clicked.connect(self._toggle_all_wireframe)

        self.all_eye = QToolButton()
        self.all_eye.setCheckable(True)
        self.all_eye.setAutoRaise(True)
        self.all_eye.setToolTip("Hide all or show all models")
        self.all_eye.setAccessibleName("Hide or show all models")
        self.all_eye.clicked.connect(self._toggle_all_visible)

        header = QHBoxLayout()
        header.addWidget(self.select_all_box, 1)
        header.addWidget(self.all_wire)
        header.addWidget(self.all_eye)

        self.model_list = QListWidget()

        side = QWidget()
        layout = QVBoxLayout(side)
        layout.addLayout(header)
        layout.addWidget(self.model_list)
        layout.addWidget(QLabel("Click a row to select it. Ctrl-click adds to the selection.\nDouble-click a name to rename it."))

        self.viewport = Viewport()
        self.tool_rail = ToolRail()
        self.tool_rail.chosen.connect(self.choose_tool)
        center = QWidget()
        center_layout = QHBoxLayout(center)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(0)
        center_layout.addWidget(self.tool_rail)
        center_layout.addWidget(self.viewport, 1)

        side.setMinimumWidth(280)  # wide enough for a plane row's name, tag and eye; the splitter handle can widen it
        self.splitter = QSplitter()
        self.splitter.addWidget(side)
        self.splitter.addWidget(center)
        self.transform_panel = TransformPanel(self.project, on_change=self.refresh)
        self.shape_panel = ShapePanel(self.project, on_change=self.refresh,
                                      kinds=[k for k in SHAPE_KINDS if k != "Plane"])
        self.plane_panel = ShapePanel(self.project, on_change=self.refresh, kinds=["Plane"],
                                      on_plane_added=self._frame_after_plane_added)
        self.boolean_panel = BooleanPanel(self.project, on_change=self.refresh, run=self._run_boolean)
        self.split_panel = SplitPanel(self.project, on_change=self.refresh)
        self.mirror_panel = MirrorPanel(self.project, on_change=self.refresh)
        self.measure_hint = QLabel("")  # the readings, on the right of the status line
        self.measure_hint.setTextFormat(Qt.RichText)
        self.measure_hint.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        # Room for three-digit readings on all three distances, so the line does not clip when they grow.
        self.measure_hint.setMinimumWidth(self.measure_hint.fontMetrics().horizontalAdvance(MEASURE_WIDTH_SAMPLE))
        self.array_panel = ArrayPanel(self.project, on_change=self.refresh)
        self.select_panel = QLabel(BY_NAME["select"].hint)
        self.select_panel.setWordWrap(True)
        self.select_panel.setStyleSheet(theme.hint_style())
        self.measure_panel = QLabel("")
        self.measure_panel.setWordWrap(True)
        self.measure_panel.setTextFormat(Qt.RichText)
        self.viewport.model_picked.connect(self._on_viewport_pick)
        self.viewport.plane_picked.connect(self._on_viewport_plane_pick)
        self.viewport.plane_shift_picked.connect(self._on_viewport_plane_shift_pick)
        self.gizmo = Gizmo(self.project, self.viewport)
        self.gizmo.set_mode(None)  # the Select tool shows no handles
        self._refreshing = False
        self._refresh_due = False
        self._listen()
        self.viewport.set_gizmo(self.gizmo)
        self.viewport.gizmo_changed.connect(self.refresh)
        self._path = None
        self._boolean = None
        self._collapsed_groups = []  # the groups folded in the list, kept by identity so a rename keeps the fold
        self._planes_collapsed = False  # names of groups collapsed in the list
        self._tool = "select"
        self.tool_stack = QStackedWidget()
        self._tool_pages = {}
        bodies = {"select": self.select_panel, "move": self.transform_panel, "rotate": self.transform_panel,
                  "scale": self.transform_panel, "add_shape": self.shape_panel, "add_plane": self.plane_panel,
                  "boolean": self.boolean_panel, "split": self.split_panel, "mirror": self.mirror_panel,
                  "array": self.array_panel, "measure": self.measure_panel}
        made = {}
        for tool in TOOLS:
            body = bodies[tool.name]
            if id(body) not in made:  # Move, Rotate and Scale share one page
                page = ToolPage(body)
                page.cancel_button.clicked.connect(lambda checked=False: self.choose_tool("select"))
                self.tool_stack.addWidget(page)
                made[id(body)] = page
            self._tool_pages[tool.name] = made[id(body)]
        self.right_panel = QScrollArea()
        self.right_panel.setWidgetResizable(True)
        self.right_panel.setWidget(self.tool_stack)
        self.right_panel.setMinimumWidth(300)
        self.splitter.addWidget(self.right_panel)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setStretchFactor(2, 0)
        self.splitter.setSizes([330, 600, 390])
        self.setCentralWidget(self.splitter)

        self._status_label = QLabel("")
        self.statusBar().addWidget(self._status_label, 1)
        self.statusBar().addPermanentWidget(self.measure_hint)

        self._build_menus()
        self.choose_tool("select")
        self.refresh()

    def _build_menus(self):
        file_menu = self.menuBar().addMenu("File")
        self.new_action = QAction("New", self, shortcut=QKeySequence.New, triggered=lambda c=False: self.new_project())
        self.open_action = QAction("Open...", self, shortcut=QKeySequence.Open,
                                   triggered=lambda c=False: self._open_project_dialog())
        self.save_action = QAction("Save", self, shortcut=QKeySequence.Save, triggered=lambda c=False: self.save_project())
        self.save_as_action = QAction("Save as...", self, shortcut="Ctrl+Shift+S",
                                      triggered=lambda c=False: self._save_project_dialog())
        self.import_action = QAction("Import STL...", self, triggered=lambda c=False: self._import_stl_dialog())
        self.export_action = QAction("Export selection as STL...", self,
                                     triggered=lambda c=False: self._export_selection_dialog())
        self.export_each_action = QAction("Export each selected separately...", self,
                                          triggered=lambda c=False: self._export_each_dialog())
        for action in (self.new_action, self.open_action, self.save_action, self.save_as_action):
            file_menu.addAction(action)
            self.addAction(action)
        file_menu.addSeparator()
        for action in (self.import_action, self.export_action, self.export_each_action):
            file_menu.addAction(action)
            self.addAction(action)
        file_menu.addSeparator()
        self.quit_action = QAction("Quit", self, shortcut="Ctrl+Q", triggered=lambda c=False: self.close())
        file_menu.addAction(self.quit_action)
        self.addAction(self.quit_action)
        edit = self.menuBar().addMenu("Edit")
        self.undo_action = QAction("Undo", self, shortcut=QKeySequence.Undo, triggered=self._undo)
        self.redo_action = QAction("Redo", self, shortcut=QKeySequence.Redo, triggered=self._redo)
        self.select_all_action = QAction("Select all", self, shortcut="Ctrl+A", triggered=self._select_all)
        self.select_none_action = QAction("Select none", self, shortcut="Ctrl+Shift+A", triggered=self._select_none)
        self.invert_action = QAction("Invert selection", self, shortcut="Ctrl+I", triggered=self._invert)
        self.duplicate_action = QAction("Duplicate", self, shortcut="Ctrl+D", triggered=self._duplicate)
        self.delete_action = QAction("Delete", self, shortcut=QKeySequence.Delete, triggered=self._delete)
        self.group_action = QAction("Group", self, shortcut="Ctrl+G", triggered=self._group)
        self.ungroup_action = QAction("Ungroup", self, shortcut="Ctrl+Shift+G", triggered=self._ungroup)
        actions = (self.undo_action, self.redo_action, self.select_all_action, self.select_none_action,
                   self.invert_action, self.duplicate_action, self.delete_action, self.group_action, self.ungroup_action)
        for action in actions:
            edit.addAction(action)
            self.addAction(action)
        shapes = self.menuBar().addMenu("Shapes")
        self.shape_actions = {}
        for kind, label in (("box", "Box"), ("sphere", "Sphere"), ("cylinder", "Cylinder"),
                            ("cone", "Cone"), ("pyramid", "Pyramid")):
            action = QAction(label, self, triggered=lambda c=False, k=kind: self._add_shape_from_menu(k))
            shapes.addAction(action)
            self.shape_actions[kind] = action
        shapes.addSeparator()
        self.add_plane_action = QAction("Plane...", self, triggered=lambda c=False: self._add_plane_dialog())
        shapes.addAction(self.add_plane_action)
        self.viewport.face_picked.connect(self._on_viewport_face_pick)
        self.viewport.face_missed.connect(
            lambda: self.statusBar().showMessage("No face under the pointer. Click on the surface of a model.", 4000))
        self.viewport.vertex_picked.connect(self._on_viewport_vertex_pick)
        self.viewport.vertex_missed.connect(self._on_viewport_vertex_missed)
        view = self.menuBar().addMenu("View")
        self.reset_view_action = QAction("Reset view", self, shortcut="Home",
                                         triggered=lambda checked=False: self.viewport.reset_view())
        view.addAction(self.reset_view_action)
        self.addAction(self.reset_view_action)
        view.addSeparator()
        self.view_actions = {}
        for name, label, key in (("front", "Front view", "1"), ("right", "Right view", "2"),
                                 ("top", "Top view", "3"), ("back", "Back view", "Ctrl+1"),
                                 ("left", "Left view", "Ctrl+2"), ("bottom", "Bottom view", "Ctrl+3")):
            action = QAction(label, self, shortcut=key,
                             triggered=lambda checked=False, n=name: self.viewport.standard_view(n))
            view.addAction(action)
            self.addAction(action)
            self.view_actions[name] = action
        self.wire_selection_action = QAction("Toggle wireframe for selection", self, shortcut="W",
                                             triggered=lambda checked=False: self._toggle_selection_wireframe())
        view.addAction(self.wire_selection_action)
        self.addAction(self.wire_selection_action)
        self.view_top_action = self.view_actions["top"]
        self.view_front_action = self.view_actions["front"]
        tools = self.menuBar().addMenu("Tools")
        # One action per tool, so each is in the menu with its letter; Esc and V both go back to Select.
        self.tool_actions = {}
        self.tool_key_actions = {}
        for tool in TOOLS:
            action = QAction(tool.label, self, triggered=lambda c=False, n=tool.name: self.choose_tool(n))
            if tool.key:
                action.setShortcut(tool.key)
                self.tool_key_actions[tool.key] = action
            tools.addAction(action)
            self.addAction(action)
            self.tool_actions[tool.name] = action
        escape = QAction("Back to Select", self, shortcut="Esc", triggered=lambda c=False: self.choose_tool("select"))
        self.addAction(escape)
        self.tool_key_actions["Esc"] = escape
        for key in ("Return", "Enter"):
            apply = QAction("Apply the tool", self, shortcut=key, triggered=lambda c=False: self.apply_tool())
            self.addAction(apply)
        tools.addSeparator()
        self.watertight_action = QAction("Check watertight...", self,
                                         triggered=lambda c=False: self._check_watertight())
        tools.addAction(self.watertight_action)
        self.project_unit_action = QAction("Project unit...", self,
                                           triggered=lambda c=False: self._project_unit_dialog())
        tools.addAction(self.project_unit_action)
        self.single_triangle_action = QAction("Pick single triangles, not whole flat faces", self, checkable=True)
        self.single_triangle_action.setToolTip("A Shift-click then selects one triangle. Quicker on very large "
                                               "models, and useful for measuring between two triangles.")
        self.single_triangle_action.setChecked(settings.get().single_triangle_picking)
        self.single_triangle_action.toggled.connect(
            lambda checked: settings.update(single_triangle_picking=checked))
        tools.addAction(self.single_triangle_action)
        help_menu = self.menuBar().addMenu("Help")
        help_menu.addAction(QAction("Keyboard shortcuts", self, triggered=self._show_shortcuts))
        self.about_action = QAction("About MeshMaster", self, triggered=lambda c=False: self._show_about())
        help_menu.addAction(self.about_action)

    # ---- tools -------------------------------------------------------------

    def active_tool(self):
        return self._tool

    def choose_tool(self, name):
        """Make `name` the active tool: its rail button is checked, the right panel shows only its page, and the
        view shows its handles (Move, Rotate and Scale) or none."""
        tool = BY_NAME[name]
        self._tool = name
        self.tool_rail.set_checked(name)
        page = self._tool_pages[name]
        page.title.setText(tool.label)
        page.cancel_button.setVisible(name != "select")
        self.tool_stack.setCurrentWidget(page)
        if tool.handles:
            self.transform_panel.set_mode(tool.handles)
        self.viewport.set_handles(tool.handles)
        self.viewport.click_picks_faces = name == "measure"
        self._update_status()

    def tool_page(self, name):
        return self._tool_pages[name]

    def tool_title(self):
        return self._tool_pages[self._tool].title.text()

    def tool_primary(self, name):
        return self._tool_pages[name].primary

    def tool_cancel_button(self):
        return self._tool_pages[self._tool].cancel_button

    def apply_tool(self):
        """Enter: press the active tool's button, if it can run."""
        primary = self.tool_primary(self._tool)
        if primary is not None and primary.isEnabled():
            primary.click()

    def keyboard_shortcuts(self):
        """(action name, shortcut) for every action that has a shortcut, in menu order."""
        return [(a.text(), a.shortcut().toString()) for a in self.actions() if not a.shortcut().isEmpty()]

    def build_shortcuts_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Keyboard shortcuts")
        dialog.table = QTableWidget(0, 2)
        dialog.table.setHorizontalHeaderLabels(["Action", "Shortcut"])
        dialog.table.verticalHeader().setVisible(False)
        shortcuts = self.keyboard_shortcuts()
        dialog.table.setRowCount(len(shortcuts))
        for row, (name, shortcut) in enumerate(shortcuts):
            dialog.table.setItem(row, 0, QTableWidgetItem(name))
            dialog.table.setItem(row, 1, QTableWidgetItem(shortcut))
        dialog.table.resizeColumnsToContents()
        buttons = QDialogButtonBox(QDialogButtonBox.Ok)
        buttons.accepted.connect(dialog.accept)
        layout = QVBoxLayout(dialog)
        layout.addWidget(dialog.table)
        layout.addWidget(buttons)
        return dialog

    def _show_shortcuts(self):
        self.build_shortcuts_dialog().exec()

    # ---- actions -------------------------------------------------------

    # ---- files ---------------------------------------------------------

    PROJECT_SUFFIX = ".meshmaster"
    BINARY_STL_FILTER = "Binary STL (*.stl)"  # the default, first in the list
    TEXT_STL_FILTER = "Text STL (*.stl)"

    def _set_title(self):
        self.setWindowTitle(f"MeshMaster - {Path(self._path).name}" if self._path else "MeshMaster")

    def _replace_project(self, new):
        """Work on a different project from now on (New and Open). Everything holding the project is handed
        the new one, and the window stops listening to the old one."""
        self._stop_listening()
        self.project = new
        for holder in (self.transform_panel, self.shape_panel, self.boolean_panel, self.split_panel,
                       self.mirror_panel, self.array_panel, self.gizmo):
            holder.project = new
        self._listen()
        self._active_group = None
        self._collapsed_groups = []
        self.refresh()

    def _listen(self):
        self._stop_listening = self.project.subscribe(self._on_project_changed)

    def _on_project_changed(self, what):
        """A change the window did not make itself (a script, a panel, undo) still shows: the window waits
        until the change is over, then refreshes once however many notices came."""
        if self._refreshing or self._refresh_due:
            return
        self._refresh_due = True
        QTimer.singleShot(0, self, self._refresh_if_due)  # dropped if the window is gone

    def _refresh_if_due(self):
        if self._refresh_due:
            self.refresh()

    def _choose_unsaved(self):
        """Ask what to do about unsaved changes: "save", "discard" or "cancel"."""
        box = QMessageBox(self)
        box.setWindowTitle("MeshMaster")
        box.setText("The project has unsaved changes.")
        box.setInformativeText("Save them before continuing?")
        save = box.addButton("Save", QMessageBox.AcceptRole)
        discard = box.addButton("Discard", QMessageBox.DestructiveRole)
        box.addButton("Cancel", QMessageBox.RejectRole)
        box.setDefaultButton(save)
        box.exec()
        clicked = box.clickedButton()
        return "save" if clicked is save else "discard" if clicked is discard else "cancel"

    def _resolve_unsaved(self):
        """True when it is fine to throw the current project away (saved, or the user discarded it)."""
        if not self.project.dirty:
            return True
        choice = self._choose_unsaved()
        if choice == "save":
            self.save_project()
            return not self.project.dirty
        return choice == "discard"

    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, "_icon_handed", False):  # the first showing: see give_window_our_icon
            self._icon_handed = True
            hwnd = int(self.winId())
            give_window_our_icon(hwnd)
            QTimer.singleShot(TASKBAR_RETRY_MS, self, lambda: give_window_our_icon(hwnd))

    def closeEvent(self, event):
        if self._resolve_unsaved():
            self._cancel_boolean()  # only once the window is really closing
            event.accept()
        else:
            event.ignore()

    # ---- booleans in the background ----------------------------------------

    BOOLEAN_LABELS = {"union": "union", "intersection": "intersection", "difference": "subtraction"}

    def _run_boolean(self, operation, keep_originals=False, base=None, on_error=None):
        """Check, then combine in a worker process while a busy dialog with a Cancel button is shown.
        Problems are passed to on_error (the panel shows them in its own status line)."""
        try:
            plan = self.project.plan_boolean(operation, keep_originals=keep_originals, base=base)
        except ValueError as error:
            on_error(error)
            return
        if plan.is_large:
            answer = QMessageBox.question(
                self, "Long boolean",
                f"These models have {plan.triangles:,} triangles together, so the "
                f"{self.BOOLEAN_LABELS[operation]} may take a long time. Continue?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if answer != QMessageBox.Yes:
                return
        self._cancel_boolean()
        worker = BooleanWorker(plan)
        worker.start()
        progress = QProgressDialog("Combining the models. This can take a while.", "Cancel", 0, 0, self)
        progress.setWindowTitle("Boolean")
        progress.setWindowModality(Qt.WindowModal)
        progress.setMinimumDuration(0)
        timer = QTimer(self)
        timer.setInterval(100)
        timer.timeout.connect(self._check_boolean)
        progress.canceled.connect(self._cancel_boolean)
        self._boolean = (worker, plan, progress, timer, on_error or self._report_boolean_error)
        timer.start()
        progress.show()

    def _check_boolean(self):
        if self._boolean is None:
            return
        worker, plan, progress, timer, on_error = self._boolean
        outcome = worker.poll()
        if outcome is None:
            return
        self._boolean = None
        timer.stop()
        progress.close()
        if outcome[0] == "error":
            on_error(ValueError(outcome[1]))
            return
        try:
            self.project.finish_boolean(plan, outcome[1], outcome[2])
        except ValueError as error:
            on_error(error)
            return
        self.boolean_panel.status.setText("")
        self.refresh()

    def _report_boolean_error(self, error):
        QMessageBox.warning(self, "MeshMaster", str(error))

    def _cancel_boolean(self):
        if self._boolean is None:
            return
        worker, _plan, progress, timer, _on_error = self._boolean
        self._boolean = None
        timer.stop()
        worker.cancel()
        progress.close()

    def about_text(self):
        return (f"MeshMaster {__version__}\n\n"
                "A personal STL mesh editor.\n\n"
                "MIT License\n"
                "Copyright (c) 2026 Len Wanger")

    def _check_watertight(self):
        """Report whether each selected model (or every model, when nothing is selected) is closed."""
        models = list(self.project.selection) or list(self.project.models)
        if not models:
            QMessageBox.information(self, "Check watertight", "There are no models to check.")
            return
        QMessageBox.information(self, "Check watertight", watertight_report(self.project, models))

    def build_about_dialog(self):
        box = QMessageBox(self)
        box.setWindowTitle("About MeshMaster")
        box.setText(self.about_text())
        box.setIconPixmap(icon_pixmap(64))
        return box

    def _show_about(self):
        self.build_about_dialog().exec()

    def new_project(self):
        if not self._resolve_unsaved():
            return
        self._replace_project(Project.new())
        self._path = None
        self._set_title()

    def save_project_to(self, path):
        if not path.endswith(self.PROJECT_SUFFIX):
            path += self.PROJECT_SUFFIX
        self.project.save(path)
        self._path = path
        self._set_title()

    def save_project(self):
        if self._path:
            self.save_project_to(self._path)
        else:
            self._save_project_dialog()

    def open_project_from(self, path):
        self._replace_project(Project.open(path))
        self._path = path
        self._set_title()

    def import_stl_from(self, path, unit):
        model = self.project.load_stl(path, unit)
        self.project.select([model])
        self.refresh()

    def export_selection_to(self, path, binary=True, unit=None):
        self.project.export_stl(path, binary=binary, unit=unit)

    STL_UNITS = ["millimeter", "centimeter", "inch"]  # millimeter first: slicers read STL numbers as millimeters

    def export_each_to(self, folder, keep_groups=True, binary=True, unit=None):
        self.project.export_selection_separately(folder, binary=binary, keep_groups=keep_groups, unit=unit)

    def _ask_stl_unit(self):
        """The unit to write the numbers in, or None if canceled."""
        remembered = settings.get().export_unit
        if remembered == "project":
            remembered = self.project.unit
        current = self.STL_UNITS.index(remembered) if remembered in self.STL_UNITS else 0
        unit, ok = QInputDialog.getItem(self, "Export units", "Write the numbers in:", self.STL_UNITS, current, False)
        return unit if ok else None

    def _export_and_remember(self, export, binary, unit):
        """Run the export; once it has worked, remember its format and unit in the settings."""
        export()
        settings.update(export_format="binary" if binary else "text", export_unit=unit)

    def _project_unit_dialog(self):
        units = list(self.STL_UNITS)
        current = units.index(self.project.unit) if self.project.unit in units else 0
        unit, ok = QInputDialog.getItem(self, "Project unit",
                                        "Unit the project is in (models are rescaled to keep their size):",
                                        units, current, False)
        if ok and unit != self.project.unit:
            self._run_file_action(lambda: self.project.set_unit(unit))
            self.refresh()

    def _run_file_action(self, action):
        try:
            action()
        except (ValueError, OSError) as error:
            QMessageBox.warning(self, "MeshMaster", str(error))

    def _open_project_dialog(self):
        if not self._resolve_unsaved():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Open project", "", f"MeshMaster project (*{self.PROJECT_SUFFIX})")
        if path:
            self._run_file_action(lambda: self.open_project_from(path))

    def _save_project_dialog(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save project", self._path or "",
                                              f"MeshMaster project (*{self.PROJECT_SUFFIX})")
        if path:
            self._run_file_action(lambda: self.save_project_to(path))

    def _import_stl_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import STL", "", "STL files (*.stl)")
        if not path:
            return
        unit, ok = settings.get().import_unit, True
        if unit == "ask":
            unit, ok = QInputDialog.getItem(self, "Import STL", "Unit the STL file was made in:",
                                            ["centimeter", "millimeter", "inch"], 0, False)
        if ok:
            self._run_file_action(lambda: self.import_stl_from(path, unit))

    def _export_selection_dialog(self):
        unit = self._ask_stl_unit()
        if unit is None:
            return
        filters = [self.BINARY_STL_FILTER, self.TEXT_STL_FILTER]
        if settings.get().export_format == "text":
            filters.reverse()  # the first filter is the one the dialog starts on
        path, chosen = QFileDialog.getSaveFileName(self, "Export selection as STL", "", ";;".join(filters))
        if path:
            binary = chosen != self.TEXT_STL_FILTER
            self._run_file_action(lambda: self._export_and_remember(
                lambda: self.export_selection_to(path, binary=binary, unit=unit), binary, unit))

    def _export_each_dialog(self):
        folder = QFileDialog.getExistingDirectory(self, "Export each selected model to a folder")
        if not folder:
            return
        format_, ok = QInputDialog.getItem(self, "Export format", "Format:", ["Binary", "Text"],
                                           1 if settings.get().export_format == "text" else 0, False)
        if not ok:
            return
        binary = format_ == "Binary"
        unit = self._ask_stl_unit()
        if unit is None:
            return
        answer = QMessageBox.question(self, "Export each selected separately",
                                      "Keep each group as one STL file?\n\n"
                                      "Yes: a group with all its members selected is one file.\n"
                                      "No: every model is its own file.",
                                      QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        self._run_file_action(lambda: self._export_and_remember(
            lambda: self.export_each_to(folder, keep_groups=answer == QMessageBox.Yes, binary=binary, unit=unit),
            binary, unit))

    def _undo(self):
        self.project.undo()
        self._active_group = None
        self.refresh()

    def _redo(self):
        self.project.redo()
        self._active_group = None
        self.refresh()

    def _on_viewport_pick(self, model, additive):
        """A click in the 3D view selects that model; Ctrl adds it or removes it. Clicking empty space clears it.
        Models and planes are selected together, so a click on a model keeps the planes unless it replaces them."""
        if model is None:
            if not additive:
                self.project.select_items()
        else:
            self.project.pick(model, add=additive)
        self._active_group = None
        self.refresh()

    def _select_all(self):
        self.project.select_all()
        self._active_group = None
        self.refresh()

    def _select_none(self):
        self.project.select([])
        self._active_group = None
        self.refresh()

    def _invert(self):
        self.project.invert_selection()
        self._active_group = None
        self.refresh()

    def _selection_is_active_group(self):
        group = self._active_group
        return group is not None and {id(m) for m in self.project.selection} == {id(m) for m in group.members}

    def _delete(self):
        if not self.project.selection and not self.project.plane_selection:
            return
        if self.project.selection and self.project.plane_selection:
            self.project.delete_selection()
        elif self.project.plane_selection:
            self.project.delete_planes()
        elif self._selection_is_active_group():
            self.project.delete_group(self._active_group)
        else:
            self.project.delete()
        self._active_group = None
        self.refresh()

    def _duplicate(self):
        if not self.project.selection and not self.project.plane_selection:
            return
        if self.project.selection and self.project.plane_selection:
            self.project.duplicate_selection()
            self._active_group = None
        elif self.project.plane_selection:
            self.project.duplicate_planes()
        elif self._selection_is_active_group():
            self._active_group = self.project.duplicate_group(self._active_group)
        else:
            self.project.duplicate()
            self._active_group = None
        self.refresh()

    def _group(self):
        if not self.project.selection:
            return
        self._active_group = self.project.group()
        self.refresh()

    def _ungroup(self):
        group = self._active_group
        selected = {id(m) for m in self.project.selection}
        whole_group = (group is not None and any(g is group for g in self.project.groups)
                       and {id(m) for m in group.members} == selected)
        if whole_group:
            self.project.ungroup(group)
        elif self.project.selection:
            self.project.ungroup_models()
        else:
            return
        self._active_group = None
        self.refresh()

    def _begin_rename(self, index):
        entry = self._entries[index]
        current = entry[1].name
        text, ok = QInputDialog.getText(self, "Rename", "Name:", text=current)
        if ok and text.strip():
            self.rename_row(index, text)

    def rename_row(self, index, name):
        kind, target = self._entries[index]
        if kind == "group":
            self.project.rename_group(target, name)
        else:
            self.project.rename_model(target, name)
        self.refresh()

    # ---- test-facing helpers and row access ------------------------------

    def model_rows(self):
        return [row.label.text() for row in self._rows]

    def row_kinds(self):
        return [kind for kind, _ in self._entries]

    def row_checked_states(self):
        return [row.check.isChecked() for row in self._rows]

    def row_eye_open_states(self):
        return [row.eye.isChecked() for row in self._rows]

    def row_eye(self, index):
        return self._rows[index].eye

    def set_row_checked(self, index, checked):
        self._rows[index].check.setChecked(checked)

    # ---- list ---------------------------------------------------------

    def _on_viewport_face_pick(self, model, index, add):
        self.project.pick_single_triangles = self.single_triangle_action.isChecked()
        if self._tool == "measure" and not add:
            add = self._start_measuring_again()
        self.project.select_face(model, index, add=add)
        self.refresh()

    def _on_viewport_vertex_pick(self, model, index, add):
        self.project.select_vertex(model, index, add=add)
        self.refresh()

    def _on_viewport_vertex_missed(self, add):
        if not add:
            self.project.selected.clear(kinds={"vertex"})
            self.refresh()
        self.statusBar().showMessage("No corner near the pointer.", 4000)

    def _start_measuring_again(self):
        """In the Measure tool a click adds to the faces and planes until there are two; the next starts again.
        Says whether the click adds."""
        if len(self.project.face_selection) + len(self.project.plane_selection) >= 2:
            self.project.selected.clear(kinds={"face", "plane"})
        return True

    def _measure_page_text(self, measurement):
        if measurement is None:
            return BY_NAME["measure"].hint
        return measure_status(measurement, UNIT_SHORT.get(self.project.unit, "")).replace("&nbsp;&nbsp;&nbsp;", "<br>")

    def refresh(self):
        """Bring the whole window up to date with the project. The 3D view is redrawn once, at the end."""
        self._refreshing = True
        try:
            with self.viewport.batch():
                self._refresh()
        finally:
            self._refreshing = False
            self._refresh_due = False  # this refresh covers any notice waiting for one

    def _refresh(self):
        self.viewport.show_face_selection(self.project.face_selection)
        self.viewport.show_vertex_selection(self.project.vertex_selection)
        measurement = self.project.measurement()
        self.viewport.show_measurement(measurement)
        self.viewport.show_gizmo()
        self.measure_hint.setText(measure_status(measurement, UNIT_SHORT.get(self.project.unit, "")))
        self.measure_panel.setText(self._measure_page_text(measurement))
        self._syncing = True
        try:
            self.model_list.clear()
            self._rows = []
            self._entries = []
            # Rebuild the base picker first, so it never points at a model from before an undo.
            self.boolean_panel.update_enabled()
            base, kept, cut = self.boolean_panel.subtract_roles()
            self._subtract_tags = {}
            if base is not None:
                self._subtract_tags[id(base)] = "kept"
            for model in cut:
                self._subtract_tags[id(model)] = "subtracted"
            selected = {id(m) for m in self.project.selection}
            grouped = set()
            for group in self.project.groups:
                members = group.members
                grouped.update(id(m) for m in members)
                all_selected = bool(members) and all(id(m) in selected for m in members)
                any_visible = any(not m.hidden for m in members)
                all_wire = bool(members) and all(m.wireframe for m in members)
                expanded = not self._is_collapsed(group)
                self._add_row(("group", group), group.name, all_selected, any_visible, is_group=True,
                              wireframe=all_wire, expanded=expanded)
                if not expanded:
                    continue
                for model in members:
                    self._add_row(("model", model), model.name, id(model) in selected,
                                  not model.hidden, indented=True, wireframe=model.wireframe)
            for model in self.project.models:
                if id(model) not in grouped:
                    self._add_row(("model", model), model.name, id(model) in selected, not model.hidden,
                                  wireframe=model.wireframe)
            if self.project.planes:
                plane_ids = {id(p) for p in self.project.plane_selection}
                all_selected = all(id(p) in plane_ids for p in self.project.planes)
                any_visible = any(not p.hidden for p in self.project.planes)
                self._add_row(("planes", None), "Planes", all_selected, any_visible, is_group=True,
                              expanded=not self._planes_collapsed)
                self._rows[-1].wire.setVisible(False)
                if not self._planes_collapsed:
                    for plane in self.project.planes:
                        self._add_row(("plane", plane), plane.name,
                                      id(plane) in plane_ids, not plane.hidden, indented=True)
                        self._rows[-1].wire.setVisible(False)
            self._sync_headers()
            self.transform_panel.update_enabled()
            self.split_panel.update_enabled()
            self.mirror_panel.update_enabled()
            self.shape_panel.update_enabled()
            self.plane_panel.update_enabled()
            self.array_panel.update_enabled()
            self._update_status()
            self.viewport.show_project(self.project, kept=kept, cut=cut)
        finally:
            self._syncing = False

    def _add_shape_from_menu(self, kind):
        self.project.add_shape(kind)
        self.refresh()

    def _add_plane_dialog(self):
        answer = self._ask_plane()
        if answer is None:
            return
        label, offset = answer
        axis = {"XY": "z", "XZ": "y", "YZ": "x"}[label]
        self.project.add_plane(axis, offset)
        self._frame_after_plane_added()

    def _frame_after_plane_added(self):
        self.refresh()
        self.viewport.frame_scene(self.project.models, self.project.planes)

    def _ask_plane(self):
        """One dialog for the plane's kind and its offset. Returns (label, offset), or None if canceled."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Add plane")
        kind = QComboBox()
        kind.addItems(["XY", "XZ", "YZ"])
        offset = QDoubleSpinBox()
        offset.setRange(-1e9, 1e9)
        offset.setDecimals(2)
        form = QFormLayout()
        form.addRow("Plane", kind)
        form.addRow(f"Offset ({self.project.unit})", offset)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout = QVBoxLayout(dialog)
        layout.addLayout(form)
        layout.addWidget(buttons)
        if dialog.exec() != QDialog.Accepted:
            return None
        return kind.currentText(), offset.value()

    def _select_only(self, model):
        """Clicking a model's name selects that model and nothing else."""
        self._active_group = None
        self.project.pick(model)
        self.refresh()

    def _rename_plane_dialog(self, plane):
        text, ok = QInputDialog.getText(self, "Rename plane", "Name:", text=plane.name)
        if not ok or not text.strip():
            return
        self.project.rename_plane(plane, text)
        self.refresh()

    def plane_list_texts(self):
        return [row.label.text() for row, (kind, _) in zip(self._rows, self._entries) if kind == "plane"]

    def toggle_planes_collapsed(self):
        self._planes_collapsed = not self._planes_collapsed
        self.refresh()

    def _on_viewport_plane_pick(self, plane, additive):
        self.project.pick(plane, add=additive)
        self.refresh()

    def _on_viewport_plane_shift_pick(self, plane, additive):
        if self._tool == "measure" and not additive:
            additive = self._start_measuring_again()
        self.project.shift_pick_plane(plane, add=additive)
        self.refresh()

    def _toggle_group(self, group):
        """Collapse or expand a group in the list. Only the list changes; the group and its members do not."""
        if self._is_collapsed(group):
            self._collapsed_groups = [g for g in self._collapsed_groups if g is not group]
        else:
            self._collapsed_groups.append(group)
        self.refresh()

    def _is_collapsed(self, group):
        return any(g is group for g in self._collapsed_groups)

    def _add_row(self, entry, name, selected, visible, indented=False, is_group=False, wireframe=False,
                 expanded=None):
        tag = self._subtract_tags.get(id(entry[1]), "")
        row = ModelRow(name, selected, visible, indented=indented, is_group=is_group, tag=tag,
                       wireframe=wireframe, expanded=expanded)
        if entry[0] == "planes":
            row.fold.clicked.connect(lambda checked=False: self.toggle_planes_collapsed())
        elif is_group:
            row.fold.clicked.connect(lambda checked=False, g=entry[1]: self._toggle_group(g))
        row.check.toggled.connect(lambda checked, e=entry: self._on_row_toggled(e, checked))
        row.eye.clicked.connect(lambda checked, e=entry: self._on_row_eye(e, checked))
        row.wire.clicked.connect(lambda checked, e=entry: self._on_row_wire(e, checked))
        if entry[0] == "model":
            row.label.clicked.connect(lambda checked=False, m=entry[1]: self._select_only(m))
        if entry[0] in ("model", "group"):
            row.label.double_clicked.connect(lambda i=len(self._rows): self._begin_rename(i))
        elif entry[0] == "plane":
            row.label.double_clicked.connect(lambda checked=False, p=entry[1]: self._rename_plane_dialog(p))
        item = QListWidgetItem()
        item.setSizeHint(row.sizeHint())
        self.model_list.addItem(item)
        self.model_list.setItemWidget(item, row)
        self._rows.append(row)
        self._entries.append(entry)

    def status_text(self):
        return self._status_label.text()

    def _update_status(self):
        summary = summarize(self.project, warn_mb=settings.get().size_warning_mb)
        self._status_label.setText(format_status(summary))
        self._status_label.setStyleSheet(theme.error_style() if summary["over_warning"] else theme.text_style())

    def _sync_headers(self):
        models = self.project.models
        count = len(self.project.selection)
        if count == 0:
            state = Qt.Unchecked
        elif count == len(models):
            state = Qt.Checked
        else:
            state = Qt.PartiallyChecked
        self.select_all_box.setCheckState(state)
        any_visible = any(not m.hidden for m in models)
        self.all_eye.setChecked(any_visible)
        self.all_eye.setIcon(eye_icon(any_visible))
        self.all_wire.setChecked(bool(models) and all(m.wireframe for m in models))

    def _on_row_toggled(self, entry, checked):
        if self._syncing:
            return
        kind, target = entry
        if kind in ("plane", "planes"):
            targets = self.project.planes if kind == "planes" else [target]
            current = list(self.project.plane_selection)
            if checked:
                current += [p for p in targets if not any(p is c for c in current)]
            else:
                current = [p for p in current if not any(p is t for t in targets)]
            self.project.select_items(models=self.project.selection, planes=current)
            self.refresh()
            return
        current = {id(m) for m in self.project.selection}
        if kind == "group":
            ids = {id(m) for m in target.members}
            current = current | ids if checked else current - ids
            self._active_group = target if checked else None
        else:
            if checked:
                current.add(id(target))
            else:
                current.discard(id(target))
            self._active_group = None
        self.project.select_items(models=[m for m in self.project.models if id(m) in current],
                                  planes=self.project.plane_selection)
        self.refresh()

    def _on_row_wire(self, entry, wireframe):
        kind, target = entry
        if kind == "group":
            self.project.set_group_wireframe(target, wireframe)
        else:
            self.project.set_wireframe(target, wireframe)
        self.refresh()

    def _on_row_eye(self, entry, visible):
        kind, target = entry
        if kind in ("plane", "planes"):
            self.project.set_planes_hidden(self.project.planes if kind == "planes" else [target], not visible)
            self.refresh()
            return
        members = target.members if kind == "group" else [target]
        for model in members:
            if visible:
                self.project.show(model)
            else:
                self.project.hide(model)
        self.refresh()

    def _toggle_all_wireframe(self):
        """Every model goes to wireframe, unless they all are already, in which case every model goes back to shaded."""
        models = self.project.models
        everything_wire = bool(models) and all(m.wireframe for m in models)
        for model in models:
            self.project.set_wireframe(model, not everything_wire)
        self.refresh()

    def _toggle_selection_wireframe(self):
        """The selected models go to wireframe, unless they all are already, in which case they go back to shaded."""
        models = list(self.project.selection)
        if not models:
            return
        everything_wire = all(m.wireframe for m in models)
        for model in models:
            self.project.set_wireframe(model, not everything_wire)
        self.refresh()

    def _toggle_all_visible(self):
        any_visible = any(not m.hidden for m in self.project.models)
        for model in self.project.models:
            if any_visible:
                self.project.hide(model)
            else:
                self.project.show(model)
        self.refresh()

    def _toggle_all(self):
        if self.project.selection and len(self.project.selection) == len(self.project.models):
            self.project.select([])
        else:
            self.project.select_all()
        self._active_group = None
        self.refresh()
