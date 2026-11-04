"""Small shared widgets for the right panel."""
from PySide6.QtWidgets import QHBoxLayout, QToolButton, QWidget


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
