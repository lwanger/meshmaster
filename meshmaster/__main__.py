import sys

from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


def demo_project():
    """A project with a few shapes, so the window has something to show before shapes can be added from the GUI."""
    project = Project.new()
    project.add_shape("box")
    project.add_shape("sphere")
    project.add_shape("teapot")
    project.select([])
    return project


def main(argv=None):
    argv = sys.argv if argv is None else argv
    app = QApplication(argv)
    project = demo_project() if "--demo" in argv else Project.new()
    window = MainWindow(project)
    window.resize(1280, 800)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
