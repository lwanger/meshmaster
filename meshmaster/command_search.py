"""Ctrl+K: a small popup to find a command by typing part of its name, then run it with Enter or a click."""
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from meshmaster import theme


def command_name(action):
    return action.text().replace("&", "").strip()


def shortcut_text(action):
    return action.shortcut().toString(QKeySequence.NativeText)


def collect_commands(window):
    """Every enabled action of the window that has text: its own actions plus everything in its menus.
    No separators and no repeats (the same action, or two actions with the same name)."""
    found, seen_ids, seen_names = [], set(), set()
    candidates = list(window.actions())
    for top in window.menuBar().actions():
        if top.menu() is not None:
            candidates += top.menu().actions()
    for action in candidates:
        name = command_name(action)
        if (id(action) in seen_ids or action.isSeparator() or not name or not action.isEnabled()
                or action.menu() is not None or action is getattr(window, "command_search_action", None)):
            continue
        seen_ids.add(id(action))
        if name in seen_names:
            continue
        seen_names.add(name)
        found.append(action)
    return found


def matches(name, query):
    """Every word of the query is in the name, in any order, ignoring case."""
    lowered = name.lower()
    return all(word in lowered for word in query.lower().split())


class CommandSearch(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.setWindowFlags(Qt.Popup | Qt.FramelessWindowHint)
        self.setMinimumWidth(420)
        self._actions = collect_commands(window)
        self._shown = []
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("Find a command…")
        self.edit.textChanged.connect(self._filter)
        self.edit.returnPressed.connect(self.choose_current)
        self.edit.installEventFilter(self)
        self.list = QListWidget()
        self.list.setFocusPolicy(Qt.NoFocus)
        self.list.itemClicked.connect(lambda item: self.choose(self.list.row(item)))
        layout = QVBoxLayout(self)
        layout.addWidget(self.edit)
        layout.addWidget(self.list)
        self.setFocusProxy(self.edit)
        self._filter("")

    def _filter(self, query):
        self.list.clear()
        self._shown = [a for a in self._actions if matches(command_name(a), query)]
        for action in self._shown:
            item = QListWidgetItem(self.list)
            row = QWidget()
            box = QHBoxLayout(row)
            box.setContentsMargins(4, 2, 4, 2)
            box.addWidget(QLabel(command_name(action)), 1)
            keys = QLabel(shortcut_text(action))
            keys.setStyleSheet(theme.hint_style())
            box.addWidget(keys)
            item.setSizeHint(row.sizeHint())
            self.list.setItemWidget(item, row)
        if self._shown:
            self.list.setCurrentRow(0)

    def rows(self):
        """(name, shortcut) for each command shown."""
        return [(command_name(a), shortcut_text(a)) for a in self._shown]

    def choose_current(self):
        if self.list.currentRow() >= 0:
            self.choose(self.list.currentRow())

    def choose(self, row):
        """Close the popup, then run the command in that row."""
        action = self._shown[row]
        self.close()
        action.trigger()

    def eventFilter(self, watched, event):
        if watched is self.edit and event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Up, Qt.Key_Down):
            step = -1 if event.key() == Qt.Key_Up else 1
            self.list.setCurrentRow(min(max(self.list.currentRow() + step, 0), self.list.count() - 1))
            return True
        return super().eventFilter(watched, event)

    def show_over(self, window):
        self.adjustSize()
        top_left = window.mapToGlobal(window.rect().topLeft())
        self.move(top_left.x() + (window.width() - self.width()) // 2, top_left.y() + 60)
        self.show()
        self.edit.setFocus()
