"""Starting MeshMaster.

The 3D libraries and the mesh kernel take several seconds to load, so starting a window loads only Qt and the
icon at first: a small start-up window shows straight away, and the rest of the app is loaded behind it.

This module itself loads nothing but the standard library. `meshmaster session ...` only sends a request to a
session that is already running, and `--quit` and `--version` show no window, so none of them load Qt."""
import argparse
import sys
from pathlib import Path

from meshmaster import __version__, settings


def demo_project():
    """A project with a few shapes, so the window has something to show before shapes can be added from the GUI."""
    from meshmaster.project import Project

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
        description="View and edit STL meshes.",
        epilog="`meshmaster session --help` keeps a project open and drives it one command at a time.",
    )
    parser.add_argument("file", nargs="?",
                        help="a MeshMaster project (.meshmaster) to open when the app starts")
    parser.add_argument("--demo", action="store_true", help="start with a box, a sphere and a cone")
    parser.add_argument("--run", metavar="FILE", action="append",
                        help="run a Python script (it is given `project`) after opening; repeat to run several")
    parser.add_argument("--run-stored", metavar="NAME", action="append",
                        help="run a script stored in the opened project, by name")
    parser.add_argument("--save", metavar="FILE", action="append",
                        help="after the scripts, write the project (.meshmaster) or all its models (.stl, .3mf or .glb); repeat "
                             "to write several")
    parser.add_argument("--render", metavar="FILE.png",
                        help="after the scripts, write a picture of the project (.png is added if missing; see --view and --size)")
    parser.add_argument("--view", default="iso", metavar="NAME",
                        help="the view for --render: iso, front, back, left, right, top, bottom, or sheet "
                             "(four views in one picture)")
    parser.add_argument("--size", default="800x600", metavar="WIDTHxHEIGHT", help="the picture size for --render")
    parser.add_argument("--assistant", action="store_true",
                        help="let an assistant connect to the project in the window (same as the Tools menu item; "
                             "see `meshmaster session --help`)")
    parser.add_argument("--quit", action="store_true",
                        help="run headless: no window, then exit (0 done, 1 failed, with the reason on stderr)")
    parser.add_argument("--version", action="version", version=f"MeshMaster {__version__}")
    return parser


def parse_args(argv):
    """The parsed command-line arguments; mistakes (including a --save file of a kind we cannot write) answer
    before anything runs."""
    parser = build_parser()
    args = parser.parse_args(argv)
    for name in args.save or []:
        if not name.lower().endswith((".meshmaster", *settings.SAVE_EXPORTS)):
            parser.error(f"--save writes {settings.SAVE_KINDS} files, so {name} needs one of those endings")
    if args.render and not Path(args.render).suffix:
        args.render += ".png"  # a name with no ending gets one
    if args.render and not args.render.lower().endswith(".png"):
        parser.error(f"--render writes a .png picture, so {args.render} needs that ending")
    try:
        args.size = parse_size(args.size)
    except ValueError:
        parser.error(f"--size is WIDTHxHEIGHT in pixels, like 800x600, not {args.size!r}")
    return args


def parse_size(text):
    """(width, height) from text like 800x600."""
    width, height = (int(part) for part in text.lower().split("x"))
    if width < 1 or height < 1:
        raise ValueError(text)
    return width, height


def create_window(argv):
    """The main window for the command-line arguments in argv (without the program name). Nothing is shown yet."""
    args = parse_args(argv)
    if args.file and not args.file.endswith(".meshmaster"):
        build_parser().error(f"{args.file} is not a MeshMaster project (expected a .meshmaster file)")
    from meshmaster import app  # the slow part: the 3D view, pyvista and the mesh kernel
    from meshmaster.project import Project

    window = app.MainWindow(demo_project() if args.demo else Project.new())
    if args.file:
        try:
            window.open_project_from(args.file)
        except (OSError, ValueError, KeyError) as error:
            build_parser().error(f"could not open {args.file}: {error}")
    run_startup_scripts(window, args)
    if args.assistant:
        window.assistant_action.setChecked(True)
    return window


def run_startup_scripts(window, args):
    """Run --run and --run-stored in the window. The first script that fails is opened in the Script tool, with
    the error and its line showing, and the rest are left alone."""
    from meshmaster import batch

    try:
        batch.run_files(args.run or [], window.project, args.run_stored or [])
    except batch.ScriptFailed as error:
        window.refresh()
        if error.source is not None:
            window.edit_script(None)
            window.script_panel.editor.setPlainText(error.source)
            window.script_panel.run()  # fails the same way, and shows why
        return
    window.refresh()
    try:
        for name in args.save or []:
            batch.save(window.project, name)
        batch.render(window.project, args)
    except batch.ScriptFailed as error:
        print(f"meshmaster: {error}", file=sys.stderr)


def splash_text():
    return f"MeshMaster {__version__}\nStarting…"


def build_splash():
    """The start-up window: the icon and the app's name, on a plain card in the chosen theme's colors."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
    from PySide6.QtWidgets import QSplashScreen

    from meshmaster import settings, theme
    from meshmaster.icon import icon_pixmap

    colors = theme.resolve(settings.get().theme)
    width, height = 340, 120
    card = QPixmap(width, height)
    card.fill(QColor(colors.window))
    painter = QPainter(card)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(QColor(colors.separator))
    painter.drawRect(0, 0, width - 1, height - 1)
    painter.drawPixmap(20, 20, icon_pixmap(80))
    painter.setPen(QColor(colors.text))
    font = QFont()
    font.setPointSize(15)
    font.setBold(True)
    painter.setFont(font)
    title, detail = splash_text().split("\n")
    painter.drawText(120, 54, title)
    font.setPointSize(10)
    font.setBold(False)
    painter.setFont(font)
    painter.setPen(QColor(colors.muted_text))
    painter.drawText(120, 80, detail)
    painter.end()
    splash = QSplashScreen(card, Qt.WindowStaysOnTopHint)
    return splash


def start(argv):
    """Show the start-up window, load the app behind it, then show the main window. Returns
    (application, window, start-up window)."""
    parse_args(argv[1:])  # --version and mistakes answer before anything loads
    from PySide6.QtWidgets import QApplication

    from meshmaster.icon import app_icon, claim_taskbar_entry

    claim_taskbar_entry()  # before any window: the taskbar shows our icon, not Python's
    application = QApplication.instance() or QApplication(argv)
    application.setWindowIcon(app_icon())
    splash = build_splash()
    splash.show()
    application.processEvents()  # draw it now, before the slow loading starts
    window = create_window(argv[1:])
    window.resize(1280, 800)
    window.show()
    splash.finish(window)
    return application, window, splash


def main(argv=None):
    argv = sys.argv if argv is None else argv
    if argv[1:2] == ["session"]:  # keep a project open and drive it; no window, see docs/ai.md
        from meshmaster import session_cli
        return session_cli.main(argv[2:])
    args = parse_args(argv[1:])
    if args.quit:
        from meshmaster import batch
        if args.file and not args.file.endswith(".meshmaster"):
            build_parser().error(f"{args.file} is not a MeshMaster project (expected a .meshmaster file)")
        return batch.run(args)
    application, _window, _splash = start(argv)
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())
