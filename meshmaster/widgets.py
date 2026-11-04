"""Small shared widgets for the right panel."""
from PySide6.QtCore import QEvent
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QToolButton, QWidget


class FieldEdit(QLineEdit):
    """A number input. Ctrl+Z undoes the project unless the field has typing of its own to undo."""

    def event(self, event):
        if (event.type() == QEvent.ShortcutOverride and event.matches(QKeySequence.Undo)
                and not self.isUndoAvailable()):
            event.ignore()
            return True
        return super().event(event)


def field_with_reset(edit, default):
    """An input with a small x button beside it that puts the default back. Returns (container, button)."""
    container = QWidget()
    row = QHBoxLayout(container)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(2)
    row.addWidget(edit)
    button = QToolButton()
    button.setText("×")
    button.setToolTip(f"Reset to {default}")
    button.setAccessibleName("Reset")
    button.setAutoRaise(True)
    button.clicked.connect(lambda: edit.setText(default))
    row.addWidget(button)
    return container, button
