"""A live session: a project kept open that an assistant drives over a local socket (no Qt).

One session is one project held by a host: a MeshMaster window that has been told to let an assistant connect
(see assistant.py), or `meshmaster session serve`, which keeps a project open with no window. An assistant
sends one request at a time and reads the reply, so it can change the project, look at it and carry on
across many separate commands instead of doing everything in one script.

How it talks: JSON, one object per line, over a TCP socket on this computer only (127.0.0.1, a port the
system picks). Every request carries the session's token, a random secret kept in a file only the user can read.
A request is {"token": ..., "op": ..., ...}; a reply is {"ok": true, ...} or {"ok": false, "error": text}.

Code sent with run and eval goes through the same locked-down Python as a script (see sandbox.py)."""
import contextlib
import hmac
import json
import os
import secrets
import socket
import socketserver
import threading
import time
from pathlib import Path

from meshmaster import settings

# The project, the mesh kernel and the 3D libraries are loaded by the functions that hold a project (the host's
# side), never here: a client only sends a request, and `meshmaster session describe` must not wait seconds to
# load what it does not use.

FILE_ERRORS = (OSError, ValueError, KeyError)  # what reading or writing a project or picture can raise
REQUEST_TIMEOUT = 600  # seconds a client waits for a reply; a boolean on a big model can take a while


class SessionError(Exception):
    """A session could not be found or reached. The message says what to do."""


def sessions_folder():
    """Where running sessions leave a small file (port and token) so a client can find them."""
    return settings.default_path().parent / "sessions"


# ---- hosts -------------------------------------------------------------------------------

class HeadlessHost:
    """Holds the project for a session that has no window."""

    kind = "headless"

    def __init__(self, project, path=None):
        self.project = project
        self.path = path

    def replace(self, project, path=None):
        self.project, self.path = project, path

    def save(self, path):
        from meshmaster import batch

        batch.save(self.project, path)
        if str(path).lower().endswith(".meshmaster"):
            self.path = str(path)

    def after_change(self):
        """Called after anything that may have changed the project. A window redraws here."""

    def marks(self, folder):
        raise ValueError("There is no window here, so nobody can have drawn marks. Marks are drawn on the 3D view of "
                         "a MeshMaster window (choose it with --session window).")

    def file_name(self):
        return Path(self.path).name if self.path else None


# ---- what a request does ----------------------------------------------------------------

def _failure(error, project=None):
    """A reply for an error: the text, the line of the code when known, and what the code printed first."""
    from meshmaster.project import error_line
    from meshmaster.sandbox import ScriptRejected

    reply = {"ok": False, "output": getattr(project, "last_output", "") if project else ""}
    if isinstance(error, ScriptRejected):  # its message already names the line
        reply.update(error=str(error), line=error.line, output="")
        return reply
    line = error_line(error)
    where = f"line {line}: " if line else ""
    reply.update(error=f"{where}{type(error).__name__}: {error}" if not isinstance(error, (ValueError, KeyError))
                 else f"{where}{error}", line=line)
    return reply


def _run(host, code):
    from meshmaster import sandbox

    sandbox.use_settings()
    host.project.last_output = ""
    try:
        host.project.run_source(code)
    except Exception as error:
        return _failure(error, host.project)
    return {"ok": True, "output": host.project.last_output}


def _eval(host, code):
    from meshmaster import sandbox

    sandbox.use_settings()
    host.project.last_output = ""
    try:
        value = host.project.run_line(code)
    except Exception as error:
        return _failure(error, host.project)
    return {"ok": True, "value": value, "output": host.project.last_output}


def _describe(host):
    return {"ok": True, "describe": host.project.describe()}


def _render(host, path, view="iso", size=(800, 600), models=None, perspective=True, camera=None):
    exact = {"camera": camera} if camera is not None else {}
    try:
        host.project.render(path, view=view, size=tuple(size), models=models, perspective=perspective, **exact)
    except FILE_ERRORS as error:
        return {"ok": False, "error": str(error)}
    return {"ok": True, "path": str(path)}


def _marks(host, folder):
    """What the person has drawn on the window's view; the pictures are written into folder."""
    try:
        return {"ok": True, "marks": host.marks(folder)}
    except FILE_ERRORS as error:
        return {"ok": False, "error": str(error)}


def _guard_unsaved(host, force):
    if host.project.dirty and not force:
        return {"ok": False, "error": "The project has unsaved changes. Save it first, or send force to "
                                      "throw them away."}
    return None


def _open(host, path, force=False):
    from meshmaster.project import Project

    refused = _guard_unsaved(host, force)
    if refused:
        return refused
    try:
        project = Project.open(path)
    except FILE_ERRORS as error:
        return {"ok": False, "error": f"Could not open {path}: {error}"}
    project.script_folder = Path(path).resolve().parent
    host.replace(project, str(path))
    return {"ok": True}


def _new(host, force=False):
    from meshmaster.project import Project

    refused = _guard_unsaved(host, force)
    if refused:
        return refused
    host.replace(Project.new(), None)
    return {"ok": True}


def _save(host, path):
    from meshmaster import batch

    try:
        host.save(path)
    except batch.ScriptFailed as error:
        return {"ok": False, "error": str(error)}
    except FILE_ERRORS as error:
        return {"ok": False, "error": f"Could not save {path}: {error}"}
    return {"ok": True}


def _undo(host):
    host.project.undo()
    return {"ok": True}


def _redo(host):
    host.project.redo()
    return {"ok": True}


CHANGES = {"run", "eval", "open", "new", "undo", "redo"}  # ops after which a window redraws
OPS = {"run": _run, "eval": _eval, "describe": _describe, "render": _render, "marks": _marks, "open": _open, "new": _new,
       "save": _save, "undo": _undo, "redo": _redo}


def handle(host, request):
    """The reply for one request, given the host that holds the project. Must run where the project may be
    touched (for a window, on the interface thread)."""
    op = request.get("op")
    if op == "ping":
        return {"ok": True, "kind": host.kind, "pid": os.getpid(), "file": host.file_name()}
    if op not in OPS:
        return {"ok": False, "error": f"Unknown op {op!r}. The ops are: ping, stop, {', '.join(OPS)}."}
    fields = {key: value for key, value in request.items() if key not in ("token", "op")}
    try:
        reply = OPS[op](host, **fields)
    except TypeError as error:  # a missing or unknown field
        return {"ok": False, "error": f"Bad request for {op}: {error}"}
    if op in CHANGES:
        host.after_change()
    return reply


# ---- the server ----------------------------------------------------------------------

class _Handler(socketserver.StreamRequestHandler):
    def handle(self):
        for raw in self.rfile:
            reply = self.server.session.answer(raw)
            self.wfile.write((json.dumps(reply) + "\n").encode())
            self.wfile.flush()


class _TCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class SessionServer:
    """Listens on this computer for requests and answers them against a host's project.

    call: how to run a function where the project may be touched; it takes a function and returns its result.
    The default runs it directly, one at a time; a window supplies one that hands it to the interface thread.
    on_activity: called with the op name after each request, from the server's thread."""

    def __init__(self, host, call=None, on_activity=None, name=None):
        self.host = host
        self.name = name
        self.on_activity = on_activity
        self.token = secrets.token_hex(16)
        self.stop_requested = threading.Event()
        self._lock = threading.Lock()
        self._call = call or self._locked
        self._server = None
        self._file = None

    def _locked(self, function):
        with self._lock:
            return function()

    @property
    def info(self):
        return {"pid": os.getpid(), "port": self._server.server_address[1], "token": self.token,
                "kind": self.host.kind, "name": self.name, "file": self.host.file_name()}

    def start(self):
        self._server = _TCPServer(("127.0.0.1", 0), _Handler)
        self._server.session = self
        threading.Thread(target=self._server.serve_forever, daemon=True, name="meshmaster session").start()
        self._write_file()
        return self

    def stop(self):
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._file is not None:
            with contextlib.suppress(OSError):
                self._file.unlink()
            self._file = None

    def _write_file(self):
        folder = sessions_folder()
        folder.mkdir(parents=True, exist_ok=True)
        self._file = folder / f"{os.getpid()}-{self.info['port']}.json"
        descriptor = os.open(self._file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # the token is a secret
        with os.fdopen(descriptor, "w") as handle_:
            json.dump(self.info, handle_)

    def answer(self, raw):
        """The reply (a dict) for one line from a client."""
        try:
            request = json.loads(raw)
            if not isinstance(request, dict):
                raise ValueError("a request is a JSON object")
        except ValueError as error:
            return {"ok": False, "error": f"Could not read the request: {error}"}
        if not hmac.compare_digest(str(request.get("token", "")), self.token):
            return {"ok": False, "error": "Wrong token. Read it from the session file again."}
        op = request.get("op")
        if op == "ping":  # nothing to change, so it does not wait for the window's turn
            return handle(self.host, request)
        if op == "stop":
            if self.host.kind != "headless":
                return {"ok": False, "error": "Turn this off in the window (Tools > Let an assistant connect)."}
            self.stop_requested.set()
            return {"ok": True}
        try:
            reply = self._call(lambda: handle(self.host, request))
        except Exception as error:  # a bug in a handler must not kill the connection
            reply = {"ok": False, "error": f"{type(error).__name__}: {error}"}
        if self.on_activity is not None:
            self.on_activity(op)
        return reply


# ---- the client ----------------------------------------------------------------------

def request(info, op, timeout=REQUEST_TIMEOUT, **fields):
    """Send one request to the session described by info and give back the reply (a dict)."""
    message = json.dumps({"token": info["token"], "op": op, **fields}) + "\n"
    try:
        with socket.create_connection(("127.0.0.1", info["port"]), timeout=timeout) as sock:
            sock.sendall(message.encode())
            line = sock.makefile().readline()
    except OSError as error:
        raise SessionError(f"Could not reach the session on port {info['port']}: {error}") from error
    if not line:
        raise SessionError(f"The session on port {info['port']} closed the connection without answering.")
    return json.loads(line)


def list_sessions():
    """The sessions that answer, each as its info dict (pid, port, token, kind, name, file). Files left by
    sessions that are gone are removed."""
    found = []
    folder = sessions_folder()
    for path in sorted(folder.glob("*.json")) if folder.exists() else []:
        try:
            info = json.loads(path.read_text())
            reply = request(info, "ping", timeout=3)
        except (OSError, ValueError, SessionError):
            with contextlib.suppress(OSError):
                path.unlink()
            continue
        if reply.get("ok"):
            found.append({**info, "file": reply.get("file")})
    return found


def describe_session(info):
    name = f" {info['name']}" if info.get("name") else ""
    file = f", {info['file']}" if info.get("file") else ""
    return f"{info['kind']}{name} (pid {info['pid']}, port {info['port']}{file})"


def find_session(selector=None):
    """The one running session (its info), or the one named by selector: its name, its pid, or its kind
    ("window" or "headless"). Raises SessionError when there is none, or more than one to choose from."""
    running = list_sessions()
    if selector is not None:
        running = [s for s in running if selector in (s.get("name"), str(s["pid"]), s["kind"])]
    if not running:
        what = "" if selector is None else f" matching {selector!r}"
        raise SessionError(f"There is no MeshMaster session{what} running. Start one with "
                           "`meshmaster session serve`, or in the window turn on Tools > Let an assistant connect.")
    if len(running) > 1:
        names = "; ".join(describe_session(s) for s in running)
        raise SessionError(f"There is more than one MeshMaster session running ({names}). Choose one with "
                           "--session (a name, a pid, \"window\" or \"headless\").")
    return running[0]


def wait_until_stopped(server, poll=0.2):
    """Block until the server is asked to stop (or Ctrl+C)."""
    try:
        while not server.stop_requested.wait(poll):
            time.sleep(0)
    except KeyboardInterrupt:
        pass
