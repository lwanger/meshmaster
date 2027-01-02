"""The MeshMaster window. All operations go through the Project; this file only shows state and forwards clicks."""
from pathlib import Path

import numpy as np

from PySide6.QtCore import QByteArray, QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QScrollArea,
    QToolButton,
    QToolBar,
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
    QMainWindow,
    QMenu,
    QDockWidget,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


from meshmaster.agent_panel import AgentPanel
from meshmaster.assistant import Assistant
from meshmaster.booleans import BooleanWorker
from meshmaster.operation_panels import (SHAPE_KINDS, ArrayPanel, BooleanPanel, DecreasePanel, MirrorPanel, ReducePanel, ShapePanel, TextPanel,
                                         SplitPanel)
from meshmaster import __version__, background, sandbox, settings, theme
from meshmaster.color_dialog import ColorDialog
from meshmaster.command_search import CommandSearch
from meshmaster.empty_view import EmptyView
from meshmaster.facts import FactsCard, facts_for
from meshmaster.file_actions import ExportDialog, ImportDialog
from meshmaster.model_list import ModelList
from meshmaster.orbit_dialog import OrbitDialog, save_orbit
from meshmaster.plane_panel import PlanePanel
from meshmaster.pivot import Pivot
from meshmaster.project import Project
from meshmaster.reshape_tool import ReshapeHandles, ReshapePanel, ReshapeSettings
from meshmaster.saved_views import ManageViewsDialog
from meshmaster.gizmo import Gizmo
from meshmaster.icons import action_icon
from meshmaster.icon import TASKBAR_RETRY_MS, app_icon, claim_taskbar_entry, give_window_our_icon, icon_pixmap
from meshmaster.script_panel import ScriptPanel
from meshmaster.shaping_panels import ChamferFilletPanel, PushPullPanel, SplitFacePanel
from meshmaster.status import MEASURE_WIDTH_SAMPLE, UNIT_NAMES, UNIT_SHORT, format_status, measure_status, summarize, watertight_report
from meshmaster.preferences_dialog import PreferencesDialog
from meshmaster.tools import BY_NAME, TOOLS, ToolPage, ToolRail, ToolRailScroll, tool_icon
from meshmaster.transform_panel import TransformPanel
from meshmaster.viewport import STANDARD_VIEWS, Viewport


class MainWindow(QMainWindow):
    def __init__(self, project):
        super().__init__()
        self.project = project
        self._syncing = False
        self.setWindowTitle("MeshMaster")
        claim_taskbar_entry()  # in case the app was not started through main()
        if QApplication.instance().windowIcon().isNull():
            QApplication.instance().setWindowIcon(app_icon())
        self.setWindowIcon(app_icon())

        self.model_list = ModelList(project, on_change=self.refresh)
        self.facts_card = FactsCard()
        side = QWidget()
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.addWidget(self.model_list, 1)
        side_layout.addWidget(self.facts_card)

        self.viewport = Viewport()
        self.model_list.mark_layer = self.viewport.marks
        self.viewport.setAcceptDrops(False)  # dropped files reach the window, not the view's own loader
        self.setAcceptDrops(True)
        self.tool_rail = ToolRail()
        self.tool_rail.chosen.connect(self.choose_tool)
        self.tool_rail.assistant_requested.connect(self.show_assistant)
        self.tool_rail_scroll = ToolRailScroll(self.tool_rail)
        center = QWidget()
        center_layout = QHBoxLayout(center)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(0)
        center_layout.addWidget(self.tool_rail_scroll)
        center_layout.addWidget(self.viewport, 1)

        side.setMinimumWidth(280)  # wide enough for a plane row's name, tag and eye; the splitter handle can widen it
        self.splitter = QSplitter()
        self.splitter.addWidget(side)
        self.splitter.addWidget(center)
        self.pivot = Pivot()  # what Rotate and Scale turn and scale about; shared by the page and the handles
        self.transform_panel = TransformPanel(self.project, on_change=self.refresh, pivot=self.pivot,
                                              on_pivot=self._pivot_choice_changed)
        self.shape_panel = ShapePanel(self.project, on_change=self.refresh,
                                      kinds=[k for k in SHAPE_KINDS if k != "Plane"])
        self.text_panel = TextPanel(self.project, on_change=self.refresh)
        self.text_panel.on_preview = self._show_text_preview
        self.plane_panel = PlanePanel(self.project, on_change=self.refresh,
                                      on_plane_added=self._frame_after_plane_added)
        self.photo_panel = self.plane_panel.photo  # the settings of the selected photo, on the same page
        self.photo_panel.on_points_changed = self._show_photo_points
        self.photo_panel.on_preview = self.viewport.preview_photo
        self.viewport.photo_point_picked.connect(self.photo_panel.add_point)
        self.viewport.photo_point_missed.connect(self.photo_panel.missed)
        self.boolean_panel = BooleanPanel(self.project, on_change=self.refresh, run=self._run_boolean)
        self.split_panel = SplitPanel(self.project, on_change=self.refresh)
        self.mirror_panel = MirrorPanel(self.project, on_change=self.refresh)
        self.measure_hint = QLabel("")  # the readings, on the right of the status line
        self.measure_hint.setTextFormat(Qt.RichText)
        self.measure_hint.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        # Room for three-digit readings on all three distances, so the line does not clip when they grow.
        self.measure_hint.setMinimumWidth(self.measure_hint.fontMetrics().horizontalAdvance(MEASURE_WIDTH_SAMPLE))
        self.script_panel = ScriptPanel(self.project, on_change=self.refresh)
        self.array_panel = ArrayPanel(self.project, on_change=self.refresh)
        self.array_panel.on_preview = self._show_array_preview
        self.reduce_panel = ReducePanel(self.project, on_change=self.refresh)
        self.reduce_panel.on_preview = self._show_reduce_preview
        self.decrease_panel = DecreasePanel(
            self.project, on_change=self.refresh,
            run=self._run_stoppable)
        self.decrease_panel.on_preview = self._show_decrease_preview
        self.push_pull_panel = PushPullPanel(self.project, on_change=self.refresh)
        self.reshape_settings = ReshapeSettings(self.project)
        self.reshape_panel = ReshapePanel(self.project, self.reshape_settings, on_change=self.refresh)
        self.reshape_panel.on_preview = self._show_reshape_preview
        self.reshape_handles = ReshapeHandles(self.project, self.viewport, self.reshape_settings)
        self.reshape_handles.on_settings = self.reshape_panel.show_settings
        self.chamfer_panel = ChamferFilletPanel(self.project, on_change=self.refresh)
        self.split_face_panel = SplitFacePanel(self.project, on_change=self.refresh)
        self.split_face_panel.on_points_changed = self._show_split_points
        self.select_panel = QLabel(BY_NAME["select"].hint)
        self.select_panel.setWordWrap(True)
        self.select_panel.linkActivated.connect(lambda _link: self._edit_photo())
        self.select_panel.setStyleSheet(theme.hint_style())
        self.measure_panel = QLabel("")
        self.measure_panel.setWordWrap(True)
        self.measure_panel.setTextFormat(Qt.RichText)
        self.viewport.model_picked.connect(self._on_viewport_pick)
        self.viewport.plane_picked.connect(self._on_viewport_plane_pick)
        self.viewport.plane_shift_picked.connect(self._on_viewport_plane_shift_pick)
        self.gizmo = Gizmo(self.project, self.viewport, pivot=self.pivot)
        self.viewport.pivot_picked.connect(self._on_pivot_picked)
        self.gizmo.set_mode(None)  # the Select tool shows no handles
        self._refreshing = False
        self._refresh_due = False
        self._listen()
        self.viewport.set_gizmo(self.gizmo)
        self.viewport.gizmo_changed.connect(self._after_drag)
        self._path = None
        self._boolean = None
        self._tool = "select"
        self.tool_stack = QStackedWidget()
        self._tool_pages = {}
        bodies = {"select": self.select_panel, "move": self.transform_panel, "rotate": self.transform_panel,
                  "scale": self.transform_panel, "push_pull": self.push_pull_panel, "chamfer": self.chamfer_panel,
                  "reshape": self.reshape_panel,
                  "split_face": self.split_face_panel, "add_shape": self.shape_panel, "add_text": self.text_panel,
                  "add_plane": self.plane_panel,
                  "boolean": self.boolean_panel, "split": self.split_panel, "mirror": self.mirror_panel,
                  "array": self.array_panel, "reduce": self.reduce_panel,
                  "decrease": self.decrease_panel, "measure": self.measure_panel,
                  "script": self.script_panel}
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

        self._status_label = QLabel("")  # what the active tool wants next
        self._selection_label = QLabel("")  # on the right: what is selected
        self.unit_button = QToolButton()  # on the far right: the project unit, a drop-down
        self.unit_button.setPopupMode(QToolButton.InstantPopup)
        self.unit_button.setAutoRaise(True)
        self.unit_button.setToolTip("Project unit (models are rescaled to keep their size)")
        self.unit_actions = {}
        unit_menu = QMenu(self.unit_button)
        for unit in self.STL_UNITS:
            action = unit_menu.addAction(UNIT_NAMES[unit])
            action.setCheckable(True)
            action.triggered.connect(lambda c=False, u=unit: self.set_project_unit(u))
            self.unit_actions[unit] = action
        self.unit_button.setMenu(unit_menu)
        self.statusBar().addWidget(self._status_label, 1)
        self.statusBar().addPermanentWidget(self.measure_hint)
        self.statusBar().addPermanentWidget(self._selection_label)
        self.statusBar().addPermanentWidget(self.unit_button)

        self._build_menus()
        self._build_toolbar()
        self.empty_view = EmptyView(self.viewport, on_import=self.import_action.trigger,
                                    on_add_shape=lambda: self.choose_tool("add_shape"),
                                    on_open=self.open_action.trigger, on_prompt=self.show_assistant)
        self.viewport.installEventFilter(self)
        QGuiApplication.styleHints().colorSchemeChanged.connect(
            lambda *_: self.apply_theme() if settings.get().theme == "system" else None)
        self._restore_assistant_place()
        self.choose_tool("select")
        sandbox.use_settings()  # how long a script may run
        self.apply_theme()

    def _restore_assistant_place(self):
        """Put the Assistant panel where it was when a window last closed. It stays closed until asked for."""
        place = settings.get().assistant_place
        if place:
            self.restoreState(QByteArray.fromBase64(place.encode("ascii", "ignore")))
            self.toolbar.show()
            self.agent_dock.hide()

    def _assistant_shown(self, visible):
        self._assistant_opened = self._assistant_opened or visible
        if self.agent_dock.isHidden():
            self.viewport.marks.set_on(False)  # the Mark up button is in the panel

    def _save_assistant_place(self):
        place = bytes(self.saveState().toBase64()).decode("ascii")
        if self._assistant_opened and place != settings.get().assistant_place:
            settings.update(assistant_place=place)

    def show_assistant(self):
        """Open the Assistant panel with the cursor in its box, ready for a request."""
        self.agent_dock.show()
        self.agent_dock.raise_()
        self.agent_panel.box.setFocus()

    MARKUP_HINT = ("Drag to draw for the assistant. Shift-drag turns the view, right-drag slides it, the wheel zooms, "
                   "Esc ends.")

    def _status_hint(self):
        return self.MARKUP_HINT if self.viewport.marks.on else BY_NAME[self._tool].hint

    def _marks_changed(self):
        layer = self.viewport.marks
        self._status_label.setText(self._status_hint())
        self.model_list.refresh_marks()

    def eventFilter(self, watched, event):
        if watched is self.viewport and event.type() == QEvent.Resize:
            self.empty_view.fit_parent()
        return super().eventFilter(watched, event)

    def apply_theme(self):
        """Apply the theme chosen in the settings to the whole app, then redraw."""
        theme.apply(QApplication.instance(), settings.get().theme, self)

    def theme_changed(self):
        """Called after the current theme changed: everything drawn from it is redrawn."""
        self.viewport.set_background(theme.current.view_background, top=theme.current.view_background_top)
        for tool in TOOLS:
            self.tool_rail.button(tool.name).setIcon(tool_icon(tool.name))
        self.tool_rail.assistant_button.setIcon(tool_icon("assistant"))
        self.viewport.marks.redraw()
        self.refresh()

    def build_preferences_dialog(self):
        dialog = PreferencesDialog(self)
        dialog.saved.connect(self._preferences_saved)
        return dialog

    def _open_preferences(self):
        self.build_preferences_dialog().exec()

    def _preferences_saved(self):
        sandbox.use_settings()  # how long a script may run
        self.single_triangle_action.setChecked(settings.get().single_triangle_picking)
        self.agent_panel.refresh_settings()
        self.apply_theme()

    def _build_menus(self):
        file_menu = self.menuBar().addMenu("File")
        self.new_action = QAction("New", self, shortcut=QKeySequence.New, triggered=lambda c=False: self.new_project())
        self.open_action = QAction("Open...", self, shortcut=QKeySequence.Open,
                                   triggered=lambda c=False: self._open_project_dialog())
        self.save_action = QAction("Save", self, shortcut=QKeySequence.Save, triggered=lambda c=False: self.save_project())
        self.save_as_action = QAction("Save as...", self, shortcut="Ctrl+Shift+S",
                                      triggered=lambda c=False: self._save_project_dialog())
        self.import_action = QAction("Import STL...", self, shortcut="Ctrl+Shift+I",
                                     triggered=lambda c=False: self._import_stl_dialog())
        self.export_action = QAction("Export...", self, shortcut="Ctrl+E",
                                     triggered=lambda c=False: self._export_dialog())
        self.save_picture_action = QAction("Save picture...", self,
                                           triggered=lambda c=False: self._save_picture_dialog())
        for action in (self.new_action, self.open_action, self.save_action, self.save_as_action):
            file_menu.addAction(action)
            self.addAction(action)
        file_menu.addSeparator()
        self.save_orbit_action = QAction("Save turning picture...", self,
                                         triggered=lambda c=False: self._save_orbit_dialog())
        for action in (self.import_action, self.export_action, self.save_picture_action, self.save_orbit_action):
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
        self.rename_action = QAction("Rename", self, shortcut="F2", triggered=lambda c=False: self._rename_selected())
        actions = (self.undo_action, self.redo_action, self.select_all_action, self.select_none_action,
                   self.invert_action, self.duplicate_action, self.delete_action, self.group_action,
                   self.ungroup_action, self.rename_action)
        for action in actions:
            edit.addAction(action)
            self.addAction(action)
        edit.addSeparator()
        self.center_action = QAction("Center on the origin", self, shortcut="C",
                                     toolTip="Move the selection so the middle of its box is at 0, 0, 0",
                                     triggered=lambda c=False: self._center_on_origin())
        self.center_axis_actions = {
            axis: QAction(f"Center on {axis.upper()} only", self,
                          triggered=lambda c=False, a=axis: self._center_on_origin(**{k: k == a for k in "xyz"}))
            for axis in "xyz"}
        self.lay_flat_action = QAction("Lay flat", self, toolTip="Turn the model so the selected face lies flat",
                                       triggered=lambda c=False: self._lay_flat())
        for action in (self.center_action, *self.center_axis_actions.values(), self.lay_flat_action):
            edit.addAction(action)
            self.addAction(action)
        edit.addSeparator()
        self.preferences_action = QAction("Preferences…", self, shortcut="Ctrl+,",
                                          triggered=lambda c=False: self._open_preferences())
        edit.addAction(self.preferences_action)
        self.addAction(self.preferences_action)
        shapes = self.menuBar().addMenu("Add")
        self.shape_actions = {}
        for kind, label in (("box", "Box"), ("sphere", "Sphere"), ("cylinder", "Cylinder"),
                            ("cone", "Cone"), ("pyramid", "Pyramid")):
            action = QAction(label, self, triggered=lambda c=False, k=kind: self._add_shape_from_menu(k))
            shapes.addAction(action)
            self.shape_actions[kind] = action
        self.add_text_action = QAction("Text...", self, triggered=lambda c=False: self.choose_tool("add_text"))
        shapes.addAction(self.add_text_action)
        shapes.addSeparator()
        self.add_plane_action = QAction("Plane...", self, triggered=lambda c=False: self._add_plane_dialog())
        shapes.addAction(self.add_plane_action)
        self.add_photo_action = QAction("Photo...", self, triggered=lambda c=False: self._add_photo_from_menu())
        shapes.addAction(self.add_photo_action)
        self.viewport.face_picked.connect(self._on_viewport_face_pick)
        self.viewport.face_missed.connect(
            lambda: self.statusBar().showMessage("No face under the pointer. Click on the surface of a model.", 4000))
        self.viewport.vertex_picked.connect(self._on_viewport_vertex_pick)
        self.viewport.edge_picked.connect(self._on_viewport_edge_pick)
        self.viewport.split_point_picked.connect(self.split_face_panel.add_point)
        self.viewport.split_point_missed.connect(self.split_face_panel.missed)
        self.viewport.edge_missed.connect(self._on_viewport_edge_missed)
        self.viewport.edge_loop_picked.connect(self._on_viewport_edge_loop_pick)
        self.viewport.vertex_missed.connect(self._on_viewport_vertex_missed)
        view = self.menuBar().addMenu("View")
        self.reset_view_action = QAction("Fit everything", self, shortcut="Home",
                                         triggered=lambda checked=False: self._fit_everything())
        view.addAction(self.reset_view_action)
        self.home_view_action = QAction("Reset view", self, triggered=lambda checked=False: self.viewport.reset_view())
        view.addAction(self.home_view_action)
        self.addAction(self.reset_view_action)
        self.fit_selection_action = QAction("Fit the view to the selection", self, shortcut="F",
                                            triggered=lambda checked=False: self._fit_selection())
        view.addAction(self.fit_selection_action)
        self.addAction(self.fit_selection_action)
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
        self._build_view_actions(view)
        self.wire_selection_action = QAction("Toggle wireframe for selection", self, shortcut="W",
                                             triggered=lambda checked=False: self._toggle_selection_wireframe())
        view.addAction(self.wire_selection_action)
        self.addAction(self.wire_selection_action)
        self.color_action = QAction("Set color…", self, shortcut="Ctrl+Shift+C",
                                    toolTip="Set the display color and opacity of the selected models",
                                    triggered=lambda checked=False: self.open_color_dialog())
        view.addAction(self.color_action)
        self.addAction(self.color_action)
        view.addSeparator()
        self.hide_action = QAction("Hide selection", self, shortcut="H", triggered=lambda c=False: self._hide_selection())
        self.show_only_action = QAction("Show only the selection", self, shortcut="Shift+H",
                                        triggered=lambda c=False: self._show_only_selection())
        self.show_all_action = QAction("Show all", self, shortcut="Alt+H", triggered=lambda c=False: self._show_all())
        for action in (self.hide_action, self.show_only_action, self.show_all_action):
            view.addAction(action)
            self.addAction(action)
        self.edit_photo_action = QAction("Edit photo…", self, triggered=lambda c=False: self._edit_photo())
        self.model_list.set_menu_actions({
            "photo": self.edit_photo_action,
            "rename": self.rename_action, "duplicate": self.duplicate_action, "show_only": self.show_only_action,
            "hide": self.hide_action, "wireframe": self.wire_selection_action, "color": self.color_action,
            "section": self.section_action, "flip_section": self.flip_section_action, "group": self.group_action,
            "ungroup": self.ungroup_action, "export": self.export_action, "delete": self.delete_action,
            "lay_flat": self.lay_flat_action})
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
        self.viewport.marks.changed.connect(self._marks_changed)
        self.assistant = Assistant(self)
        self.assistant_action = QAction("Let an assistant connect", self, checkable=True)
        self.assistant_action.setToolTip("Let an AI assistant on this computer work on the project open here. "
                                         "You see each change as it happens, and Ctrl+Z undoes it.")
        self.assistant_action.toggled.connect(self.assistant.set_enabled)
        tools.addAction(self.assistant_action)
        self.agent_panel = AgentPanel(self)
        self.agent_dock = QDockWidget("Assistant", self)
        self.agent_dock.setObjectName("assistant dock")
        self.agent_dock.setWidget(self.agent_panel)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.agent_dock)
        self.agent_dock.hide()
        self._assistant_opened = False  # until then its place cannot have changed, so there is nothing to save
        self.agent_dock.visibilityChanged.connect(self._assistant_shown)
        self.ask_assistant_action = self.agent_dock.toggleViewAction()
        self.ask_assistant_action.setText("Ask an assistant...")
        self.ask_assistant_action.setToolTip("Type what you want changed and Claude Code changes the project.")
        tools.addAction(self.ask_assistant_action)
        scripts = self.menuBar().addMenu("Scripts")
        self.run_script_menu = scripts.addMenu("Run script")
        self.new_script_action = QAction("New script...", self, triggered=lambda c=False: self.edit_script(None))
        scripts.addAction(self.new_script_action)
        self.edit_script_menu = scripts.addMenu("Edit script")
        self.delete_script_menu = scripts.addMenu("Delete script")
        self.import_script_action = QAction("Import script...", self,
                                            triggered=lambda c=False: self._import_script_dialog())
        scripts.addAction(self.import_script_action)
        self.export_script_menu = scripts.addMenu("Export script")
        scripts.aboutToShow.connect(self.refresh_script_menus)
        self.refresh_script_menus()
        help_menu = self.menuBar().addMenu("Help")
        self.command_search_action = QAction("Find a command…", self, shortcut="Ctrl+K",
                                             triggered=lambda c=False: self.open_command_search())
        help_menu.addAction(self.command_search_action)
        self.addAction(self.command_search_action)
        help_menu.addAction(QAction("Keyboard shortcuts", self, triggered=self._show_shortcuts))
        self.scripting_help_action = QAction("Scripting", self, triggered=lambda c=False: self.show_scripting_help())
        help_menu.addAction(self.scripting_help_action)
        from meshmaster.scripting_help import tutorial_paths, tutorial_title

        self.tutorials_menu = help_menu.addMenu("Tutorials")
        for path in tutorial_paths():
            action = QAction(tutorial_title(path), self, triggered=lambda c=False, p=path: self.show_tutorial(p))
            self.tutorials_menu.addAction(action)
        self.about_action = QAction("About MeshMaster", self, triggered=lambda c=False: self._show_about())
        help_menu.addAction(self.about_action)

    def _build_toolbar(self):
        """The toolbar is made of the window's own actions, so a button does exactly what its menu item does."""
        shading = QActionGroup(self)
        shading.setExclusionPolicy(QActionGroup.ExclusionPolicy.ExclusiveOptional)
        self.shaded_action = QAction("Shaded", self, checkable=True, toolTip="Show the selection shaded",
                                     triggered=lambda checked=False: self._set_selection_wireframe(False))
        self.wire_action = QAction("Wire", self, checkable=True, toolTip="Show the selection as a wireframe",
                                   triggered=lambda checked=False: self._set_selection_wireframe(True))
        for action in (self.shaded_action, self.wire_action):
            shading.addAction(action)
        for action in (self.shaded_action, self.wire_action, self.center_action, self.lay_flat_action):
            self.addAction(action)
        front, top, right = (self.view_actions[n] for n in ("front", "top", "right"))
        icons = {self.new_action: ("new", "New"), self.open_action: ("open", "Open"), self.save_action: ("save", "Save"),
                 self.undo_action: ("undo", "Undo"), self.redo_action: ("redo", "Redo"),
                 self.import_action: ("import", "Import"), self.export_action: ("export", "Export"),
                 self.center_action: ("center", "Center"), self.lay_flat_action: ("lay_flat", "Lay flat"),
                 self.group_action: ("group", "Group"), self.ungroup_action: ("ungroup", "Ungroup"),
                 self.shaded_action: ("shaded", "Shaded"), self.wire_action: ("wire", "Wire"),
                 front: ("front", "Front"), top: ("top", "Top"), right: ("right", "Right"),
                 self.reset_view_action: ("fit", "Fit")}
        for action, (name, text) in icons.items():
            action.setIcon(action_icon(name))
            action.setIconText(text)
        self.views_button = QToolButton()
        self.views_button.setText("Views")
        self.views_button.setToolTip("Go to a saved view")
        self.views_button.setPopupMode(QToolButton.InstantPopup)
        self.views_button.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.views_menu = QMenu(self.views_button)
        self.views_button.setMenu(self.views_menu)
        self._fill_views_menu()
        self.toolbar = QToolBar("Toolbar", self)
        self.toolbar.setObjectName("toolbar")  # saveState needs a name for everything it describes
        self.toolbar.setMovable(False)
        self.toolbar.setIconSize(QSize(20, 20))
        groups = ((self.new_action, self.open_action, self.save_action, self.undo_action, self.redo_action),
                  (self.import_action, self.export_action),
                  (self.center_action, self.lay_flat_action),
                  (self.group_action, self.ungroup_action),
                  (self.shaded_action, self.wire_action),
                  (front, top, right, self.reset_view_action))
        with_text = {self.import_action, self.export_action, self.center_action, self.lay_flat_action,
                     self.group_action, self.ungroup_action, self.shaded_action, self.wire_action,
                     front, top, right, self.reset_view_action}
        self.toolbar_actions = []
        for index, group in enumerate(groups):
            if index:
                self.toolbar.addSeparator()
            for action in group:
                self.toolbar.addAction(action)
                self.toolbar_actions.append(action)
                if action in with_text:
                    self.toolbar.widgetForAction(action).setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
                if action is right:
                    self.toolbar.addWidget(self.views_button)
        self.addToolBar(self.toolbar)

    # ---- section view and saved views

    def _build_view_actions(self, view):
        """The View menu's saved-view entries and the section view entries. The saved views themselves are
        rebuilt whenever the project's list changes (see _sync_saved_views)."""
        view.addSeparator()
        self.save_view_action = QAction("Save this view…", self, triggered=lambda c=False: self.save_view_dialog())
        self.manage_views_action = QAction("Manage saved views…", self,
                                           triggered=lambda c=False: self._manage_views_dialog())
        for action in (self.save_view_action, self.manage_views_action):
            view.addAction(action)
            self.addAction(action)
        self._view_menu = view
        self.saved_view_actions = []
        self._saved_view_key = None
        view.addSeparator()
        self.section_action = QAction("Section view", self, checkable=True,
                                      toolTip="Hide one side of the selected plane to look inside the models",
                                      triggered=lambda c=False: self._toggle_section())
        self.flip_section_action = QAction("Flip section side", self,
                                           triggered=lambda c=False: self._flip_section())
        self.section_caps_action = QAction("Cap the cut", self, checkable=True,
                                           toolTip="Cap where the section view cuts through a model",
                                           triggered=lambda on: self._set_section_caps(on))
        self.section_caps_action.setChecked(settings.get().section_caps)
        for action in (self.section_action, self.flip_section_action, self.section_caps_action):
            view.addAction(action)
            self.addAction(action)
        view.addSeparator()
        self._update_section_actions()

    def _section_target(self):
        """The plane the section view entries act on: the one selected plane, or else the plane that is the
        section now, so the section can be turned off or flipped without selecting its plane again."""
        planes = self.project.plane_selection
        if len(planes) == 1:
            return planes[0]
        return self.project.section_plane

    def _update_section_actions(self):
        plane = self._section_target()
        self.section_action.setEnabled(plane is not None)
        self.section_action.setChecked(plane is not None and plane.section != "off")
        self.flip_section_action.setEnabled(plane is not None and plane.section != "off")

    def _toggle_section(self):
        plane = self._section_target()
        if plane is not None:
            self.project.toggle_section(plane)
            self.refresh()

    def _set_section_caps(self, on):
        settings.update(section_caps=bool(on))
        self.section_caps_action.setChecked(bool(on))
        self.refresh()

    def _flip_section(self):
        plane = self._section_target()
        if plane is not None and plane.section != "off":
            self.project.flip_section(plane)
            self.refresh()

    def _fill_views_menu(self):
        self.views_menu.clear()
        for action in self.saved_view_actions:
            self.views_menu.addAction(action)
        if not self.saved_view_actions:
            self.views_menu.addAction("No saved views").setEnabled(False)
        self.views_menu.addSeparator()
        self.views_menu.addAction(self.save_view_action)
        self.views_menu.addAction(self.manage_views_action)

    def _sync_saved_views(self):
        """Make the View menu and the toolbar drop-down list the project's saved views, Alt+1 to Alt+9 for the
        first nine."""
        key = [v.name for v in self.project.views]
        if key == self._saved_view_key:
            return
        self._saved_view_key = key
        for action in self.saved_view_actions:
            self._view_menu.removeAction(action)
            self.removeAction(action)
            action.deleteLater()
        self.saved_view_actions = []
        for index, view in enumerate(self.project.views):
            action = QAction(view.name.replace("&", "&&"), self,
                             triggered=lambda c=False, i=index: self.go_to_view(i))
            if index < 9:
                action.setShortcut(f"Alt+{index + 1}")
            self._view_menu.insertAction(self.save_view_action, action)
            self.addAction(action)
            self.saved_view_actions.append(action)
        self._fill_views_menu()

    def save_view(self, name=None):
        """Keep the camera as it is now under a name (default "View N")."""
        view = self.viewport.camera_view(name or self.project.next_view_name())
        self.project.add_view(view)
        self.refresh()
        return view

    def save_view_dialog(self):
        default = self.project.next_view_name()
        name, ok = QInputDialog.getText(self, "Save this view", "Name for this view:", text=default)
        if ok:
            self.save_view(name.strip() or default)

    def go_to_view(self, index):
        """Bring the camera back to a saved view. Nothing else changes."""
        self.viewport.apply_camera_view(self.project.views[index])

    def build_manage_views_dialog(self):
        return ManageViewsDialog(self.project, self)

    def _manage_views_dialog(self):
        self.build_manage_views_dialog().exec()

    def _center_on_origin(self, x=True, y=True, z=True):
        try:
            self.project.center_on_origin(x=x, y=y, z=z)
        except ValueError as error:
            self.statusBar().showMessage(str(error), 4000)
            return
        self.refresh()

    def _lay_flat(self):
        try:
            self.project.lay_flat()
        except ValueError as error:
            self.statusBar().showMessage(str(error), 4000)
            return
        self.refresh()

    def open_command_search(self):
        """Ctrl+K: the popup that finds a command by name. Returns it (not modal)."""
        self._command_search = CommandSearch(self)
        self._command_search.show_over(self)
        return self._command_search

    def _fit_selection(self):
        """F: bring the selection (its models and planes) into view; with nothing selected, fit everything."""
        try:
            center, size = self.project.selection_extent()
        except ValueError:
            self._fit_everything()
            return
        self.viewport.fit_bounds(center - size / 2, center + size / 2)

    def _fit_everything(self):
        """Home: bring every shown model and plane into view, keeping the direction the camera looks from."""
        points = [m.mesh.vertices for m in self.project.models if not m.hidden and len(m.mesh.vertices)]
        points += [p.extent_points for p in self.project.planes if not p.hidden]
        if not points:
            self.viewport.reset_view()
            return
        everything = np.vstack([np.asarray(p, dtype=float) for p in points])
        self.viewport.fit_bounds(everything.min(axis=0), everything.max(axis=0))

    def _after_drag(self):
        handles = self.viewport.gizmo
        if handles.last_error:  # a push, pull or reshape that could not be made
            self.statusBar().showMessage(handles.last_error, 6000)
            handles.last_error = ""
        self.refresh()

    # ---- the pivot for Rotate and Scale ---------------------------------------

    def _pivot_choice_changed(self, kind):
        self.viewport.waiting_for_pivot = kind == "picked" and self.pivot.waiting
        self.viewport.show_gizmo()

    def _on_pivot_picked(self, point, what):
        self.pivot.set_picked(point, what)
        self.viewport.waiting_for_pivot = False
        self.transform_panel.show_pivot()
        self.viewport.show_gizmo()

    def _reset_pivot(self):
        if self.pivot.kind == "middle" and not self.pivot.waiting:
            return
        self.pivot.reset()
        self.viewport.waiting_for_pivot = False
        self.transform_panel.show_pivot()

    # ---- tools -------------------------------------------------------------

    def active_tool(self):
        return self._tool

    def choose_tool(self, name):
        """Make `name` the active tool: its rail button is checked, the right panel shows only its page, and the
        view shows its handles (Move, Rotate and Scale) or none."""
        tool = BY_NAME[name]
        if self._tool == "script" and name != "script" and not self.script_panel.confirm_leave():
            self.tool_rail.set_checked("script")  # the code has changes that were not saved: stay
            return
        self._tool = name
        self.viewport.marks.set_on(False)  # a tool needs the mouse
        self.tool_rail.set_checked(name)
        self.tool_rail_scroll.show_tool(name)
        page = self._tool_pages[name]
        page.title.setText(tool.label)
        page.cancel_button.setVisible(name != "select")
        page.cancel_button.setText("Close" if name == "script" else "Cancel")
        self.tool_stack.setCurrentWidget(page)
        if tool.handles in ("move", "rotate", "scale"):
            self.transform_panel.set_mode(tool.handles)
        self.gizmo.set_mode(None)  # the handles that are not in use show nothing
        self.viewport.gizmo = self.reshape_handles if name == "reshape" else self.gizmo
        if name == "reshape":
            self.reshape_settings.reset_amount()
            self.reshape_panel.show_settings()
        self.viewport.set_handles(tool.handles)
        self.viewport.click_picks_faces = name in ("measure", "push_pull")  # a click picks a face
        self.viewport.click_picks_edges = name == "chamfer"  # a click picks an edge of a solid
        self.viewport.click_picks_split_points = name == "split_face"  # a click gives a point on an outline
        if name != "split_face":
            self.split_face_panel.clear()
        if name != "add_plane":
            self.plane_panel.leave()
        if name != "chamfer" and self.project.edge_selection:
            self.project.selected.clear(kinds={"edge"})  # edges are picked for this tool only
            self.refresh()
        if name not in ("rotate", "scale"):
            self.viewport.waiting_for_pivot = False  # a pick for the pivot only happens on those pages
        self.array_panel.preview_paused = False
        self.reduce_panel.preview_paused = False
        self.decrease_panel.preview_paused = False
        self.text_panel.preview_paused = False
        self._show_previews()
        self._update_status()

    def _show_previews(self):
        """Draw the preview of the open tool (Array, Reduce, Decrease or Text), or take any preview away."""
        if self._tool == "array":
            self._show_array_preview()
        elif self._tool == "reduce":
            self._show_reduce_preview()
        elif self._tool == "decrease":
            self._show_decrease_preview()
        elif self._tool == "add_text":
            self._show_text_preview()
        elif self._tool == "reshape":
            self._show_reshape_preview()
        elif self._tool == "add_plane":
            self.viewport.clear_array_preview()
            self.photo_panel.show_preview()
        else:
            self.viewport.clear_array_preview()

    def _show_reshape_preview(self):
        """While the Reshape tool is open, the selection as the amount in the panel would leave it."""
        if self._tool == "reshape":
            self.viewport.show_reshape_preview(self.reshape_settings.preview())
            self.viewport.show_gizmo()

    def _show_text_preview(self):
        """While the Add text tool is open, the letters as they would be added, see-through with their edges."""
        panel = self.text_panel
        if self._tool != "add_text" or panel.preview_paused:
            self.viewport.clear_array_preview()
            return
        mesh = panel.lettering()
        self.viewport.show_mesh_preview([mesh] if mesh is not None else [])

    def _show_array_preview(self):
        """While the Array tool is open, wireframe copies where the array would put them, and its axis."""
        panel = self.array_panel
        if self._tool != "array" or panel.preview_paused:
            if self.viewport.array_preview_count() or self.viewport.array_axis_shown():
                self.viewport.clear_array_preview()
            return
        self.viewport.show_array_preview(self.project.selection, panel.layout())

    def _show_reduce_preview(self):
        """While the Reduce tool is open, wireframe drawings of the models as they would be reduced."""
        panel = self.reduce_panel
        panel.update_enabled()
        if self._tool != "reduce" or panel.preview_paused:
            self.viewport.clear_array_preview()
            return
        reduced = panel.reduced_meshes()
        self.viewport.show_mesh_preview([mesh for _, mesh in reduced], originals=[m for m, _ in reduced])

    def _run_stoppable(self, work):
        """Do a tool's long work on another thread, behind a box with a Stop button that ends it."""
        def stoppable():
            with sandbox.stoppable():
                return work()
        return background.run(self, stoppable, self.project, "Filling the creases")

    def _show_decrease_preview(self):
        """While the Decrease tool is open, the models with their creases filled, once that has been worked out."""
        panel = self.decrease_panel
        panel.update_enabled()
        if self._tool != "decrease" or panel.preview_paused:
            panel.stop_preview()
            self.viewport.clear_array_preview()
            return
        models, mesh = panel.preview()
        if mesh is None:
            self.viewport.clear_array_preview()
            return
        color = [c / 255 for c in models[0].color] if models[0].color else (0.55, 0.75, 1.0)
        self.viewport.show_mesh_preview([mesh], originals=models, opacity=1.0, lines=0.0, color=color)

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

    def _set_title(self):
        self.setWindowTitle(f"MeshMaster - {Path(self._path).name}" if self._path else "MeshMaster")

    def _replace_project(self, new):
        """Work on a different project from now on (New and Open). Everything holding the project is handed
        the new one, and the window stops listening to the old one."""
        self._stop_listening()
        old, self.project = self.project, new
        # Everything the window keeps that works on the old project, found rather than listed, so a part
        # added later cannot be left working on a project that is no longer shown.
        for holder in list(vars(self).values()):
            if holder is not self and getattr(holder, "project", None) is old:
                holder.project = new
        self._listen()
        self.viewport.marks.clear()  # they were about the old project
        self.model_list.reset()
        self.script_panel.reset()
        self.refresh()

    def _listen(self):
        self._stop_listening = self.project.subscribe(self._on_project_changed)

    # ---- files dropped on the window ------------------------------------------

    DROPPABLE = (".stl", ".meshmaster")

    def _dropped_paths(self, mime):
        if not mime.hasUrls():
            return []
        paths = [url.toLocalFile() for url in mime.urls() if url.isLocalFile()]
        return [p for p in paths if p.lower().endswith(self.DROPPABLE)]

    def dragEnterEvent(self, event):
        if self._dropped_paths(event.mimeData()):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        self.dragEnterEvent(event)

    def dropEvent(self, event):
        """STL files are imported, all at once; a project file is opened (after asking about unsaved work)."""
        paths = self._dropped_paths(event.mimeData())
        if not paths:
            event.ignore()
            return
        event.acceptProposedAction()
        projects = [p for p in paths if p.lower().endswith(self.PROJECT_SUFFIX)]
        stls = [p for p in paths if p.lower().endswith(".stl")]
        if projects:
            if self._resolve_unsaved():
                self._run_file_action(lambda: self.open_project_from(projects[0]))
            return
        self.import_stl_files(stls)

    def _on_project_changed(self, what):
        """A change the window did not make itself (a script, a panel, undo) still shows: the window waits
        until the change is over, then refreshes once however many notices came."""
        self._update_section_actions()  # at once: a menu built before the refresh must be right
        if "selection" in what:
            self._reset_pivot()  # a pivot does not stick to a new selection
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
            self._save_assistant_place()
            self.agent_panel.close_session()
            self.assistant.set_enabled(False)
            self._cancel_boolean()  # only once the window is really closing
            event.accept()
        else:
            event.ignore()

    # ---- booleans in the background ----------------------------------------

    BOOLEAN_LABELS = {"union": "union", "intersection": "intersection", "difference": "subtraction"}

    def _run_boolean(self, operation, keep_originals=False, base=None, on_error=None, color_from=None):
        """Check, then combine in a worker process while a busy dialog with a Cancel button is shown.
        Problems are passed to on_error (the panel shows them in its own status line)."""
        try:
            plan = self.project.plan_boolean(operation, keep_originals=keep_originals, base=base,
                                             color_from=color_from)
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

    def refresh_script_menus(self):
        """List the project's scripts in the Run and Export menus."""
        for menu, handler in ((self.run_script_menu, self.run_script), (self.export_script_menu, self.export_script),
                              (self.edit_script_menu, self.edit_script),
                              (self.delete_script_menu, self.delete_script)):
            menu.clear()
            for name in self.project.scripts:
                menu.addAction(QAction(name, menu, triggered=lambda c=False, n=name, h=handler: h(n)))
            menu.menuAction().setEnabled(bool(self.project.scripts))

    def edit_script(self, name):
        """Open the Script tool on a stored script, or (name None) on a new one."""
        if self._tool == "script" and not self.script_panel.confirm_leave():
            return  # the code being edited has unsaved changes, and the person chose to keep them
        self.choose_tool("script")
        self.script_panel.open_script(name)

    def delete_script(self, name):
        answer = QMessageBox.question(self, "Delete script", f"Delete the script {name!r} from this project?",
                                      QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer == QMessageBox.Yes:
            self.project.remove_script(name)
            self.refresh_script_menus()

    def run_script(self, name):
        """Run a stored script as one undo step. A script that fails changes nothing, and the window says why."""
        try:
            background.run(self, lambda: self.project.run_script(name), self.project)
        except Exception as error:
            QMessageBox.warning(self, "MeshMaster", f"The script {name!r} failed and changed nothing:\n\n"
                                                    f"{type(error).__name__}: {error}")
            return
        self.refresh()

    def _import_script_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import script", "", "Python scripts (*.py);;All files (*)")
        if not path:
            return
        try:
            name = self.project.import_script(path)
        except (OSError, UnicodeDecodeError) as error:
            QMessageBox.warning(self, "MeshMaster", f"That script could not be read: {error}")
            return
        self.refresh_script_menus()
        self.edit_script(name)  # open it in the Script tool, ready to read and run

    def export_script(self, name):
        """Write a stored script as a standalone .py file; it opens this project's saved file when there is one."""
        path, _ = QFileDialog.getSaveFileName(self, "Export script", f"{name.replace(' ', '_')}.py",
                                              "Python scripts (*.py)")
        if not path:
            return
        try:
            self.project.export_script(name, path, project_path=self._path)
        except OSError as error:
            QMessageBox.warning(self, "MeshMaster", f"The script could not be written: {error}")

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

    def show_tutorial(self, path):
        """A tutorial in a window of its own. Each one has its own window, and asking again brings it forward."""
        from meshmaster.scripting_help import GuideWindow, TUTORIALS, page_text, tutorial_title

        windows = self.__dict__.setdefault("_tutorial_windows", {})
        if path not in windows:
            windows[path] = GuideWindow(tutorial_title(path), page_text(path, "The tutorial could not be read."),
                                        TUTORIALS, self)
        windows[path].show()
        windows[path].raise_()
        return windows[path]

    def show_scripting_help(self):
        """The scripting guide, in a window of its own. One window: asking again brings it forward."""
        from meshmaster.scripting_help import ScriptingHelp

        if getattr(self, "_scripting_help", None) is None:
            self._scripting_help = ScriptingHelp(self)
        self._scripting_help.show()
        self._scripting_help.raise_()
        return self._scripting_help

    def _show_about(self):
        self.build_about_dialog().exec()

    def new_project(self):
        if not self._resolve_unsaved():
            return
        self._replace_project(Project.new())
        self._path = None
        self.project.script_folder = None
        self._set_title()

    def save_project_to(self, path):
        if not path.endswith(self.PROJECT_SUFFIX):
            path += self.PROJECT_SUFFIX
        self.project.camera = self.viewport.camera_view()  # open again looking where it was left
        self.project.save(path)
        self._path = path
        self.project.script_folder = Path(path).resolve().parent  # scripts may use files in the project's folder
        self._set_title()

    def save_project(self):
        if self._path:
            self.save_project_to(self._path)
        else:
            self._save_project_dialog()

    def open_project_from(self, path):
        self._replace_project(Project.open(path))
        self._path = path
        self.project.script_folder = Path(path).resolve().parent
        self._set_title()
        if self.project.camera is not None:
            self.viewport.apply_camera_view(self.project.camera)

    def import_stl_from(self, path, unit):
        model = self.project.load_stl(path, unit)
        self.project.select([model])
        self.refresh()

    def export_selection_to(self, path, binary=True, unit=None, file_type="stl", together=True):
        if file_type == "3mf":
            self.project.export_3mf(path, together=together)
        elif file_type == "glb":
            self.project.export_glb(path)
        else:
            self.project.export_stl(path, binary=binary, unit=unit)

    STL_UNITS = ["millimeter", "centimeter", "inch"]  # millimeter first: STL carries no unit and programs usually read the numbers as millimeters

    def export_each_to(self, folder, keep_groups=True, binary=True, unit=None, file_type="stl", together=True):
        self.project.export_selection_separately(folder, binary=binary, keep_groups=keep_groups, unit=unit,
                                                 file_type=file_type, together=together)

    def set_project_unit(self, unit):
        """Change the project unit; the models are rescaled to keep their size."""
        if unit != self.project.unit:
            self._run_file_action(lambda: self.project.set_unit(unit))
            self.refresh()

    def _project_unit_dialog(self):
        units = list(self.STL_UNITS)
        current = units.index(self.project.unit) if self.project.unit in units else 0
        unit, ok = QInputDialog.getItem(self, "Project unit",
                                        "Unit the project is in (models are rescaled to keep their size):",
                                        units, current, False)
        if ok:
            self.set_project_unit(unit)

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

    def _save_picture_dialog(self):
        """Save the 3D view as it looks now (same camera and colors) as a PNG."""
        path, _ = QFileDialog.getSaveFileName(self, "Save picture", "", "Picture (*.png)")
        if path:
            if not path.lower().endswith(".png"):
                path += ".png"
            self._run_file_action(lambda: self.viewport.screenshot(path))

    _orbit_choices = None  # the last answers, for as long as the program runs

    def build_orbit_dialog(self):
        return OrbitDialog(self, self._orbit_choices)

    def _save_orbit_dialog(self):
        """Save an animated GIF of the turning model: ask how it should turn, then where to write it."""
        if not any(m.visible for m in self.project.models):
            QMessageBox.warning(self, "MeshMaster", "There is nothing to draw: the project has no shown models.")
            return
        dialog = self.build_orbit_dialog()
        if not dialog.exec():
            return
        self._orbit_choices = dialog.choices()
        given = dialog.settings()
        path, _ = QFileDialog.getSaveFileName(self, "Save turning picture", "", "Animated picture (*.gif)")
        if path:
            if not path.lower().endswith(".gif"):
                path += ".gif"
            self._run_file_action(lambda: save_orbit(self, path, given))

    def build_export_dialog(self):
        return ExportDialog(self)

    def build_import_dialog(self, path, mesh, other_files=0):
        return ImportDialog(path, mesh, self.project.unit, other_files, self)

    def _export_dialog(self):
        if not self.project.selection:
            QMessageBox.warning(self, "MeshMaster", "Select the models to export first.")
            return
        self.build_export_dialog().exec()

    def _import_stl_dialog(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Import STL", "", "STL files (*.stl)")
        if paths:
            self.import_stl_files(paths)

    def import_stl_files(self, paths):
        """Import each file, asking the unit when the settings say to. The first answer can serve the rest."""
        imported, shared_unit = [], None
        for index, path in enumerate(paths):
            try:
                mesh = self.project.read_stl(path)
            except (ValueError, OSError) as error:
                QMessageBox.warning(self, "MeshMaster", str(error))
                continue
            unit = settings.get().import_unit
            if unit == "ask":
                unit = shared_unit
            if unit is None or unit == "ask":
                dialog = self.build_import_dialog(path, mesh, len(paths) - index - 1 if index == 0 else 0)
                if not dialog.exec():
                    break
                unit = dialog.selected_unit()
                if dialog.use_for_other_files:
                    shared_unit = unit
            self._run_file_action(lambda: imported.append(self.project.add_stl_mesh(mesh, Path(path).stem, unit)))
        if imported:
            self.project.select(imported)
            self.refresh()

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
                self.project.select()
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
        if self.viewport.marks.selected:  # never at the same time as models (see _refresh)
            self.viewport.marks.remove(self.viewport.marks.selected)
            return
        if not self.project.selection and not self.project.plane_selection:
            return
        if self._selection_is_active_group() and not self.project.plane_selection:
            self.project.delete(self._active_group)
        else:
            self.project.delete()
        self._active_group = None
        self.refresh()

    def _duplicate(self):
        if not self.project.selection and not self.project.plane_selection:
            return
        if self._selection_is_active_group() and not self.project.plane_selection:
            self._active_group = self.project.duplicate(self._active_group)[-1]  # the new group is the last made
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
            self.project.ungroup()
        else:
            return
        self._active_group = None
        self.refresh()

    def rename_row(self, index, name):
        self.model_list.rename_row(index, name)

    # ---- test-facing helpers and row access ------------------------------

    @property
    def _active_group(self):
        """The group whose row was clicked and whose members are the whole selection, if any."""
        return self.model_list.active_group

    @_active_group.setter
    def _active_group(self, group):
        self.model_list.active_group = group

    def model_rows(self):
        return self.model_list.row_names()

    def row_kinds(self):
        return self.model_list.row_kinds()

    def row_selected_states(self):
        return self.model_list.row_selected_states()

    def row_eye_open_states(self):
        return self.model_list.row_eye_open_states()

    def row_eye(self, index):
        return self.model_list.row_eye(index)

    def click_row(self, index, modifiers=Qt.NoModifier):
        """What a mouse click on a row of the list does."""
        self.model_list.click_row(index, modifiers)

    def plane_list_texts(self):
        return self.model_list.plane_row_names()

    def toggle_planes_collapsed(self):
        self.model_list.toggle_planes_collapsed()

    def _rename_selected(self):
        self.model_list.rename_selected()

    def _hide_selection(self):
        """Hide the selected models and planes. Hiding is display only, never an undo step."""
        self.model_list.set_hidden(list(self.project.selection), list(self.project.plane_selection), True)
        self.refresh()

    def _show_only_selection(self):
        """Show the selected models and planes and hide every other one."""
        if not self.project.selection and not self.project.plane_selection:
            return
        models = {id(m) for m in self.project.selection}
        planes = {id(p) for p in self.project.plane_selection}
        shown = [m for m in self.project.models if id(m) in models]
        hidden = [m for m in self.project.models if id(m) not in models]
        self.model_list.set_hidden(shown, [p for p in self.project.planes if id(p) in planes], False)
        self.model_list.set_hidden(hidden, [p for p in self.project.planes if id(p) not in planes], True)
        self.refresh()

    def _show_all(self):
        self.model_list.set_hidden(self.project.models, self.project.planes, False)
        self.refresh()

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

    def _show_split_points(self):
        self.viewport.show_split_points([point for _, point, _ in self.split_face_panel.points()])

    def _show_photo_points(self):
        """While two points are being picked on a photo, clicks go to it, and the points show on it."""
        self.viewport.click_picks_photo_points = self.photo_panel.picking_on()
        self.viewport.show_photo_points(self.photo_panel.shown_points())

    def _on_viewport_edge_pick(self, model, index, add):
        self.project.select_edge(model, index, add=add)
        self.refresh()

    def _on_viewport_edge_loop_pick(self, model, index, add):
        self.project.select_edge_loop(model, edge=index, add=add)
        self.refresh()

    def _on_viewport_edge_missed(self, add):
        if not add:
            self.project.selected.clear(kinds={"edge"})
            self.refresh()
        if self.project.section_plane is not None:
            self.chamfer_panel.missed_with_section()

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
        self._show_requested_views()

    def _show_requested_views(self):
        """Show the views a script asked for with set_view, in order."""
        for name in self.project.take_view_requests():
            if name == "fit":
                self._fit_everything()
            elif name == "fit selection":
                self._fit_selection()
            elif name in STANDARD_VIEWS:
                self.viewport.standard_view(name)
            else:
                view = next((v for v in self.project.views if v.name == name), None)
                if view is not None:
                    self.viewport.apply_camera_view(view)

    def _refresh(self):
        self.viewport.show_face_selection(self.project.face_selection)
        self.viewport.show_vertex_selection(self.project.vertex_selection)
        self.viewport.show_edge_selection(self.project.edge_selection)
        measurement = self.project.measurement()
        self.viewport.show_measurement(measurement, UNIT_SHORT.get(self.project.unit, ""))
        self.viewport.show_gizmo()
        self.measure_hint.setText(measure_status(measurement, UNIT_SHORT.get(self.project.unit, "")))
        self.measure_panel.setText(self._measure_page_text(measurement))
        self._syncing = True
        try:
            # Rebuild the base picker first, so it never points at a model from before an undo.
            self.boolean_panel.update_enabled()
            base, kept, cut = self.boolean_panel.subtract_roles()
            if self.project.selection or self.project.plane_selection:
                self.viewport.marks.select([])  # so that Delete means what was chosen last
            self.model_list.refresh(base=base, cut=cut)
            self.transform_panel.update_enabled()
            self.split_panel.update_enabled()
            self.mirror_panel.update_enabled()
            self.shape_panel.update_enabled()
            self.text_panel.update_enabled()
            self.plane_panel.update_enabled()
            self.push_pull_panel.update_enabled()
            self.chamfer_panel.update_enabled()
            if self._tool == "reshape":  # which ends there are to name depends on what is selected
                self.reshape_panel.show_settings()
            self.split_face_panel.update_enabled()
            self.array_panel.update_enabled()
            self.reduce_panel.update_enabled()
            self.decrease_panel.update_enabled()
            self.script_panel.update_enabled()
            self._update_section_actions()
            self._sync_saved_views()
            self._update_status()
            self.viewport.show_project(self.project, kept=kept, cut=cut)
            self._show_previews()
            self.viewport.marks.set_available(bool(self.project.models or self.project.planes))
            self.viewport.marks.bar.update_from(self.viewport.marks)  # a photo may have been shown or hidden
            self.empty_view.setVisible(not self.project.models and not self.project.planes)
            self.empty_view.fit_parent()
        finally:
            self._syncing = False

    def _add_shape_from_menu(self, kind):
        self.project.add_shape(kind)
        self.refresh()

    def _edit_photo(self):
        """Show the settings of the photo on the selected plane, or get ready to put one on it."""
        self.choose_tool("add_plane")
        if self.active_tool() == "add_plane" and not self.plane_panel.editing():
            self.plane_panel.start_photo()

    def _add_photo_from_menu(self):
        self.choose_tool("add_plane")
        if self.active_tool() == "add_plane":  # a script with changes can keep its page open
            self.plane_panel.start_photo()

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

    def _on_viewport_plane_pick(self, plane, additive):
        self.project.pick(plane, add=additive)
        self.refresh()

    def _on_viewport_plane_shift_pick(self, plane, additive):
        if self._tool == "measure" and not additive:
            additive = self._start_measuring_again()
        self.project.shift_pick_plane(plane, add=additive)
        self.refresh()

    def status_text(self):
        return self._status_label.text()

    def _update_status(self):
        summary = summarize(self.project, warn_mb=settings.get().size_warning_mb)
        self._status_label.setText(self._status_hint())
        self._selection_label.setText(format_status(summary))
        self._selection_label.setStyleSheet(theme.error_style() if summary["over_warning"] else theme.text_style())
        self.unit_button.setText(f"{UNIT_NAMES[self.project.unit]} ▾")
        for unit, action in self.unit_actions.items():
            action.setChecked(unit == self.project.unit)
        self.facts_card.show_facts(facts_for(self.project))
        models = list(self.project.selection)
        movable = bool(models) or bool(self.project.movable_planes())
        for action in (self.center_action, *self.center_axis_actions.values()):
            action.setEnabled(movable)
        planes = self.project.plane_selection
        self.edit_photo_action.setEnabled(len(planes) == 1)
        text = BY_NAME["select"].hint
        if len(planes) == 1 and planes[0].photo is not None:
            text += '<br><br>The selected plane shows a photo. <a href="photo">Edit photo…</a>'
        self.select_panel.setText(text)
        self.lay_flat_action.setEnabled(len(self.project.face_selection) == 1)
        self.color_action.setEnabled(bool(models))
        for action, wire in ((self.shaded_action, False), (self.wire_action, True)):
            action.setEnabled(bool(models))
            action.setChecked(bool(models) and all(m.wireframe == wire for m in models))

    def _set_selection_wireframe(self, on):
        """Show the selected models as a wireframe (on) or shaded (off)."""
        for model in list(self.project.selection):
            self.project.set_appearance(model, wireframe=on)
        self.refresh()

    def open_color_dialog(self):
        """Ask for a color and opacity for the selected models, and set them on OK. 3MF exports carry the color,
        GLB exports both."""
        models = list(self.project.selection)
        if not models:
            return
        self.color_dialog = ColorDialog(models, self)
        try:
            if self.color_dialog.exec() == QDialog.Accepted:
                self.apply_color(models, self.color_dialog.changes())
        finally:
            self.color_dialog = None

    def apply_color(self, models, changes):
        """Set the color and opacity in `changes` (see ColorDialog.changes) on `models`."""
        if changes and models:
            self.project.set_appearance(models, **changes)
            self.refresh()

    def _toggle_selection_wireframe(self):
        """The selected models go to wireframe, unless they all are already, in which case they go back to shaded."""
        models = list(self.project.selection)
        if models:
            self._set_selection_wireframe(not all(m.wireframe for m in models))
