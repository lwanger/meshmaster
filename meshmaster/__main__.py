import argparse
import sys

from PySide6.QtWidgets import QApplication

from meshmaster import __version__
from meshmaster.app import MainWindow
from meshmaster.icon import app_icon
from meshmaster.project import Project


def demo_project():
    """A project with a few shapes, so the window has something to show before shapes can be added from the GUI."""
    project = Project.new()
    for kind, x in (("box", -4.0), ("sphere", 0.0), ("cone", 4.0)):
        model = project.add_shape(kind)
        project.select([model])
        project.translate(x=x)
    project.select([])
    return project


def build_parser():
    parser = argparse.ArgumentParser(
        prog="meshmaster",
        description="Edit STL meshes for 3D printing.",
    )
    parser.add_argument("file", nargs="?",
                        help="a MeshMaster project (.meshmaster) to open when the app starts")
    parser.add_argument("--demo", action="store_true", help="start with a box, a sphere and a cone")
    parser.add_argument("--version", action="version", version=f"MeshMaster {__version__}")
    return parser


def create_window(argv):
    """The main window for the command-line arguments in argv (without the program name). Nothing is shown yet."""
    args = build_parser().parse_args(argv)
    if args.file and not args.file.endswith(".meshmaster"):
        build_parser().error(f"{args.file} is not a MeshMaster project (expected a .meshmaster file)")
    project = demo_project() if args.demo else Project.new()
    window = MainWindow(project)
    if args.file:
        try:
            window.open_project_from(args.file)
        except (OSError, ValueError, KeyError) as error:
            build_parser().error(f"could not open {args.file}: {error}")
    return window


def main(argv=None):
    argv = sys.argv if argv is None else argv
    if sys.platform == "win32":
        # Without its own id, Windows groups the window under Python and shows Python's icon on the taskbar.
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MeshMaster.MeshMaster")
    app = QApplication(argv)
    app.setWindowIcon(app_icon())
    window = create_window(argv[1:])
    window.resize(1280, 800)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
