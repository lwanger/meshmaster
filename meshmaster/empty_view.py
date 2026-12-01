"""The invitation shown over the 3D view while the project has nothing in it."""
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from meshmaster import theme


class EmptyView(QWidget):
    """Sits in the middle of its parent, just big enough for its words and buttons, so the rest of the view stays
    usable. It must not be transparent for mouse events: Qt would then keep them from the buttons too."""

    def __init__(self, parent, on_import, on_add_shape, on_open, on_prompt):
        super().__init__(parent)
        self.title = QLabel("Drop STL files here")
        self.title.setStyleSheet(f"color: {theme.current.muted_text}; font-size: 28px; font-weight: 600;")
        self.subtitle = QLabel("or start with one of these")
        self.subtitle.setStyleSheet(f"color: {theme.current.muted_text}; font-size: 14px;")
        self.import_button = QPushButton("Import…")
        self.shape_button = QPushButton("Add a shape")
        self.prompt_button = QPushButton("Enter a prompt")
        self.prompt_button.setToolTip("Describe what you want and an AI assistant builds it")
        self.open_button = QPushButton("Open a project")
        self.import_button.clicked.connect(lambda checked=False: on_import())
        self.shape_button.clicked.connect(lambda checked=False: on_add_shape())
        self.open_button.clicked.connect(lambda checked=False: on_open())
        self.prompt_button.clicked.connect(lambda checked=False: on_prompt())
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        for button in (self.import_button, self.shape_button, self.prompt_button, self.open_button):
            button.setAttribute(Qt.WA_TransparentForMouseEvents, False)
            button.setMinimumWidth(120)
            buttons.addWidget(button)
        column = QVBoxLayout(self)
        for label in (self.title, self.subtitle):
            label.setAlignment(Qt.AlignCenter)
            label.setAttribute(Qt.WA_TransparentForMouseEvents)  # dragging over the words still turns the view
            column.addWidget(label)
        column.addSpacing(8)
        column.addLayout(buttons)
        buttons.setAlignment(Qt.AlignCenter)
        self.hide()

    def fit_parent(self):
        parent = self.parentWidget()
        if parent is not None:
            size = self.sizeHint().expandedTo(self.minimumSizeHint()).boundedTo(parent.size())
            self.setGeometry(QRect(QPoint((parent.width() - size.width()) // 2, (parent.height() - size.height()) // 2),
                                   size))
            self.raise_()
