"""An MCP server (stdio) so a chat client with no shell can drive MeshMaster: `meshmaster-mcp`.

It works on a live session (see session.py): the project open in a window that has been told to let an assistant
connect, else a headless session already running, else a project of its own that it keeps open for as long as
the client stays connected. Needs the optional `mcp` package: `pip install "meshmaster[mcp]"`."""
import argparse
import tempfile
from pathlib import Path

from mcp.server.mcpserver import Image, MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from meshmaster import session

# The project code (the mesh kernel and numpy) is loaded on first use, not here: a client waits for this server
# to start, and working in a window that is already open needs none of it.

INSTRUCTIONS = """\
MeshMaster edits 3D meshes (STL) with a Python-like script run on a variable called `project`.

Work in small steps: run_script, then look (describe_project for sizes, volumes and whether each model is
closed; render_view for a picture), then adjust. Use script_reference to find the calls and their arguments
(no search lists them all; a search such as "fillet" gives the full help). Start scripts with
project.set_unit("millimeter"). Scripts cannot import anything (math is provided) or touch files outside the
project's folder. A failed run_script changes nothing and names the line. Each run_script is one undo step.
If the project is open in the person's window they see every change, so say what you are about to do, and never
discard their unsaved work. Boolean operations replace their inputs: use the model they return.
The person can draw on the view to show what they mean: look_at_marks gives you what they drew.
Save with save_project (.meshmaster, .stl, or with colors .3mf to print and .glb to view); never overwrite the person's original file."""


class Target:
    """Which session the tools talk to: found on first use, or one this process starts and holds."""

    def __init__(self, selector=None):
        self.selector = selector
        self._own = None
        self._info = None

    def info(self):
        """The session to use now. A window is used as soon as one is open (even if the work began on a headless
        session), the one in use stays while it is still there, and when nothing is running this process keeps
        a project of its own."""
        running = session.list_sessions()
        if self.selector is not None:
            running = [s for s in running if self.selector in (s.get("name"), str(s["pid"]), s["kind"])]
        same = [s for s in running if self._info and (s["pid"], s["port"]) == (self._info["pid"], self._info["port"])]
        windows = [s for s in running if s["kind"] == "window"]
        if same and (same[0]["kind"] == "window" or not windows):
            self._info = same[0]
        elif windows:
            self._info = windows[0]
        elif running:
            self._info = running[0]
        else:
            if self._own is None:
                from meshmaster.project import Project

                project = Project.new()
                project.script_folder = Path.cwd()
                self._own = session.SessionServer(session.HeadlessHost(project)).start()
            self._info = self._own.info
        return self._info

    def send(self, op, **fields):
        """The reply to a request; a failure raises ToolError with the reason (the client sees an error)."""
        reply = session.request(self.info(), op, **fields)
        if not reply["ok"]:
            raise ToolError(reply["error"])
        return reply

    def close(self):
        if self._own is not None:
            self._own.stop()
            self._own = None


def build_server(target):
    server = MCPServer("meshmaster", instructions=INSTRUCTIONS)

    @server.tool()
    def session_info() -> str:
        """Which MeshMaster session this is working on (a window or a headless project) and what is in it."""
        info = target.info()
        listing = target.send("describe")["describe"]["models"]
        names = ", ".join(m["name"] for m in listing) or "no models yet"
        file = f", file {info['file']}" if info.get("file") else ""
        return f"{info['kind']} session (pid {info['pid']}{file}). Models: {names}."

    @server.tool()
    def script_reference(search: str = "") -> str:
        """The calls a script can make on `project`. With no search, one line per call; with a search (words
        that must all appear in the call or its summary), the full help for up to 15 matching calls."""
        from meshmaster import script_help

        return script_help.reference(search)

    @server.tool()
    def run_script(code: str) -> str:
        """Run a script on the project as one undo step. Returns what it printed. A script with an error
        changes nothing and the error names the line."""
        return target.send("run", code=code).get("output") or "Done."

    @server.tool()
    def evaluate(code: str) -> str:
        """Run one line (or a few) and return its value as text. Variables stay between calls."""
        reply = target.send("eval", code=code)
        return (reply.get("output") or "") + (reply["value"] if reply.get("value") is not None else "")

    @server.tool()
    def describe_project() -> str:
        """The project as JSON: each model's size, volume, whether it is closed, groups, planes and faces."""
        import json
        return json.dumps(target.send("describe")["describe"], indent=2)

    @server.tool()
    def render_view(view: str = "iso", width: int = 800, height: int = 600, models: list[str] | None = None,
                    perspective: bool = True, camera: dict | None = None) -> Image:
        """A picture of the project. view is iso, front (the side profile of something pointing along +x),
        back, left, right, top or bottom. models limits it to those names. Photos on planes are drawn too;
        perspective=false draws without perspective, best for comparing a model with a photo.
        camera draws from exactly there instead of from a view: the "camera" of a view from look_at_marks."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "view.png"
            extra = {} if perspective else {"perspective": False}  # an older window does not know the word
            if camera is not None:
                extra["camera"] = camera
            target.send("render", path=str(path), view=view, size=[width, height], models=models, **extra)
            return Image(data=path.read_bytes(), format="png")

    @server.tool()
    def look_at_marks():
        """What the person has drawn on the 3D view of their window (circles, arrows, lines and notes) to show what
        they mean, now. Use it when they say "look at my marks" or "this bit here". Gives, for each view they drew
        in, a picture with the marks and one without, the camera, and the models and points under each mark."""
        from meshmaster import marks

        with tempfile.TemporaryDirectory() as folder:
            report = target.send("marks", folder=folder)["marks"]
            if not report["views"]:
                return "Nothing is drawn on the view now. The person can draw with Mark up, in the corner of the view."
            pictures = [Image(data=Path(path).read_bytes(), format="png") for path in marks.picture_files(report)]
        return [marks.explain(report, files=False), *pictures]

    @server.tool()
    def undo() -> str:
        """Take back the last step (a whole run_script is one step)."""
        target.send("undo")
        return "Undone."

    @server.tool()
    def redo() -> str:
        """Do again what undo took back."""
        target.send("redo")
        return "Redone."

    @server.tool()
    def open_project(path: str, force: bool = False) -> str:
        """Open a .meshmaster project. Refuses to throw away unsaved changes unless force is true."""
        target.send("open", path=path, force=force)
        return f"Opened {path}."

    @server.tool()
    def new_project(force: bool = False) -> str:
        """Start an empty project. Refuses to throw away unsaved changes unless force is true."""
        target.send("new", force=force)
        return "New project."

    @server.tool()
    def save_project(path: str) -> str:
        """Write the project to a .meshmaster file or all models as one .stl, .3mf or .glb file, by its ending. 3MF and GLB keep the colors."""
        target.send("save", path=path)
        return f"Saved {path}."

    return server


def main(argv=None):
    parser = argparse.ArgumentParser(prog="meshmaster-mcp", description="MeshMaster as an MCP server (stdio).")
    parser.add_argument("--session", metavar="WHICH",
                        help="work on this session: its name, pid, \"window\" or \"headless\" (default: a window "
                             "if one has let an assistant connect, else a headless one, else a project of its own)")
    args = parser.parse_args(argv)
    target = Target(args.session)
    try:
        build_server(target).run("stdio")
    finally:
        target.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
