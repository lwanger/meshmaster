"""`meshmaster session ...`: keep a project open and drive it, one command at a time (no Qt).

An assistant that has a shell uses these to work on a project over many steps, or on the one open in a MeshMaster
window that has been told to let an assistant connect. See docs/ai.md."""
import argparse
import json
import sys
from pathlib import Path

from meshmaster import session


def build_parser():
    parser = argparse.ArgumentParser(
        prog="meshmaster session",
        description="Drive a MeshMaster project that stays open between commands.")
    parser.add_argument("--session", metavar="WHICH",
                        help="which session when more than one runs: its name, its pid, \"window\" or \"headless\"")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="keep a project open with no window, until `session stop`")
    serve.add_argument("file", nargs="?", help="a .meshmaster project to open (default: a new project)")
    serve.add_argument("--name", help="a name to choose this session by")
    helper = commands.add_parser("help", help="list the calls a script can make; add words to search them")
    helper.add_argument("search", nargs="*")
    commands.add_parser("list", help="list the running sessions")
    commands.add_parser("stop", help="stop a session started with `serve`")
    run = commands.add_parser("run", help="run a script on the project, as one undo step")
    run.add_argument("file", nargs="?", help="a script file, or - for standard input")
    run.add_argument("-c", dest="code", metavar="CODE", help="Python code to run, instead of a file")
    evaluate = commands.add_parser("eval", help="run one line and print its value; variables stay between lines")
    evaluate.add_argument("code")
    commands.add_parser("describe", help="print the project as JSON: models, sizes, volumes, closed or not")
    render = commands.add_parser("render", help="write a picture of the project (PNG)")
    render.add_argument("path")
    render.add_argument("--view", default="iso", help="iso, front, back, left, right, top, bottom, or sheet (four views in one picture)")
    render.add_argument("--size", default="800x600", help="width x height in pixels")
    render.add_argument("--models", help="names of the models to draw, separated by commas (default: all shown)")
    render.add_argument("--camera", metavar="JSON", help="draw from exactly this camera instead of --view: the "
                        "\"camera\" of a view printed by `marks`")
    marks = commands.add_parser("marks", help="what the person has drawn on the window's view to show what they mean: "
                                              "prints JSON and writes the pictures into a folder")
    marks.add_argument("folder", help="where to write the pictures (PNG)")
    for name, text in (("open", "open a .meshmaster project"), ("save", "write a .meshmaster, .stl, .3mf or .glb file")):
        sub = commands.add_parser(name, help=text)
        sub.add_argument("path")
        if name == "open":
            sub.add_argument("--force", action="store_true", help="throw away unsaved changes")
    new = commands.add_parser("new", help="start a new empty project")
    new.add_argument("--force", action="store_true", help="throw away unsaved changes")
    commands.add_parser("undo", help="take back the last step (a whole `run` is one step)")
    commands.add_parser("redo", help="do again what undo took back")
    return parser


def _size(text):
    try:
        width, height = text.lower().split("x")
        return [int(width), int(height)]
    except ValueError:
        raise SessionExit(f"--size is width x height, like 800x600, not {text!r}") from None


def _camera(text):
    try:
        return json.loads(text)
    except ValueError as error:
        raise SessionExit(f"--camera is JSON, as `marks` prints it: {error}") from None


class SessionExit(Exception):
    """Stop the command with this message on stderr and exit code 1."""


def _source(args):
    if args.code is not None:
        return args.code
    if args.file in (None, "-"):
        return sys.stdin.read()
    try:
        return Path(args.file).read_text()
    except (OSError, UnicodeDecodeError) as error:
        raise SessionExit(f"{args.file}: could not be read: {error}") from error


def _serve(args):
    from meshmaster.project import Project  # only `serve` holds a project; the other commands just send a request

    project = Project.new()
    path = None
    if args.file:
        try:
            project = Project.open(args.file)
        except (OSError, ValueError, KeyError) as error:
            raise SessionExit(f"could not open {args.file}: {error}") from error
        project.script_folder = Path(args.file).resolve().parent
        path = args.file
    if project.script_folder is None:
        project.script_folder = Path.cwd()
    server = session.SessionServer(session.HeadlessHost(project, path), name=args.name).start()
    print(f"MeshMaster session ready ({session.describe_session(server.info)}). Stop it with "
          "`meshmaster session stop`.", flush=True)
    try:
        session.wait_until_stopped(server)
    finally:
        server.stop()
    return 0


def _show(reply):
    """Print a reply's output; failures go to stderr and answer 1."""
    sys.stdout.write(reply.get("output") or "")
    if not reply["ok"]:
        print(f"meshmaster: {reply['error']}", file=sys.stderr)
        return 1
    return 0


def _command(args):
    if args.command == "serve":
        return _serve(args)
    if args.command == "help":
        from meshmaster import script_help
        print(script_help.reference(" ".join(args.search)))
        return 0
    if args.command == "list":
        running = session.list_sessions()
        for info in running:
            print(session.describe_session(info))
        if not running:
            print("No MeshMaster session is running.")
        return 0
    info = session.find_session(args.session)
    send = lambda op, **fields: session.request(info, op, **fields)  # noqa: E731
    if args.command == "run":
        return _show(send("run", code=_source(args)))
    if args.command == "eval":
        reply = send("eval", code=args.code)
        sys.stdout.write(reply.get("output") or "")
        if reply["ok"] and reply.get("value") is not None:
            print(reply["value"])
        return _show({"ok": reply["ok"], "error": reply.get("error")})
    if args.command == "describe":
        reply = send("describe")
        if reply["ok"]:
            print(json.dumps(reply["describe"], indent=2))
        return _show({"ok": reply["ok"], "error": reply.get("error")})
    if args.command == "render":
        names = args.models.split(",") if args.models else None
        extra = {"camera": _camera(args.camera)} if args.camera else {}  # an older window does not know the word
        reply = send("render", path=str(Path(args.path).resolve()), view=args.view, size=_size(args.size),
                     models=names, **extra)
        if reply["ok"]:
            print(reply["path"])
        return _show({"ok": reply["ok"], "error": reply.get("error")})
    if args.command == "marks":
        reply = send("marks", folder=str(Path(args.folder).resolve()))
        if reply["ok"]:
            from meshmaster.marks import EXPLAINED

            print(EXPLAINED + "\n" if reply["marks"]["views"] else "Nothing is drawn on the view now.")
            print(json.dumps(reply["marks"]))
        return _show({"ok": reply["ok"], "error": reply.get("error")})
    fields = {"path": str(Path(args.path).resolve())} if hasattr(args, "path") and args.command != "render" else {}
    if getattr(args, "force", False):
        fields["force"] = True
    reply = send(args.command, **fields)
    if args.command == "stop":
        return 0 if reply["ok"] else _show(reply)
    return _show(reply)


def main(argv):
    """Run `meshmaster session` with argv (without those two words). Returns the exit code."""
    args = build_parser().parse_args(argv)
    try:
        return _command(args)
    except (session.SessionError, SessionExit) as error:
        print(f"meshmaster: {error}", file=sys.stderr)
        return 1
