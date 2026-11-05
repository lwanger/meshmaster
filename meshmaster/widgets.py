"""Small shared widgets for the right panel."""
from PySide6.QtCore import QEvent
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QLineEdit, QToolButton


class FieldEdit(QLineEdit):
    """A number input. Ctrl+Z undoes the project unless the field has typing of its own to undo."""

    def event(self, event):
        if (event.type() == QEvent.ShortcutOverride and event.matches(QKeySequence.Undo)
                and not self.isUndoAvailable()):
            event.ignore()
            return True
        return super().event(event)


def reset_button(on_reset, tooltip):
    """One x button for a row of inputs. Clicking it calls on_reset, which puts the row's values back."""
    button = QToolButton()
    button.setText("×")
    button.setToolTip(tooltip)
    button.setAccessibleName("Reset")
    button.setAutoRaise(True)
    button.clicked.connect(lambda checked=False: on_reset())
    return button
