"""The small editor for writing a script: a name and the Python code."""
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QLineEdit, QPlainTextEdit, QVBoxLayout

STARTER = """# Python, run with `project` ready to use. Every length is in the project's unit.
# For example:
#   box = project.add_shape("box", size=(40, 20, 20))
#   project.select([box])
#   project.translate(x=10)
# Every call is listed in docs/scripts.md. A whole run is one undo step.
"""


class ScriptDialog(QDialog):
    """Name and code of a script. `exec()` returns Accepted on Save."""

    def __init__(self, name="", source=STARTER, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Script")
        self.resize(640, 480)
        self.name_edit = QLineEdit(name)
        self.name_edit.setPlaceholderText("Name of the script")
        self.source_edit = QPlainTextEdit(source)
        self.source_edit.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.source_edit.setTabStopDistance(4 * self.source_edit.fontMetrics().horizontalAdvance(" "))
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Name"))
        layout.addWidget(self.name_edit)
        layout.addWidget(QLabel("Code"))
        layout.addWidget(self.source_edit, 1)
        layout.addWidget(buttons)

    def values(self):
        return self.name_edit.text().strip(), self.source_edit.toPlainText()
