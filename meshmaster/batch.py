"""Running scripts from the command line (no Qt, no 3D view: the mesh kernel and the project only)."""
import sys
from pathlib import Path

from meshmaster import settings
from meshmaster.project import Project, error_line
from meshmaster.sandbox import ScriptRejected, use_settings


class ScriptFailed(Exception):
    """A script did not run. The message says which one and why, with the line when it is known."""

    def __init__(self, message, source=None, line=None):
        super().__init__(message)
        self.source, self.line = source, line


def run_source(project, source, label):
    """Run source on the project as one undo step; a failure becomes a ScriptFailed naming the label and line."""
    try:
        project.run_source(source)
    except Exception as error:
        if isinstance(error, ScriptRejected):  # its message already names the line
            raise ScriptFailed(f"{label}: {error}", source, error.line) from error
        line = error_line(error)
        where = f"{label}, line {line}" if line else label
        raise ScriptFailed(f"{where}: {type(error).__name__}: {error}", source, line) from error
    finally:
        sys.stdout.write(project.last_output)


def read_script(path):
    try:
        return Path(path).read_text()
    except (OSError, UnicodeDecodeError) as error:
        raise ScriptFailed(f"{path}: could not be read: {error}") from error


def run_files(paths, project=None, stored=()):
    """A project (new unless one is given) after running the script files, then the stored scripts named in
    stored, each as one undo step. Raises ScriptFailed on the first that fails."""
    project = Project.new() if project is None else project
    if project.script_folder is None:
        project.script_folder = Path.cwd()  # from the command line, scripts may use files in the current folder
    for path in paths:
        run_source(project, read_script(path), str(path))
    for name in stored:
        if name not in project.scripts:
            raise ScriptFailed(f"There is no script named {name!r} in this project.")
        run_source(project, project.scripts[name], f"script {name!r}")
    return project


def save(project, path):
    """Write the project (.meshmaster) or all its models as one file (.stl, .3mf or .glb), by the file's extension."""
    suffix = Path(path).suffix.lower()
    if suffix == ".meshmaster":
        project.save(path)
    elif suffix in settings.SAVE_EXPORTS:
        if not project.models:
            raise ScriptFailed(f"{path}: there is nothing to save, the project has no models.")
        project.select(list(project.models))
        getattr(project, settings.SAVE_EXPORTS[suffix])(path)
    else:
        raise ScriptFailed(f"{path}: --save writes {settings.SAVE_KINDS} files.")


def render(project, args):
    """After the scripts, write the picture --render asked for (nothing when it was not asked for)."""
    if not args.render:
        return
    try:
        project.render(args.render, view=args.view, size=args.size)
    except (ValueError, OSError) as error:
        raise ScriptFailed(f"{args.render}: {error}") from error


def run(args):
    """The headless run for parsed arguments; returns the exit code (0, or 1 with the reason on stderr)."""
    use_settings()
    try:
        project = None
        if args.file:
            try:
                project = Project.open(args.file)
            except (OSError, ValueError, KeyError) as error:
                raise ScriptFailed(f"could not open {args.file}: {error}") from error
        project = run_files(args.run or [], project, args.run_stored or [])
        for name in args.save or []:
            save(project, name)
        render(project, args)
    except ScriptFailed as error:
        print(f"meshmaster: {error}", file=sys.stderr)
        return 1
    return 0
