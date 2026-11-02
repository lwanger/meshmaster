import sys

from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


def demo_project():
    """A project with a few shapes, so the window has something to show before shapes can be added from the GUI."""
    project = Project.new()
    for kind, x in (("box", -4.0), ("sphere", 0.0), ("teapot", 4.0)):
        model = project.add_shape(kind)
        project.select([model])
        project.translate(x=x)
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
