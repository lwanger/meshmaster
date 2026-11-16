"""The invitation shown over the 3D view while the project has nothing in it."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from meshmaster import theme


class EmptyView(QWidget):
    """Covers its parent; only the buttons take mouse events, so the view underneath stays usable."""

    def __init__(self, parent, on_import, on_add_shape, on_open):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.title = QLabel("Drop STL files here")
        self.title.setStyleSheet(f"color: {theme.current.muted_text}; font-size: 28px; font-weight: 600;")
        self.subtitle = QLabel("or start with one of these")
        self.subtitle.setStyleSheet(f"color: {theme.current.muted_text}; font-size: 14px;")
        self.import_button = QPushButton("Import…")
        self.shape_button = QPushButton("Add a shape")
        self.open_button = QPushButton("Open a project")
        self.import_button.clicked.connect(lambda checked=False: on_import())
        self.shape_button.clicked.connect(lambda checked=False: on_add_shape())
        self.open_button.clicked.connect(lambda checked=False: on_open())
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        for button in (self.import_button, self.shape_button, self.open_button):
            button.setAttribute(Qt.WA_TransparentForMouseEvents, False)
            button.setMinimumWidth(120)
            buttons.addWidget(button)
        column = QVBoxLayout(self)
        column.addStretch(1)
        for label in (self.title, self.subtitle):
            label.setAlignment(Qt.AlignCenter)
            column.addWidget(label)
        column.addSpacing(8)
        column.addLayout(buttons)
        column.addStretch(1)
        buttons.setAlignment(Qt.AlignCenter)
        self.hide()

    def fit_parent(self):
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
            self.raise_()
