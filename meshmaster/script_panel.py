"""The Script tool: write, run, save and debug a script on the right of the window. It stays up while you work:
run it, look at the result, undo, change the code, run again. A list of every call is below the code."""
from PySide6.QtCore import QEvent, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFontDatabase, QKeySequence, QPainter, QTextCursor
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox,
                               QPlainTextEdit, QPushButton, QScrollArea, QTreeWidget, QTreeWidgetItem, QWidget)

from meshmaster import background, script_help, theme
from meshmaster.operation_panels import _Panel
from meshmaster.sandbox import ScriptRejected
from meshmaster.project import error_line

NEW = "(new script)"
INDENT_WIDTH = 4
INDENT = " " * INDENT_WIDTH
STARTER = """# Python, run with `project` ready to use. Every length is in the project's unit.
# For example:
#   box = project.add_shape("box", size=(40, 20, 20))
#   project.select([box])
#   project.translate(x=10)
# Every call is in the list below. A whole run is one undo step.
"""


class _Gutter(QWidget):
    """The strip of line numbers beside the code."""

    def __init__(self, editor):
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self):
        return QSize(self._editor.line_number_width(), 0)

    def paintEvent(self, event):
        self._editor.paint_line_numbers(event)


class CodeEdit(QPlainTextEdit):
    """The code. Typed letters and Enter go to the text, not to the tool keys; Esc does not leave the tool (the
    Close button does); Ctrl+Z undoes typing, and the project's undo once there is no typing left to undo."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.line_number_area = _Gutter(self)
        self.blockCountChanged.connect(lambda _n: self._update_margin())
        self.updateRequest.connect(self._scroll_gutter)
        self._update_margin()

    def line_number_width(self):
        digits = max(2, len(str(max(1, self.blockCount()))))
        return 12 + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_margin(self):
        self.setViewportMargins(self.line_number_width(), 0, 0, 0)

    def _scroll_gutter(self, rect, dy):
        if dy:
            self.line_number_area.scroll(0, dy)
        else:
            self.line_number_area.update(0, rect.y(), self.line_number_area.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_margin()

    def setFont(self, font):
        super().setFont(font)
        self._update_margin()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        area = self.contentsRect()
        self.line_number_area.setGeometry(QRect(area.left(), area.top(), self.line_number_width(), area.height()))

    def paint_line_numbers(self, event):
        painter = QPainter(self.line_number_area)
        palette = self.palette()
        painter.fillRect(event.rect(), palette.alternateBase().color())
        painter.setPen(QColor(palette.placeholderText().color()))
        block = self.firstVisibleBlock()
        number = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        height = self.fontMetrics().height()
        while block.isValid() and top <= event.rect().bottom():
            bottom = top + round(self.blockBoundingRect(block).height())
            if block.isVisible() and bottom >= event.rect().top():
                painter.drawText(0, top, self.line_number_area.width() - 6, height, Qt.AlignRight, str(number + 1))
            block, top, number = block.next(), bottom, number + 1

    def event(self, event):
        if event.type() == QEvent.ShortcutOverride:
            if event.key() == Qt.Key_Escape:
                event.accept()
                return True
            if event.matches(QKeySequence.Undo) and not self.document().isUndoAvailable():
                event.ignore()
                return True
        return super().event(event)

    def keyPressEvent(self, event):
        key, plain = event.key(), event.modifiers() in (Qt.NoModifier, Qt.KeypadModifier)
        if key == Qt.Key_Escape:
            event.accept()
            return
        if plain and key in (Qt.Key_Return, Qt.Key_Enter):
            self._new_line()
            return
        if plain and key == Qt.Key_Tab:
            self._tab()
            return
        if plain and key == Qt.Key_Backspace and self._in_indent():
            self._back_one_level()
            return
        super().keyPressEvent(event)

    # ---- indenting: four spaces, kept from line to line, one more after a line that ends in a colon

    def _before_cursor(self):
        cursor = self.textCursor()
        return cursor.block().text()[:cursor.positionInBlock()]

    def _new_line(self):
        line = self._before_cursor()
        indent = line[:len(line) - len(line.lstrip(" \t"))]
        code = line.split("#")[0].rstrip() if not line.lstrip().startswith("#") else ""
        if code.endswith(":"):
            indent += INDENT
        self.textCursor().insertText("\n" + indent)
        self.ensureCursorVisible()

    def _tab(self):
        column = len(self._before_cursor().expandtabs(4))
        self.textCursor().insertText(" " * (INDENT_WIDTH - column % INDENT_WIDTH))

    def _in_indent(self):
        line = self._before_cursor()
        return bool(line) and not line.strip() and not self.textCursor().hasSelection()

    def _back_one_level(self):
        cursor = self.textCursor()
        remove = len(self._before_cursor()) % INDENT_WIDTH or INDENT_WIDTH
        cursor.movePosition(QTextCursor.Left, QTextCursor.KeepAnchor, remove)
        cursor.removeSelectedText()


class EnterField(QLineEdit):
    """A one-line box whose Enter and Esc stay in it, instead of going to the window's shortcuts (which would
    run the tool or leave it)."""

    def event(self, event):
        if event.type() == QEvent.ShortcutOverride and event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape):
            event.accept()
            return True
        return super().event(event)


class OutputBox(QPlainTextEdit):
    """What a run printed, or said: read-only, a few lines high, and it scrolls."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFrameShape(QFrame.StyledPanel)
        self.setMaximumHeight(110)
        self.setMinimumHeight(70)
        self.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)  # a bar that is always there shows it can scroll
        self.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))

    def setText(self, text):
        self.setPlainText(text)
        self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())  # the newest output is in view

    def text(self):
        return self.toPlainText()


class LineHistory(EnterField):
    """A one-line box that remembers what was run: Up goes back through the lines, Down forward."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._history = []
        self._at = 0

    def remember(self, line):
        if line and (not self._history or self._history[-1] != line):
            self._history.append(line)
        self._at = len(self._history)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Up and self._history:
            self._at = max(0, self._at - 1)
            self.setText(self._history[self._at])
        elif event.key() == Qt.Key_Down and self._history:
            self._at = min(len(self._history), self._at + 1)
            self.setText(self._history[self._at] if self._at < len(self._history) else "")
        else:
            super().keyPressEvent(event)


class ScriptPanel(_Panel):
    def __init__(self, project, on_change, parent=None):
        super().__init__("Script", parent)
        self.project = project
        self._on_change = on_change
        self.current = None  # the stored script being edited; None for a new one
        self._loaded = STARTER  # the text as stored (or the starter), to tell whether it has been changed
        self._populating = False

        self.chooser = QComboBox()
        self.chooser.currentIndexChanged.connect(self._chosen)
        self.layout_.addWidget(self.chooser)

        self.editor = CodeEdit()
        self.editor.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.editor.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.editor.setTabStopDistance(4 * self.editor.fontMetrics().horizontalAdvance(" "))
        self.editor.setMinimumHeight(230)
        self.editor.setPlainText(STARTER)
        self.layout_.addWidget(self.editor, 1)

        row = QHBoxLayout()
        self.run_button = QPushButton("Run")  # here as well as at the foot of the page: the foot can be scrolled out of sight
        self.run_button.setToolTip("Run the code as one undo step")
        row.addWidget(self.run_button)
        self.save_button = QPushButton("Save")
        self.save_as_button = QPushButton("Save as...")
        self.undo_button = QPushButton("Undo")
        self.save_button.setToolTip("Keep the script in the project")
        self.save_as_button.setToolTip("Keep the script in the project under another name")
        self.undo_button.setToolTip("Take back the last thing done to the project, such as a run")
        for button in (self.save_button, self.save_as_button, self.undo_button):
            row.addWidget(button)
        row.addStretch(1)
        self.layout_.addLayout(row)
        self.save_button.clicked.connect(lambda _c=False: self.save())
        self.save_as_button.clicked.connect(lambda _c=False: self.save_as())
        self.undo_button.clicked.connect(lambda _c=False: self._undo())

        self.line_input = LineHistory()
        self.line_input.setPlaceholderText("Run one line, e.g. project.find()   (Enter; Up and Down for earlier lines)")
        self.line_input.setToolTip("Type one line of code and press Enter. A value, such as project.find(), is shown "
                                   "below. Each line is one undo step.")
        self.line_input.returnPressed.connect(self.run_line)
        self.layout_.addWidget(self.line_input)

        self.output_label = QLabel("Output")
        self.output_label.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self.output_label)
        self.note = OutputBox()
        self.layout_.addWidget(self.note)
        self.layout_.addWidget(self.status)

        help_title = QLabel("Help: calls and objects (double-click to put one in the code)")
        help_title.setWordWrap(True)  # one long line would make the whole right-hand panel wider than it is shown
        self.layout_.addWidget(help_title)
        self.help_filter = EnterField()
        self.help_filter.setPlaceholderText("Filter by any word, for example: hide, fillet, wireframe")
        self.help_filter.setClearButtonEnabled(True)
        self.help_tree = QTreeWidget()
        self.help_tree.setHeaderHidden(True)
        self.help_tree.setMinimumHeight(80)
        self.help_tree.setMaximumHeight(140)
        self.help_detail = QLabel("")
        self.help_detail.setWordWrap(True)
        self.help_detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.help_detail.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.help_detail.setStyleSheet(theme.hint_style())
        self.layout_.addWidget(self.help_filter)
        self.layout_.addWidget(self.help_tree)
        self.help_scroll = QScrollArea()
        self.help_scroll.setWidgetResizable(True)
        self.help_scroll.setFrameShape(QFrame.NoFrame)
        self.help_scroll.setMinimumHeight(150)
        self.help_scroll.setWidget(self.help_detail)
        self.layout_.addWidget(self.help_scroll, 1)
        self.help_filter.textChanged.connect(self._filter_help)
        self.help_tree.currentItemChanged.connect(lambda item, _old: self._show_help(item))
        self.help_tree.itemDoubleClicked.connect(lambda item, _column: self._double_clicked(item))
        self._filter_help("")

        self.run_button.clicked.connect(lambda _c=False: self.run())
        self.refresh_chooser()
        self.update_enabled()

    # ---- which script ----------------------------------------------------------

    def refresh_chooser(self):
        """List the project's scripts, with the one being edited chosen."""
        self._populating = True
        self.chooser.clear()
        self.chooser.addItem(NEW)
        for name in self.project.scripts:
            self.chooser.addItem(name)
        index = self.chooser.findText(self.current) if self.current is not None else 0
        self.chooser.setCurrentIndex(max(index, 0))
        self._populating = False

    def _chosen(self, index):
        if self._populating or index < 0:
            return
        name = None if index == 0 else self.chooser.itemText(index)
        if name == self.current:
            return
        if not self.confirm_leave():
            self.refresh_chooser()  # stay where we were
            return
        self.open_script(name)

    def open_script(self, name=None):
        """Edit a stored script, or (None) a new one. Whatever was in the editor is replaced."""
        self.current = name if name in self.project.scripts else None
        self._loaded = self.project.scripts[self.current] if self.current is not None else STARTER
        self.editor.setPlainText(self._loaded)
        self.editor.document().clearUndoRedoStacks()
        self.status.setText("")
        self.note.setText("")
        self.refresh_chooser()
        self.update_enabled()

    def reset(self):
        """A different project: start on a new script."""
        self.current = None
        self.open_script(None)

    def is_changed(self):
        return self.editor.toPlainText() != self._loaded

    def confirm_leave(self):
        """True when the editor can be left or replaced: nothing changed, or the person chose to save or discard."""
        if not self.is_changed():
            return True
        what = f"the script {self.current!r}" if self.current is not None else "the new script"
        answer = QMessageBox.question(self, "Script", f"Save changes to {what}?",
                                      QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
        if answer == QMessageBox.Save:
            return self.save()
        return answer == QMessageBox.Discard

    # ---- save ------------------------------------------------------------------

    def save(self):
        """Keep the script under its name (asking for one when it is new). True when it was kept."""
        if self.current is None:
            return self.save_as()
        return self._keep(self.current)

    def save_as(self):
        name, ok = QInputDialog.getText(self, "Save script as", "Name of the script:", text=self.current or "")
        if not ok:
            return False
        name = name.strip()
        if not name:
            self.status.setText("Give the script a name.")
            return False
        if name in self.project.scripts and name != self.current:
            answer = QMessageBox.question(self, "Save script as", f"A script called {name!r} is already in this "
                                          "project. Replace it?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return False
        return self._keep(name)

    def _keep(self, name):
        text = self.editor.toPlainText()
        self.project.add_script(name, text)
        self.current, self._loaded = name, text
        self.status.setText("")
        self.note.setText(f"Saved as {name!r}.")
        self.refresh_chooser()
        return True

    # ---- run and undo ----------------------------------------------------------

    def run(self):
        """Run the code in the editor, saved or not, as one undo step. A failure changes nothing and says why."""
        try:
            source = self.editor.toPlainText()
            background.run(self.window(), lambda: self.project.run_source(source), self.project)
        except Exception as error:
            rejected = isinstance(error, ScriptRejected)  # refused before running; its message names the line
            line = error.line if rejected else error_line(error)
            self.note.setText("")
            if rejected:
                self.status.setText(f"Not allowed in scripts, {error}")
            else:
                self.status.setText(f"{type(error).__name__}: {error}" + (f" (line {line})" if line else ""))
            if line:
                self._go_to_line(line)
            self.update_enabled()
            return
        self.status.setText("")
        self.note.setText(self._printed("Done. Undo takes it back."))
        self._on_change()
        self.update_enabled()

    def _printed(self, otherwise):
        """What the last run printed (the end of it, if long), or `otherwise` when it printed nothing."""
        out = self.project.last_output.rstrip("\n")
        return (out if len(out) <= 600 else "..." + out[-600:]) if out else otherwise

    def run_line(self):
        """Run the line in the box under the editor. What an expression gives shows below; an error says why and
        leaves the line to fix."""
        line = self.line_input.text().strip()
        if not line:
            return
        try:
            value = background.run(self.window(), lambda: self.project.run_line(line), self.project)
        except Exception as error:
            self.note.setText("")
            self.status.setText(f"{type(error).__name__}: {error}")
            self.update_enabled()
            return
        self.line_input.remember(line)
        self.line_input.clear()
        self.status.setText("")
        shown = value if value is None or len(value) <= 400 else value[:400] + "..."
        self.note.setText(self._printed(shown if shown is not None else "Done. Undo takes it back."))
        self._on_change()
        self.update_enabled()

    def _go_to_line(self, line):
        block = self.editor.document().findBlockByNumber(line - 1)
        if block.isValid():
            cursor = QTextCursor(block)
            self.editor.setTextCursor(cursor)
            self.editor.setFocus()

    def _undo(self):
        if self.project.can_undo():
            self.project.undo()
            self.note.setText("Undone.")
            self._on_change()
        self.update_enabled()

    def update_enabled(self):
        self.undo_button.setEnabled(self.project.can_undo())

    # ---- the list of calls -------------------------------------------------------

    def _filter_help(self, text):
        """Show the help tree for what is typed: any word of a call's help text counts, not only its name."""
        filtering = bool(text.split())
        nodes = script_help.tree(text)
        self.help_tree.clear()

        def add(parent, node):
            entry = node.entry
            item = QTreeWidgetItem([node.label + "()" if entry is not None and entry.kind == "call" else node.label])
            item.setData(0, Qt.UserRole, entry)
            if entry is None:
                item.setToolTip(0, node.summary)
            else:
                item.setToolTip(0, f"{'function' if entry.kind == 'call' else 'data'}: {entry.summary}")
                if entry.kind == "data":
                    font = item.font(0)
                    font.setItalic(True)  # data you read, not a call you make
                    item.setFont(0, font)
            (parent.addChild if parent is not None else self.help_tree.addTopLevelItem)(item)
            for child in node.children:
                add(item, child)
            if filtering and node.children:
                item.setExpanded(True)

        for node in nodes:
            add(None, node)
        self.help_detail.setText("" if nodes else "No help matches those words.")

    def _show_help(self, item):
        entry = item.data(0, Qt.UserRole) if item is not None else None
        if entry is not None:
            self.help_detail.setText(script_help.describe(entry))
        elif item is not None:
            self.help_detail.setText(item.toolTip(0))

    def _double_clicked(self, item):
        if item.data(0, Qt.UserRole) is not None:
            self.insert_selected_call()
        else:
            item.setExpanded(not item.isExpanded())

    def insert_selected_call(self):
        """Put the chosen call or member in the code, where the cursor is. A branch has nothing to put."""
        item = self.help_tree.currentItem()
        entry = item.data(0, Qt.UserRole) if item is not None else None
        if entry is None or not script_help.snippet(entry):
            return
        self.editor.insertPlainText(script_help.snippet(entry))
        self.editor.setFocus()
