import contextlib
import io
import re
from dataclasses import replace
from pathlib import Path
from typing import Literal, Optional, Sequence, Union

import numpy as np
import smlibpy
from smlibpy import KernelError, Mesh, ModelingError, export_stl, import_stl

from meshmaster import sandbox
from meshmaster.api_types import (About, Axis, Color, Count3, Curve, Direction, Ease, GroupOrName, Hold, Item, Items, ModelOrName, Side, Models, Path as FilePath,
                                  PlaneOrName, Point, View)
from meshmaster import (color_files, colors, faces, files, geometry, lettering, joints as joinery, lookup, naming, photos, reshape, settings,
                        shapes, solids)
from meshmaster.booleans import combine, combine_stoppable
from meshmaster.faces import flat_face  # also imported from here by tests and scripts
from meshmaster.files import FILE_FORMAT, ProjectFileError  # noqa: F401  (imported from here elsewhere)
from meshmaster.measure import Measurement, face_item, face_middle, measure, plane_item
from meshmaster.model import UNIT_TO_CM, Group, Model, Plane  # noqa: F401  (imported from here elsewhere)
from meshmaster.selection import Edge, Face, Selection, Vertex
from meshmaster.shells import overlapping_shells

# Booleans on more triangles than the boolean_warning_triangles setting are warned about before they start:
# they can take a long time. This is the setting's built-in value, kept as a name for code that refers to it.
LARGE_BOOLEAN_TRIANGLES = 100_000

UnitName = Literal["millimeter", "centimeter", "inch"]

VIEW_NAMES = ("top", "bottom", "front", "back", "left", "right", "fit", "fit selection")


class BooleanPlan:
    """Everything a boolean needs, checked up front. `base` and `cutters` are Meshes with outward surfaces."""

    def __init__(self, operation, keep_originals, base, cutters, models, name=None, lead=None):
        self.name = name
        self.lead = lead  # the model A, whose color and opacity the result takes (None: the first of models)
        self.operation = operation
        self.keep_originals = keep_originals
        self.base = base
        self.cutters = cutters
        self.models = models
        self.triangles = sum(len(m.triangles) for m in base + cutters)

    @property
    def is_large(self):
        return self.triangles > settings.get().boolean_warning_triangles


def _outward(model):
    """The model's mesh with its surface pointing outward. A mesh that was mirrored or turned inside out has a
    negative volume, and the kernel's booleans refuse it, so its triangles are reversed here."""
    mesh = model.mesh
    if mesh.volume >= 0:
        return mesh
    return Mesh(mesh.vertices, mesh.triangles[:, [0, 2, 1]])


def _kernel_words(error):
    """The kernel's message, first line only: enough to say why, without its internals."""
    text = str(error).strip().splitlines()[0] if str(error).strip() else type(error).__name__
    return text[:200]


SOURCE_NAME = "<script>"


def _short(value):
    """A number rounded to 6 significant digits, so printed descriptions are readable."""
    return 0.0 if abs(value) < 1e-9 else float(f"{float(value):.6g}")


def error_line(error):
    """The line of the script an error was raised from (as run_source ran it), or None when it was not raised
    from the script's own lines."""
    line = None
    tb = error.__traceback__
    while tb is not None:
        if tb.tb_frame.f_code.co_filename == SOURCE_NAME:
            line = tb.tb_lineno
        tb = tb.tb_next
    return line


_HEADER_START = "# --- MeshMaster script header: opens the project (left off when the script is imported) ---"
_HEADER_END = "# --- end of header ---"


class Project:
    def __init__(self):
        self.unit = "centimeter"
        self.models = []
        self.groups = []
        self.transform_groups = True
        self._undo = []
        self._redo = []
        self.scripts = {}
        self.planes = []
        self.views = []  # saved camera views (model.SavedView), in the order shown; display state, not undo steps
        self.camera = None  # the view on screen when last saved (model.SavedView), restored on open; or None
        self._listeners = []  # told what changed; see subscribe()
        self.selected = Selection(self, on_change=lambda: self._notify("selection"))
        self.pick_single_triangles = False  # a pick takes one triangle, not the whole flat face
        self._measured = None  # (what was measured, the result), so the same selection is not measured twice
        # id(model) -> (mesh before, mesh after, matrix) for each model's latest transform. The 3D view uses it
        # to move what it has drawn instead of working the drawing out again. Not part of undo or the file.
        self.last_moves = {}
        self._view_requests = []  # views a script asked for, for the window to show (see set_view)
        self._running = False  # a script is running (see run_source)
        self._deferred = None  # while a set, changes are collected there (see deferring)
        self.script_folder = None  # the one folder scripts may read and write files in (None: no files)
        self.attached_folder = None  # photos attached to a request to the assistant, which add_photo may also use
        self.namespace = None  # the variables the last run left, for run_line to use (see run_source)
        self.last_output = ""  # what the last run or line printed
        self.last_skipped = []  # names of models the last split's plane did not cut
        self.dirty = False  # True once the project has changed since it was last saved or opened
        self._saved_top = None  # the newest undo step when the project was last saved (None: no steps)
        self._display_changed = False  # hide, show, wireframe, color or opacity since the last save: not undo steps

    def __repr__(self):
        def count(n, word):
            return f"{n} {word}{'' if n == 1 else 's'}"
        return (f"<Project: {count(len(self.models), 'model')}, {count(len(self.planes), 'plane')}, "
                f"{count(len(self.groups), 'group')}, {count(len(self.scripts), 'script')}>")

    __str__ = __repr__

    @classmethod
    def new(cls) -> "Project":
        """Make a new, empty project in the default unit from the settings.

        Returns:
            The new project.
        """
        project = cls()
        project.unit = settings.get().default_unit
        return project

    @classmethod
    def open(cls, path: FilePath) -> "Project":
        """Open the project saved at `path`.

        Args:
            path: the project file.

        Returns:
            The opened project, with no unsaved changes.

        Raises:
            ProjectFileError: when the file cannot be read as a project; the message says why, for the person.
        """
        project = files.read(path, cls())
        project.dirty = False
        return project

    def add_script(self, name: str, source: str) -> None:
        """Keep a script in the project, by name.

        The script is saved with the project. This is not an undo step. A script already stored under the same name
        is replaced.

        Args:
            name: the name to keep the script under.
            source: the Python code of the script.
        """
        self.scripts[name] = source
        self._display_change()

    def remove_script(self, name: str) -> None:
        """Take a script out of the project. This is not an undo step.

        Args:
            name: the name of a stored script.

        Raises:
            ValueError: when the project has no script by that name.
        """
        if name not in self.scripts:
            raise ValueError(f"There is no script named {name!r} in this project.")
        del self.scripts[name]
        self._display_change()

    def run_script(self, name: str) -> None:
        """Run a stored script on this project, as one undo step.

        One undo takes back everything the script did. A script that fails changes nothing, and the error goes on
        up. The script is given `project`.

        Args:
            name: the name of a stored script.

        Raises:
            ValueError: when the project has no script by that name.
        """
        if name not in self.scripts:
            raise ValueError(f"There is no script named {name!r} in this project.")
        self.run_source(self.scripts[name])

    def run_source(self, source: str) -> None:
        """Run Python source on this project (it is given `project`), as one undo step, in locked-down Python.

        The source is checked before anything runs: it may not import, use names that start with an underscore,
        open files, or reach other ways out (see meshmaster.sandbox), or ScriptRejected (a ValueError) says which
        line. It may use `math`, and files only inside `script_folder`. Source that fails changes nothing, and the
        error goes on up: error_line says which line of the source it was. The run starts with no variables of its
        own, so a script stands on its own; the ones it makes stay afterward for run_line to use, and what it
        prints is kept in last_output.

        Args:
            source: the Python code to run.
        """
        tree = sandbox.check(source)
        namespace = sandbox.namespace(self)
        self._run(compile(tree, SOURCE_NAME, "exec"), namespace)
        self.namespace = namespace

    def run_line(self, line: str) -> Optional[str]:
        """Run one line of Python, as one undo step.

        An expression (project.find()) gives back its value as text; a statement runs and gives back None. A line
        that fails changes nothing, and the error goes on up. The line can use, and make, variables that stay from
        line to line and from the last run_source.

        Args:
            line: one line of Python code.

        Returns:
            The value of an expression as text (its repr), or None for a statement or an expression that is None.
        """
        if self.namespace is None:
            self.namespace = sandbox.namespace(self)
        try:
            code = compile(sandbox.check(line.strip(), "eval"), SOURCE_NAME, "eval")
        except SyntaxError:
            self._run(compile(sandbox.check(line), SOURCE_NAME, "exec"), self.namespace)
            return None
        value = self._run(code, self.namespace)
        return None if value is None else repr(value)

    def _run(self, code, namespace):
        before = self._snapshot()
        steps = len(self._undo)
        self._running = True
        self.last_output = ""
        printed = io.StringIO()
        try:
            with contextlib.redirect_stdout(printed), sandbox.time_limit(SOURCE_NAME):
                value = eval(code, namespace)
        except BaseException:
            self.last_output = printed.getvalue()
            del self._undo[steps:]
            self._view_requests.clear()
            self._restore(before)
            self._notify("content")
            raise
        finally:
            self._running = False
        self.last_output = printed.getvalue()
        if self._view_requests:
            self._notify("view")
        if len(self._undo) > steps:  # the steps the source made become one
            del self._undo[steps:]
            self._undo.append((before, self._snapshot()))
            self._redo.clear()
            self.dirty = True
            self._notify("content")
        return value

    def export_script(self, name: str, path: FilePath, project_path: Optional[FilePath] = None) -> None:
        """Write a stored script as a standalone .py file that runs with `python file.py`.

        The file starts with a header that opens the project saved at `project_path` (or starts a new project),
        and then has the script's calls.

        Args:
            name: the name of a stored script.
            path: the .py file to write.
            project_path: the saved project the file should open, or None to start a new project.

        Raises:
            ValueError: when the project has no script by that name.
        """
        if name not in self.scripts:
            raise ValueError(f"There is no script named {name!r} in this project.")
        opens = f"Project.open({str(project_path)!r})" if project_path else "Project.new()"
        header = (f"{_HEADER_START}\n# Run with:  python {Path(path).name}\n"
                  f"from meshmaster.project import Project\n\nproject = {opens}\n{_HEADER_END}\n")
        Path(path).write_text(header + self.scripts[name].lstrip("\n"))

    def import_script(self, path: FilePath, name: Optional[str] = None) -> str:
        """Keep the Python file at `path` as a script of this project.

        A header written by export_script is left off, as the script is given `project` when it runs.

        Args:
            path: the Python file to read.
            name: the name to keep it under; None: the file's name, without .py. A number is added when the name
                is taken.

        Returns:
            The name the script was kept under.
        """
        text = Path(path).read_text()
        start, end = text.find(_HEADER_START), text.find(_HEADER_END)
        if start == 0 and end > 0:
            text = text[end + len(_HEADER_END):].lstrip("\n")
        name = name or Path(path).stem
        unique, n = name, 1
        while unique in self.scripts:
            n += 1
            unique = f"{name} {n}"
        self.add_script(unique, text)
        return unique

    # The selection lives in self.selected. These names read and write one kind of it at a time.

    @property
    def selection(self) -> list[Model]:
        """The selected models, in project order.

        Returns:
            The selected models, as a list. Assigning a list of models selects exactly those.
        """
        return self.selected.models

    @selection.setter
    def selection(self, models):
        self.selected.set_kind("model", models)

    @property
    def plane_selection(self) -> list[Plane]:
        """The selected planes.

        Returns:
            The selected planes, as a list. Assigning a list of planes selects exactly those.
        """
        return self.selected.planes

    @plane_selection.setter
    def plane_selection(self, planes):
        self.selected.set_kind("plane", planes)

    @property
    def face_selection(self) -> list[Face]:
        """The selected faces, in the order they were picked.

        Returns:
            The selected faces, as a list; each unpacks as (model, triangle indices).
        """
        return self.selected.faces

    @face_selection.setter
    def face_selection(self, faces):
        self.selected.set_kind("face", faces)

    @property
    def vertex_selection(self) -> list[Vertex]:
        """The selected corners (vertices) of models.

        Returns:
            The selected vertices, as a list.
        """
        return self.selected.vertices

    @property
    def edge_selection(self) -> list[Edge]:
        """The selected edges of models' solids, in the order they were picked.

        Returns:
            The selected edges, as a list (see solids.py).
        """
        return self.selected.edges

    def select(self, on: Optional[Items] = None) -> None:
        """Select exactly these things and nothing else.

        A group stands for all its members. Nothing (None or an empty list) selects nothing. Planes select as
        planes, as a click on one does in the window.

        Args:
            on: a model, plane or group, or its name, or a list of them; None: nothing.

        Example:
            project.select("Block")
            project.select(project.find(name="B*"))
        """
        self.selected.replace([] if on is None else on)

    @property
    def section_plane(self):
        """The plane that is the section view, or None. At most one plane is."""
        return next((p for p in self.planes if p.section != "off"), None)

    def set_section(self, plane: PlaneOrName, side: Literal["front", "back", "off"]) -> None:
        """Hide one side of a plane in the 3D view, or turn the section view off.

        Any other plane that was the section is turned off. This is display state, like hiding: nothing is cut and
        it is not an undo step.

        Args:
            plane: the plane, or its name.
            side: "front" hides where the plane's normal points, "back" hides the other side, "off" turns the
                section off.

        Raises:
            ValueError: when `side` is not "front", "back" or "off".
            ValueError: when the plane is not in the project.
        """
        if side not in ("off", "front", "back"):
            raise ValueError("A section side is off, front or back.")
        if not any(plane is p for p in self.planes):
            raise ValueError("That plane is not in the project.")
        others = [p for p in self.planes if p is not plane and p.section != "off"]
        if plane.section == side and not others:
            return
        for other in others:
            other.section = "off"
        plane.section = side
        self._display_change()

    def toggle_section(self, plane: PlaneOrName) -> None:
        """Switch the section view on this plane on or off.

        On, it keeps the side its normal points to (above an XY plane) and hides the other; flip_section swaps
        them.

        Args:
            plane: the plane, or its name.
        """
        self.set_section(plane, "off" if plane.section != "off" else "back")

    def flip_section(self, plane: PlaneOrName) -> None:
        """Hide the other side of a plane that is the section view.

        Args:
            plane: the plane, or its name.

        Raises:
            ValueError: when the plane is not the section view.
        """
        if plane.section == "off":
            raise ValueError("The plane is not the section view.")
        self.set_section(plane, "back" if plane.section == "front" else "front")

    def next_view_name(self):
        taken = {v.name for v in self.views}
        number = len(self.views) + 1
        while f"View {number}" in taken:
            number += 1
        return f"View {number}"

    def add_view(self, view):
        """Keep a camera view in the list. Display state: the project becomes changed, with no undo step."""
        self.views.append(view)
        self._display_change()
        return view

    def rename_view(self, index, name):
        name = name.strip()
        if not name:
            raise ValueError("A view needs a name.")
        if name != self.views[index].name:
            self.views[index] = self.views[index].renamed(name)
            self._display_change()

    def delete_view(self, index):
        del self.views[index]
        self._display_change()

    def move_view(self, index, new_index):
        """Move a saved view to another place in the list."""
        new_index = max(0, min(len(self.views) - 1, new_index))
        if new_index != index:
            self.views.insert(new_index, self.views.pop(index))
            self._display_change()

    def select_face(self, model: ModelOrName, index: int, add: bool = False) -> None:
        """Select the flat face that triangle `index` of a model belongs to.

        Without `add` the face replaces the selected faces, unless it is the only face already selected, in which
        case it is deselected. With `add` the face is added, or removed if it is already selected. A face is
        (model, triangle indices).

        Args:
            model: the model, or its name.
            index: the number of a triangle of the model's mesh; the face is the flat face it belongs to.
            add: True to add to (or remove from) the selected faces instead of replacing them.
        """
        solid = None if self.pick_single_triangles else solids.known(model.mesh)
        if solid is not None:  # a shaped model: its faces are the solid's (half of a split face is a face)
            region = solid.triangles_of(int(solid.face_of_triangle[index]))
        else:
            region = flat_face(model.mesh, index, single=self.pick_single_triangles)
        self._pick_one_kind(Face(model, region), "face", add)

    def select_vertex(self, model: ModelOrName, index: int, add: bool = False) -> None:
        """Select a corner (vertex) of a model, with the same rules as a face.

        Other kinds of selection stay selected.

        Args:
            model: the model, or its name.
            index: the number of the vertex in the model's mesh.
            add: True to add to (or remove from) the selected vertices instead of replacing them.
        """
        self._pick_one_kind(Vertex(model, index), "vertex", add)

    def _pick_one_kind(self, item, kind, add):
        """A pick that changes only its own kind. With `add` it toggles; without, it replaces that kind,
        except that picking the only selected item of the kind again deselects it."""
        if add:
            self.selected.toggle(item)
        elif self.selected.contains(item) and len(self.selected.items_of(kind)) == 1:
            self.selected.clear(kinds={kind})
        else:
            self.selected.replace([item], kinds={kind})

    def shift_pick_plane(self, plane, add=False):
        """A Shift-click on a plane: it replaces the other selected planes, or with add (Ctrl-Shift) joins
        them or leaves them if it is already selected. Selected faces and models are kept, as a Shift-click
        on a face keeps the planes."""
        if add:
            self.selected.toggle(plane)
        else:
            self.selected.replace([plane], kinds={"plane"})

    def measurement(self) -> Optional[Measurement]:
        """Angle and distances between the two selected items (faces or planes).

        Worked out from the selection each time; it is not saved with the project.

        Returns:
            The measurement between the two selected faces or planes, or None unless exactly two are selected.
        """
        if len(self.face_selection) + len(self.plane_selection) != 2:
            return None
        # Meshes are replaced, never edited, so the mesh itself identifies the geometry that was measured.
        what = ([(id(model.mesh), region) for model, region in self.face_selection],
                [(plane.origin.tobytes(), plane.normal.tobytes()) for plane in self.plane_selection])
        if self._measured is not None and self._measured[0] == what:
            return self._measured[2]
        items = [face_item(model, region) for model, region in self.face_selection]
        items += [plane_item(plane) for plane in self.plane_selection]
        meshes = [model.mesh for model, _ in self.face_selection]  # kept alive, so their ids stay theirs
        self._measured = (what, meshes, measure(*items))
        return self._measured[2]

    def add_plane_on_face(self, offset: float = 0.0) -> Plane:
        """Add a plane through the center of the one selected face, parallel to it, facing the same way.

        Args:
            offset: how far to move it along the face normal; positive is the way the face faces.

        Returns:
            The new plane.

        Raises:
            ValueError: when exactly one face is not selected.
        """
        if len(self.face_selection) != 1:
            raise ValueError("Select one face first.")
        model, region = self.face_selection[0]
        corners = np.asarray(model.mesh.vertices)[np.asarray(model.mesh.triangles)[list(region)]]
        first = corners[0]
        normal = np.cross(first[1] - first[0], first[2] - first[0])
        normal = normal / np.linalg.norm(normal)
        origin = np.unique(corners.reshape(-1, 3), axis=0).mean(axis=0) + float(offset) * normal
        return self.add_plane_at(origin, normal)  # the face stays selected, so another offset can follow

    def add_plane_parallel(self, offset: float = 0.0) -> Plane:
        """Add a plane parallel to the one selected plane, moved along its normal.

        Args:
            offset: how far to move it along the selected plane's normal.

        Returns:
            The new plane.

        Raises:
            ValueError: when exactly one plane is not selected.
        """
        if len(self.plane_selection) != 1:
            raise ValueError("Select one plane first.")
        plane = self.plane_selection[0]
        origin = np.asarray(plane.origin, dtype=float) + float(offset) * np.asarray(plane.normal, dtype=float)
        return self.add_plane_at(origin, plane.normal)  # the plane stays selected

    def find(self, kind: Literal["model", "plane", "group", "all"] = "model",
             name: Optional[Union[str, re.Pattern]] = None, group: Optional[GroupOrName] = None,
             selected: Optional[bool] = None) -> list[Union[Model, Plane, Group]]:
        """List the models, planes or groups of the project, narrowed by name, group or selection.

        Args:
            kind: "model", "plane", "group", or "all" for all three.
            name: only those with this name: exact; a wildcard pattern such as "peg*"; if it has regexp characters,
                a regular expression; or a compiled re.compile. None: any name.
            group: only members of this group (for models), the group or its name. None: any.
            selected: True for only the selected ones, False for only the others, None for both.

        Returns:
            A list of what matches, in project order.

        Raises:
            ValueError: when `kind` is not one of the four.

        Example:
            pegs = project.find(name="peg*")
            selected = project.find(kind="model", selected=True)
        """
        if kind not in ("model", "plane", "group", "all"):
            raise ValueError(f"kind must be \"model\", \"plane\", \"group\" or \"all\", not {kind!r}")
        pools = {"model": self.models, "plane": self.planes, "group": self.groups}
        found = [i for k in (pools if kind == "all" else [kind]) for i in pools[k]]
        if name is not None:
            fits = lookup.matcher(name)
            found = [i for i in found if fits(i.name)]
        if group is not None:
            members = lookup.one(self, group, ("group",), "project.find").members
            found = [i for i in found if any(i is m for m in members)]
        if selected is not None:
            chosen = [*self.selection, *self.plane_selection]
            found = [i for i in found if any(i is c for c in chosen) == bool(selected)]
        return found

    def get(self, name: str) -> Union[Model, Plane, Group]:
        """Get the one model, plane or group called `name`.

        Args:
            name: the name, or a pattern that fits exactly one.

        Returns:
            The one match.

        Raises:
            ValueError: when there is no match, or more than one.
        """
        return lookup.by_name(self, name)

    def select_all(self) -> None:
        """Select every model.

        Planes and faces are deselected, as with any other change of selection.
        """
        self.select(self.models)

    def invert_selection(self) -> None:
        """Select the models that are not selected, and deselect the ones that are.
        """
        self.select([m for m in self.models if not any(m is x for x in self.selection)])

    @property
    def undo_steps(self) -> int:
        """The number of steps undo can take back, so a caller can tell how many a piece of work added.

        Returns:
            How many undo steps there are right now.
        """
        return len(self._undo)

    def can_undo(self) -> bool:
        """Say whether there is a step to undo.

        Returns:
            True when undo has something to take back.
        """
        return bool(self._undo)

    def group_of(self, model: ModelOrName) -> Optional[Group]:
        """Find the group a model is in.

        Args:
            model: the model, or its name.

        Returns:
            The first group the model is a member of, or None when it is in none.
        """
        return next((g for g in self.groups if any(m is model for m in g.members)), None)

    def _targets(self):
        """The models a transform acts on: the selection, widened to whole groups when transform_groups is on."""
        if not self.transform_groups:
            return list(self.selection)
        wanted = set()
        for model in self.selection:
            group = self.group_of(model)
            wanted.update(id(m) for m in (group.members if group else [model]))
        return [m for m in self.models if id(m) in wanted]

    def movable_planes(self):
        """The selected planes a transform acts on: all but the locked photos."""
        return [p for p in self.plane_selection if not p.locked]

    def can_scale(self):
        """Whether the selection can be scaled: planes cannot, unless they hold photos. (With a photo in it, only by
        one factor for all axes.)"""
        planes = self.movable_planes()
        return bool(self.selection or planes) and all(p.photo is not None for p in planes)

    def _extent_points(self):
        """Points around everything a transform acts on; around the locked photos if nothing else is selected."""
        points = [m.mesh.vertices for m in self._targets()]
        points += [p.extent_points for p in self.movable_planes()]
        return points or [p.extent_points for p in self.plane_selection]

    def _selection_center(self):
        """The middle of the selected models and planes together."""
        points = self._extent_points()
        if not points:
            raise ValueError("nothing selected to transform")
        pts = np.vstack(points)
        return (pts.max(axis=0) + pts.min(axis=0)) / 2

    def pick(self, item, add=False):
        """A click on a model or plane. Without `add` it replaces the selection with the item. With `add`
        (Ctrl) it adds the item, or removes it if it is already selected; faces and vertices are deselected
        either way, as a plain click always has."""
        if add:
            self.selected.clear(kinds={"face", "vertex"})
            self.selected.toggle(item)
        else:
            self.selected.replace([item])

    def _snapshot(self):
        return {
            "unit": self.unit,
            "pairs": [(m, m.mesh) for m in self.models],
            "names": [(m, m.name) for m in self.models],
            "looks": [(m, m.color, m.opacity) for m in self.models],  # color and opacity are undo steps
            "groups": [(g, g.name, list(g.members)) for g in self.groups],
            "selection": list(self.selection),
            "picked": self.selected.items(),  # every kind, so undo gives back the faces or edges a step was made on
            "planes": list(self.planes),
            "plane_hidden": [(p, p.hidden) for p in self.planes],
            "plane_names": [(p, p.base, p.renamed) for p in self.planes],
            "plane_geometry": [(p, p.origin.copy(), p.normal.copy()) for p in self.planes],
            "photos": [(p, p.photo, p.locked) for p in self.planes],
        }

    def _restore(self, snap):
        self.unit = snap["unit"]
        self.face_selection = []
        self.models = [m for m, _ in snap["pairs"]]
        for model, mesh in snap["pairs"]:
            model.mesh = mesh
        for model, name in snap["names"]:
            model.name = name
        for model, color, opacity in snap.get("looks", ()):
            model.color, model.opacity = color, opacity
        self.groups = [g for g, _, _ in snap["groups"]]
        for group, name, members in snap["groups"]:
            group.name = name
            group.members = list(members)
        self.selection = list(snap["selection"])
        self.planes = list(snap["planes"])
        for plane, hidden in snap["plane_hidden"]:
            plane.hidden = hidden
        for plane, base, renamed in snap["plane_names"]:
            plane.base, plane.renamed = base, renamed
        for plane, origin, normal in snap["plane_geometry"]:
            plane.origin, plane.normal = origin.copy(), normal.copy()
        for plane, photo, locked in snap["photos"]:
            plane.photo, plane.locked = photo, locked
        if "picked" in snap:
            self.selected.replace(snap["picked"])  # meshes are back as they were, so faces and edges fit again
        self.plane_selection = [p for p in self.plane_selection if any(p is q for q in self.planes)]

    def _commit(self, before):
        self._undo.append((before, self._snapshot()))
        self._redo.clear()
        self.dirty = True
        self._notify("content")

    def subscribe(self, listener):
        """Call `listener(what)` after each change, `what` being a set of the kinds of change:
        "content" (models, planes, groups, names, unit: anything undo covers), "selection", "display"
        (hidden, shown, wireframe, color, opacity) and "saved". Returns a function that stops the listening."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener) if listener in self._listeners else None

    def _notify(self, *what):
        if self._deferred is not None:
            self._deferred.update(what)
            return
        for listener in list(self._listeners):
            listener(set(what))

    @contextlib.contextmanager
    def deferring(self):
        """While active, changes are not announced; they are announced together, once, when it ends. Lets a script
        run on another thread while the window (which listens) is touched only from its own thread."""
        self._deferred = set()
        try:
            yield
        finally:
            pending, self._deferred = self._deferred, None
            if pending:
                self._notify(*pending)

    def _transform(self, matrix):
        """Apply a 4 x 4 matrix (see geometry.py) to the selected models and planes, as one undo step."""
        if not self.selection and not self.plane_selection:
            raise ValueError("nothing selected to transform")
        planes = self.movable_planes()
        if not self.selection and not planes:
            raise ValueError("The photo is locked. Unlock it to move, turn or resize it.")
        if any(p.photo is not None for p in planes) and not geometry.is_similarity(matrix):
            raise ValueError("A photo keeps its proportions: scale it by the same factor in every direction.")
        before = self._snapshot()
        flips = geometry.reflects(matrix)
        for model in self._targets():
            old = model.mesh
            # A mirror turns the surface inside out unless the triangles are reversed.
            triangles = old.triangles[:, [0, 2, 1]] if flips else old.triangles
            model.mesh = Mesh(geometry.apply(matrix, old.vertices), triangles)
            self.last_moves[id(model)] = (old, model.mesh, matrix)
        for plane in planes:
            if plane.photo is not None:
                plane.photo = plane.photo.moved(matrix)
            origin = geometry.apply(matrix, plane.origin[None, :])[0]
            tip = geometry.apply(matrix, (plane.origin + plane.normal)[None, :])[0]
            normal = tip - origin
            plane.origin = origin
            plane.normal = normal / np.linalg.norm(normal)
        self._commit(before)

    def transform_by(self, matrix: Sequence[Sequence[float]]) -> None:
        """Move, turn or scale the selection by a 4 x 4 matrix, as one undo step.

        Args:
            matrix: a 4 x 4 transformation matrix (see geometry.py), as a list of four rows of four numbers.

        Raises:
            ValueError: when no model or plane is selected.
        """
        self._transform(np.asarray(matrix, dtype=float))

    def transform_targets(self):
        """The models a transform acts on: the selection, widened to whole groups when that is switched on."""
        return self._targets()

    # ---- bend, taper and twist

    def plan_reshape(self, kind, amount, axis=None, toward=None, hold="start", part=None, curve=None):
        """Work out a bend, taper or twist of the selected models, for `reshaped` and `apply_reshape`."""
        points = [m.mesh.vertices for m in self._targets() if len(m.mesh.vertices)]
        if not points:
            raise ValueError("Select one or more models to reshape.")
        points = np.vstack(points)
        low, high = points.min(axis=0), points.max(axis=0)
        size = high - low
        if axis is None:
            index = 2 - int(np.argmax(size[::-1]))  # the longest way; upright when there is a tie
        elif axis in ("x", "y", "z"):
            index = "xyz".index(axis)
        else:
            raise ValueError(f'axis must be "x", "y" or "z", not {axis!r}')
        if hold not in reshape.HOLDS:
            raise ValueError(f'hold must be "start", "end" or "middle", not {hold!r}')
        if size[index] <= 1e-9:
            raise ValueError("The selection has no length that way, so it cannot be reshaped along it.")
        first, last = (0.0, 1.0) if part is None else (float(v) for v in part)
        if not 0.0 <= first < last <= 1.0:
            raise ValueError("part is where to start and stop, from 0 (one end) to 1 (the other), such as (0.5, 1).")
        curves = {"taper": reshape.CURVES, "twist": reshape.TWIST_CURVES}.get(kind, ("straight",))
        if curve is None:  # a part that blends into the rest, unless told otherwise
            curve = "smooth" if part is not None and kind != "bend" else "straight"
        elif curve not in curves:
            raise ValueError(f"curve must be one of {', '.join(curves)}, not {curve!r}")
        amount = float(amount)
        if not np.isfinite(amount):
            raise ValueError("The amount must be a number.")
        direction = (0.0, 0.0, 0.0)
        if kind == "bend":
            across = [i for i in range(3) if i != index]
            if toward is None:
                direction = np.eye(3)[min(across, key=lambda i: size[i])]  # the way it is thinnest
            else:
                direction = self._direction_of(toward)
                direction = direction - direction[index] * np.eye(3)[index]
                if np.linalg.norm(direction) < 1e-6:
                    raise ValueError("A bend cannot go toward an end of the shape, only to one of its sides.")
                direction = direction / np.linalg.norm(direction)
        plan = reshape.Reshape(kind, amount, index, float(low[index] + first * size[index]),
                               float(low[index] + last * size[index]), tuple((low + high) / 2), tuple(direction), hold, curve)
        if kind == "bend":
            most = plan.sharpest_bend(points)
            if abs(amount) > most * (1 + 1e-9):
                raise ValueError(f"That bend is too sharp: the inside would fold into itself. The most here is "
                                 f"{int(most * 0.99)} degrees." if most < 360 else
                                 "A bend can go once around, 360 degrees, and no further.")
        elif kind == "taper" and amount < reshape.LEAST_TAPER:
            raise ValueError(f"A taper must be at least {reshape.LEAST_TAPER:g} (1 leaves the size as it is).")
        elif kind == "twist" and abs(amount) > reshape.MOST_TWIST:
            raise ValueError(f"A twist can be at most {reshape.MOST_TWIST:g} degrees.")
        return plan

    def reshaped(self, plan, add_triangles=True):
        """[(model, mesh)] as `apply_reshape` would leave the selected models. Nothing is changed."""
        done = []
        for model in self._targets():
            vertices, triangles = np.asarray(model.mesh.vertices), np.asarray(model.mesh.triangles)
            if not len(triangles):
                continue
            if add_triangles:
                vertices, triangles = reshape.cut(vertices, triangles, plan)
            done.append((model, Mesh(plan.move(vertices), triangles)))
        return done

    def apply_reshape(self, plan, add_triangles=True):
        """Bend, taper or twist the selected models as planned, as one undo step."""
        done = self.reshaped(plan, add_triangles)
        before = self._snapshot()
        for model, mesh in done:
            model.mesh = mesh
        self._commit(before)

    def bend(self, degrees: float, toward: Optional[Side] = None, axis: Optional[Axis] = None,
             hold: Hold = "start", part: Optional[Sequence[float]] = None, add_triangles: bool = True) -> None:
        """Bend the selected models into an arc, together, as one undo step.

        The middle line keeps its length. One end stays where it is and the rest curves away from it.

        Args:
            degrees: how far to bend, from one end to the other: 90 makes a quarter circle, 360 a ring. A negative
                angle bends the other way.
            toward: the side it curves to: "left", "right", "front", "back", "top" or "bottom", or a direction
                (x, y, z). None: across the way the models are thinnest, toward plus.
            axis: the long way of the shape, "x", "y" or "z", which is bent. None: the longest way.
            hold: what stays still: "start" (the low end: bottom, left or front), "end" (the other end) or "middle".
            part: which part of the length to bend, from 0 (the start) to 1 (the end), such as (0.5, 1) for the upper
                half. The rest stays straight. None: all of it.
            add_triangles: cut long triangles into shorter ones, only where needed, so that the bend is smooth.

        Raises:
            ValueError: when no model is selected, or a value is not valid.
            ValueError: when the bend is so sharp that the inside would fold into itself; the message says the most.

        Example:
            arm = project.add_shape("cylinder", diameter=8, height=60)
            project.bend(45, toward="right", on=arm)
        """
        self.apply_reshape(self.plan_reshape("bend", degrees, axis, toward, hold, part), add_triangles)

    def taper(self, factor: float, axis: Optional[Axis] = None, hold: Hold = "start",
              part: Optional[Sequence[float]] = None, add_triangles: bool = True,
              curve: Optional[Curve] = None) -> None:
        """Make one end of the selected models narrower or wider than the other, together, as one undo step.

        Args:
            factor: the size of the far end compared with the end that is held: 0.5 is half as wide, 2 twice.
            axis: the long way of the shape, "x", "y" or "z". None: the longest way.
            hold: which place keeps its size: "start" (the low end: bottom, left or front), "end" (the other end)
                or "middle" (both ends then get the size `factor` gives).
            part: which part of the length changes width, from 0 (the start) to 1 (the end), such as (0.5, 1). What is
                past it keeps the width it has there. None: all of it.
            add_triangles: cut long triangles into shorter ones, only where needed, so that the sides can curve.
            curve: how the sides run: "straight"; "smooth", starting and ending gently; "bulge", rounded out; or
                "hollow", like the bell of a trumpet. None: "smooth" with `part`, otherwise "straight".

        Raises:
            ValueError: when no model is selected, or a value is not valid (the factor must be at least 0.01).

        Example:
            sleeve = project.add_shape("cylinder", diameter=12, height=40)
            project.taper(0.6, on=sleeve)
        """
        self.apply_reshape(self.plan_reshape("taper", factor, axis, None, hold, part, curve), add_triangles)

    def twist(self, degrees: float, axis: Optional[Axis] = None, hold: Hold = "start",
              part: Optional[Sequence[float]] = None, add_triangles: bool = True,
              curve: Optional[Ease] = None) -> None:
        """Turn one end of the selected models against the other, together, as one undo step.

        Args:
            degrees: how far the far end turns, counterclockwise seen from the tip of the axis.
            axis: the long way of the shape, "x", "y" or "z", which it turns about. None: the longest way.
            hold: what stays still: "start" (the low end: bottom, left or front), "end" (the other end) or "middle".
            part: which part of the length to twist, from 0 (the start) to 1 (the end). None: all of it.
            add_triangles: cut long triangles into shorter ones, only where needed, so that the twist is smooth.
            curve: "straight" twists evenly; "smooth" starts and ends gently. None: "smooth" with `part`, otherwise
                "straight".

        Raises:
            ValueError: when no model is selected, or a value is not valid (at most 3600 degrees).

        Example:
            post = project.add_shape("box", size=(10, 10, 80))
            project.twist(90, on=post)
        """
        self.apply_reshape(self.plan_reshape("twist", degrees, axis, None, hold, part, curve), add_triangles)

    def selection_extent(self) -> tuple[np.ndarray, np.ndarray]:
        """The middle and the size along X, Y and Z of the selected models and planes together.

        Returns:
            (center, size): two arrays of three numbers, the middle of the bounding box and its size, in the
            project's unit.

        Raises:
            ValueError: when nothing is selected.
        """
        points = self._extent_points()
        if not points:
            raise ValueError("nothing selected")
        pts = np.vstack(points)
        return (pts.max(axis=0) + pts.min(axis=0)) / 2, pts.max(axis=0) - pts.min(axis=0)

    def boolean(self, operation: Literal["union", "difference", "intersection"], keep_originals: bool = False,
                base: Optional[Union[Model, Group, str]] = None, name: Optional[str] = None,
                color_from: Optional[ModelOrName] = None) -> Model:
        """Combine the selected models into one new model.

        For a difference, the base is kept and every other selected model is cut away. With no base given, the
        first selected model in project order is the base. The new model is selected.

        In a script, a Boolean that is still working when the script's time is up (60 seconds unless the settings
        say otherwise), or when Stop is pressed, is ended there, and the script changes nothing. Many models that
        overlap can take very long in one call: join a few at a time, then join the results.

        Args:
            operation: "union", "difference" or "intersection".
            keep_originals: True to keep the models that were combined; False replaces them with the result.
            base: for a difference, the model (or group, or its name) that is kept; it must be selected.
                None: the first selected model.
            name: the name of the new model; None: "Union 1", "Subtraction 1" or "Intersection 1", counted on.
            color_from: the selected model (or its name) whose color and opacity the new model takes. None: the
                base of a difference (the piece kept), otherwise the first selected model.

        Returns:
            The new model.

        Raises:
            ValueError: when fewer than two models are selected.
            ValueError: when `base` is a model that is not selected, or a group with a member that is not.
            ValueError: when `color_from` is not one of the selected models.
            ValueError: when a selected model is made of parts that cut through each other.
            ValueError: when `operation` is not "union", "difference" or "intersection".
            ValueError: when the result is empty (for example, an intersection of models that do not overlap).

        Example:
            ball = project.add_shape("sphere", diameter=1, name="ball")
            project.select(["Block", ball])
            project.boolean("union", name="blob")
        """
        plan = self.plan_boolean(operation, keep_originals=keep_originals, base=base, name=name,
                                 color_from=color_from)
        word = {"union": "joining", "difference": "subtracting with", "intersection": "intersecting"}[operation]
        result = self._combine(operation, plan.base, plan.cutters, f"{word} {len(plan.models)} models")
        return self.finish_boolean(plan, result.vertices, result.triangles)

    @staticmethod
    def _combine(operation, base, cutters, doing):
        """The kernel's Boolean. While a script runs it is done where the time limit and Stop can end it."""
        if not sandbox.running():
            return combine(operation, base, cutters)
        return combine_stoppable(operation, base, cutters, lambda: sandbox.checkpoint(doing))

    def plan_boolean(self, operation, keep_originals=False, base=None, name=None, color_from=None):
        """Check a boolean and collect what the kernel needs. Raises ValueError for anything refused up front."""
        if len(self.selection) < 2:
            raise ValueError("a boolean needs at least two selected models")
        if isinstance(color_from, str):
            color_from = self.get(color_from)
        if color_from is not None and not any(color_from is m for m in self.selection):
            raise ValueError("the model the color comes from must be one of the selected models")
        if isinstance(base, Model) and not any(base is m for m in self.selection):
            raise ValueError("the base model must be one of the selected models")
        for model in self.selection:
            # Checked first: a model whose parts cut through each other is refused by the kernel, and the
            # refusal would not say why.
            pairs = overlapping_shells(model.mesh)
            if pairs:
                names = ", ".join(f"part {i + 1} and part {j + 1}" for i, j in pairs)
                raise ValueError(f"{model.name} is made of parts that cut through each other ({names}), so it "
                                 "cannot be combined. Fix the model in your modeling tool so its parts do not "
                                 "overlap, then import it again.")
        if operation == "difference":
            if isinstance(base, Group):
                kept = list(base.members)
                if not all(any(m is s for s in self.selection) for m in kept):
                    raise ValueError("every model in the base group must be selected")
            else:
                kept = [base if base is not None else self.selection[0]]
            cutters = [m for m in self.selection if not any(m is k for k in kept)]
            base_models = kept
        elif operation in ("union", "intersection"):
            base_models, cutters = list(self.selection), []
        else:
            raise ValueError(f"unknown boolean: {operation}")
        return BooleanPlan(operation=operation, keep_originals=keep_originals,
                           base=[_outward(m) for m in base_models], cutters=[_outward(m) for m in cutters],
                           models=list(self.selection), name=name,
                           lead=color_from if color_from is not None else base_models[0])

    def finish_boolean(self, plan, vertices, triangles):
        """Add the kernel's result to the project, replacing the operands unless they are kept."""
        if any(not any(m is existing for existing in self.models) for m in plan.models):
            raise ValueError("the models changed while the boolean was running, so nothing was made")
        if len(triangles) == 0:
            if plan.operation == "intersection":
                raise ValueError("The models do not overlap, so the intersection is empty.")
            raise ValueError("The result is empty, so nothing was made.")
        before = self._snapshot()
        label = {"union": "Union", "intersection": "Intersection", "difference": "Subtraction"}[plan.operation]
        result = Mesh(np.asarray(vertices), np.asarray(triangles))
        # The result is wireframe only when every model that went into it was; otherwise it is shaded.
        wireframe = all(m.wireframe for m in plan.models)
        # It takes the color and opacity of the model chosen for it; by default the base of a difference (the piece
        # kept), otherwise the first selected model.
        lead = plan.lead if plan.lead is not None else plan.models[0]
        chosen = (plan.name or "").strip()
        new = Model(result, load_unit=self.unit,
                    name=naming.unique_name(chosen, self.models) if chosen
                    else f"{label} {naming.next_number(label, self.models)}",
                    wireframe=wireframe, color=lead.color, opacity=lead.opacity)
        if not plan.keep_originals:
            self._remove_models(plan.models)
        self.models.append(new)
        self.selection = [new]
        self._commit(before)
        return new

    def translate(self, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> None:
        """Move the selected models and planes by a distance along each axis, as one undo step.

        Models in a group move with their whole group while transform_groups is on.

        Args:
            x: distance along x, in the project's unit.
            y: distance along y.
            z: distance along z.

        Raises:
            ValueError: when no model or plane is selected.

        Example:
            project.translate(x=5, on="Block")
        """
        self._transform(geometry.move_matrix([x, y, z]))

    @staticmethod
    def _about_point(about, middle):
        """The point a turn or a scale is about: None or "middle" is `middle`, "origin" is 0, 0, 0, or a point."""
        if about is None or (isinstance(about, str) and about == "middle"):
            return np.asarray(middle, dtype=float)
        if isinstance(about, str):
            if about == "origin":
                return np.zeros(3)
            raise ValueError('about must be a point (x, y, z), "middle" or "origin".')
        point = np.asarray(about, dtype=float)
        if point.shape != (3,):
            raise ValueError('about must be a point (x, y, z), "middle" or "origin".')
        return point

    def rotate(self, axis: Axis = "z", degrees: float = 0.0, about: About = None) -> None:
        """Turn the selected models and planes about an axis, as one undo step.

        Args:
            axis: "x", "y" or "z"; the axis runs through `about`.
            degrees: the angle, counterclockwise seen from the axis's tip.
            about: the point the axis goes through: None or "middle" is the middle of the selection, "origin" is
                (0, 0, 0), or a point (x, y, z).

        Raises:
            ValueError: when nothing is selected, or `about` is not a point, "middle" or "origin".

        Example:
            project.rotate("z", 90)
        """
        unit = {"x": [1, 0, 0], "y": [0, 1, 0], "z": [0, 0, 1]}[axis]
        center = self._about_point(about, self._selection_center())
        self._transform(geometry.rotate_matrix(unit, degrees, center))

    def scale(self, factor: Optional[float] = None, x: Optional[float] = None, y: Optional[float] = None,
              z: Optional[float] = None, about: About = None) -> None:
        """Scale the selected models, leaving `about` where it is, as one undo step.

        Give `factor` to scale all three directions alike, or `x`, `y` and `z` to scale each on its own.

        Args:
            factor: one factor for all three axes; None: use x, y and z.
            x: the factor along x when `factor` is None; None leaves x as it is.
            y: the factor along y when `factor` is None; None leaves y as it is.
            z: the factor along z when `factor` is None; None leaves z as it is.
            about: the point that stays put: None or "middle" is the middle of the selection, "origin" is
                (0, 0, 0), or a point (x, y, z).

        Raises:
            ValueError: when a plane without a photo is selected (planes can only be moved or rotated).
            ValueError: when a photo is selected and the factors are not all the same.
            ValueError: when nothing is selected, or `about` is not a point, "middle" or "origin".

        Example:
            project.scale(2)
            project.scale(x=2, z=0.5)
        """
        if any(p.photo is None for p in self.plane_selection):
            raise ValueError("Planes can only be moved or rotated.")
        if factor is not None:
            f = np.array([factor, factor, factor], dtype=float)
        else:
            f = np.array([x if x is not None else 1.0,
                          y if y is not None else 1.0,
                          z if z is not None else 1.0], dtype=float)
        center = self._about_point(about, self._selection_center())
        self._transform(geometry.scale_matrix(f, center))

    def select_face_toward(self, model: ModelOrName, side: Side, add: bool = False) -> None:
        """Select the largest flat face of a model that points toward a side.

        It must point within 2 degrees of it; on a round wall made of strips, the strip that points nearest
        (within 20 degrees) is taken.

        Args:
            model: the model, or its name.
            side: "top" (+z), "bottom" (-z), "front" (-y), "back" (+y), "left" (-x) or "right" (+x), or a
                direction as (x, y, z).
            add: True to add to (or remove from) the selected faces instead of replacing them.

        Raises:
            ValueError: for a side that is not one of those, or when no face of the model points that way.

        Example:
            project.select_face_toward(cake, "top")
        """
        self.select_face(model, self._triangle_toward(model, side), add)

    @staticmethod
    def _direction_of(side):
        """A side (a name or a direction) as a direction of length 1."""
        sides = {"top": (0, 0, 1), "bottom": (0, 0, -1), "front": (0, -1, 0), "back": (0, 1, 0),
                 "left": (-1, 0, 0), "right": (1, 0, 0)}
        if isinstance(side, str):
            if side not in sides:
                raise ValueError(f"a side is one of {', '.join(sides)} or a direction (x, y, z), not {side!r}")
            side = sides[side]
        direction = np.asarray(side, dtype=float)
        if direction.shape != (3,) or not np.linalg.norm(direction):
            raise ValueError("a direction is three numbers (x, y, z), not all zero")
        return direction / np.linalg.norm(direction)

    @classmethod
    def _triangle_toward(cls, model, side):
        """The largest triangle of a model that points toward a side (a name or a direction)."""
        direction = cls._direction_of(side)
        vertices = np.asarray(model.mesh.vertices, dtype=float)
        corners = vertices[np.asarray(model.mesh.triangles)]
        cross = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
        area = np.linalg.norm(cross, axis=1)
        facing = (cross @ direction) / np.where(area > 0, area, 1.0)
        for tolerance in (2.0, 20.0):  # exactly that way; else the nearest, as on a round wall made of strips
            candidates = np.flatnonzero((facing >= np.cos(np.radians(tolerance))) & (area > 0))
            if len(candidates):
                best = facing[candidates].max()
                close = candidates[facing[candidates] >= best - 1e-6] if tolerance > 2.0 else candidates
                return int(close[np.argmax(area[close])])
        raise ValueError(f"{model.name} has no face pointing {side}")

    def select_edges_of_face(self, model: ModelOrName, side: Side, outer_only: bool = False) -> None:
        """Select the edges around the largest face that points toward a side, replacing the selected edges.

        For a tube's top, the edges of both rims; with `outer_only` just the outer one.

        Args:
            model: the model, or its name.
            side: "top", "bottom", "front", "back", "left", "right", or a direction (x, y, z).
            outer_only: True for the face's outer outline only, leaving the edges of holes in it.

        Raises:
            ValueError: for a side that is not one of those, or when no face of the model points that way.

        Example:
            project.select_edges_of_face(ring, "top", outer_only=True)
            project.chamfer(1)
        """
        triangle = self._triangle_toward(model, side)
        solid = solids.solid_of(model.mesh)
        face = solid.face_at_triangle(triangle)
        wanted = face.outer_wire().edges() if outer_only else face.edges()
        index_of = {edge: i for i, edge in enumerate(solid.edges())}
        indexes = sorted({index_of[edge] for edge in wanted if edge in index_of})
        self.selected.replace([Edge(model, i, model.mesh) for i in indexes], kinds={"edge"})

    def select_all_edges(self, model: ModelOrName) -> None:
        """Select every edge of a model's solid, replacing the selected edges (for fillet or chamfer).

        Args:
            model: the model, or its name.

        Example:
            project.select_all_edges(plate)
            project.fillet(0.9)
        """
        count = len(solids.solid_of(model.mesh).edges())
        self.selected.replace([Edge(model, i, model.mesh) for i in range(count)], kinds={"edge"})

    def select_edge(self, model: ModelOrName, index: int, add: bool = False) -> None:
        """Select an edge of a model's solid, with the same rules as a face.

        Without `add` it replaces the selected edges; with `add` it is added, or removed if it was selected.

        Args:
            model: the model, or its name.
            index: the number of the edge in the model's solid.
            add: True to add to (or remove from) the selected edges instead of replacing them.
        """
        self._pick_one_kind(Edge(model, index, model.mesh), "edge", add)

    def select_edge_loop(self, model: ModelOrName, near: Optional[Point] = None, edge: Optional[int] = None,
                         around: Optional[Side] = None, add: bool = False) -> None:
        """Select a whole loop of edges from one of them: the rim of a hole, or the edge around its floor.

        The loop starts at the edge nearest the point `near` (or edge number `edge`) and runs on from edge to
        edge wherever the next one carries straight on, stopping at any corner sharper than 30 degrees. A round
        hole made of flat strips is followed all the way around; the edges up its wall are not taken. On a
        shape with sharp corners (a box) that gives one edge: give `around` to take the outline of the face
        beside the edge that points that way instead.

        Args:
            model: the model, or its name.
            near: a point (x, y, z) on or close to an edge of the loop.
            edge: the number of an edge of the loop in the model's solid, instead of `near`.
            around: "top", "bottom", "front", "back", "left", "right" or a direction (x, y, z): take the whole
                outline, corners and all, on the face beside the edge that points most nearly that way.
            add: True to add the loop to the selected edges instead of replacing them.

        Raises:
            ValueError: when neither `near` nor `edge` is given, or both are, or there is no such edge.

        Example:
            project.select_edge_loop(block, near=(0, 9.5, 15))    # the floor of a hole, 9.5 from its middle
            project.chamfer(0.5)
        """
        if (near is None) == (edge is None):
            raise ValueError("give the point `near` the loop or the number `edge` of one of its edges, one of them")
        solid = solids.solid_of(model.mesh)
        if near is not None:
            point = np.asarray(near, dtype=float)
            if point.shape != (3,):
                raise ValueError("near is a point: three numbers (x, y, z)")
            edge = solids.nearest_edge(solid, point)
        if around is None:
            indexes, _ = solids.edge_loop(solid, edge)
        else:
            solids.edge_loop(solid, edge)  # refuses a number that is not an edge
            indexes = solids.face_outline(solid, edge, self._direction_of(around))
        loop = [Edge(model, i, model.mesh) for i in indexes]
        kept = [e for e in self.edge_selection if e not in loop] if add else []
        self.selected.replace(kept + loop, kinds={"edge"})

    def edge_loops(self, model: ModelOrName) -> list[dict]:
        """The closed loops of edges of a model: rims of holes, the edges around their floors, round outlines.

        Use it to find a loop without knowing where its edges are, then select it with
        `select_edge_loop(model, edge=...)`. Outlines with sharp corners (a box's top) are not loops here.

        Args:
            model: the model, or its name.

        Returns:
            A list of dicts, largest first: edge (the number of one of its edges), edges (how many), center
            (x, y, z), size (its extent along x, y, z), length (all the way around), axis (the direction it
            faces, when flat; else None) and diameter (when round; else None).

        Example:
            hole = [l for l in project.edge_loops(block) if l["diameter"]][0]
            project.select_edge_loop(block, edge=hole["edge"])
        """
        solid = solids.solid_of(model.mesh)
        loops = []
        for chain in solids.closed_loops(solid):
            facts = solids.loop_facts(solid, chain)
            for key in ("center", "size", "axis"):
                facts[key] = None if facts[key] is None else [_short(v) for v in facts[key]]
            facts["length"] = _short(facts["length"])
            facts["diameter"] = None if facts["diameter"] is None else _short(facts["diameter"])
            loops.append(facts)
        return sorted(loops, key=lambda loop: -loop["length"])

    def chamfer(self, length: float) -> None:
        """Cut the selected edges flat, as one undo step.

        Args:
            length: how far back along both faces the cut starts, in the project's unit; greater than zero.

        Raises:
            ValueError: when no edges are selected.
            ValueError: when `length` is not greater than zero.
            ValueError: when the edges cannot be cut that size (the message says why).

        Example:
            project.chamfer(0.2)
        """
        self._round_edges(lambda part, edges: part.chamfer(edges, length), length, "chamfer")

    def fillet(self, radius: float) -> None:
        """Round the selected edges, as one undo step; the round stays exact for later steps.

        Args:
            radius: the radius of the round, in the project's unit; greater than zero.

        Raises:
            ValueError: when no edges are selected.
            ValueError: when `radius` is not greater than zero.
            ValueError: when the edges cannot be given that size (the message says why).

        Example:
            project.fillet(0.5)
        """
        self._round_edges(lambda part, edges: part.fillet(edges, radius), radius, "round")

    def _round_edges(self, operation, size, word):
        edges = self.edge_selection
        if not edges:
            raise ValueError(f"Select the edges to {word} first.")
        if not size > 0:
            raise ValueError("The size must be greater than zero.")
        by_model = {}
        for edge in edges:
            by_model.setdefault(id(edge.model), (edge.model, []))[1].append(edge.index)
        shaped = []
        for model, indexes in by_model.values():
            solid = solids.solid_of(model.mesh)
            chosen = [solid.edges()[i] for i in indexes]
            try:
                result = operation(solid.part, chosen)
            except (solids.ModelingError, solids.KernelError) as error:
                if solids.inside_a_hollow(solid, chosen):
                    raise ValueError(f"Edges of a hollow sealed inside {model.name} cannot be rounded or cut flat: "
                                     "the solid modeler does not support it. Open the hollow to the outside "
                                     "first, or round the edges of the shape before it is cut out.") from error
                raise ValueError(f"The edges of {model.name} cannot be given that size: {_kernel_words(error)}") \
                    from error
            if result is None or not result.is_valid():
                raise ValueError(f"The edges of {model.name} cannot be given that size.")
            shaped.append((model, solids.from_part(result)))
        before = self._snapshot()
        for model, solid in shaped:
            model.mesh = solid.mesh
        self.selected.replace([model for model, _ in shaped])
        self._commit(before)

    def split_face(self, model: ModelOrName, a: Point, b: Point) -> None:
        """Divide a face of a model's solid along the line from point `a` to point `b`.

        Both points must be on the outline of the same face. The shape does not change; each side becomes a face
        of its own. One undo step; the model is selected afterward.

        Args:
            model: the model, or its name.
            a: where the line starts, a point (x, y, z) on the face's outline.
            b: where the line ends, a point (x, y, z) on the same face's outline.

        Raises:
            ValueError: when the points are not on the outline of the same face, or are the same point.
            ValueError: when the line does not divide the face, or the face cannot be split there.
        """
        solid = solids.solid_of(model.mesh)
        a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
        size = float(np.max(np.ptp(np.asarray(model.mesh.vertices, dtype=float), axis=0))) or 1.0
        near = 1e-6 * size
        shared = [f for f in solid.faces() if f.distance_to(tuple(a)) < near and f.distance_to(tuple(b)) < near
                  and f.distance_to(tuple((a + b) / 2)) < near]
        if not shared or np.linalg.norm(b - a) < near:
            raise ValueError("Pick two points on the outline of the same face.")
        try:
            result = solid.part.imprint(solids.line(a, b))
        except (solids.ModelingError, solids.KernelError) as error:
            raise ValueError(f"The face cannot be split there: {_kernel_words(error)}") from error
        if result is None or len(result.faces()) <= len(solid.faces()):
            raise ValueError("The line between the points does not divide the face: pick two points on the "
                             "outline of the same face, each a corner or a place along an edge.")
        shaped = solids.from_part(result)
        before = self._snapshot()
        model.mesh = shaped.mesh
        self.selected.replace([model])
        self._commit(before)

    def push_pull(self, face: Optional[Face], distance: float) -> None:
        """Move a face of a model along its outward normal; the faces around it follow.

        Works on the model's exact solid (see solids.py). One undo step; the moved face stays selected.

        Args:
            face: the face to move, for example project.face_selection[0].
            distance: how far to move it, in the project's unit: positive pulls it out, negative pushes it in.

        Raises:
            ValueError: when `face` is None.

        Example:
            project.push_pull(project.face_selection[0], 2)
        """
        if face is None:
            raise ValueError("Select one face to push or pull.")
        model = face.model
        solid = solids.solid_of(model.mesh)
        target = solid.face_at_triangle(face.triangles[0])
        inside = np.array(tuple(target.interior_point()), dtype=float)
        normal = np.array(tuple(target.normal_at()), dtype=float)
        shaped = solids.from_part(solids.push_pull(solid, target, float(distance)))
        before = self._snapshot()
        model.mesh = shaped.mesh
        moved = min(range(len(shaped.faces())), key=lambda i: shaped.faces()[i].distance_to(
            tuple(inside + distance * normal)))
        self.selected.replace([Face(model, shaped.triangles_of(moved))], kinds={"face"})
        self._commit(before)

    def move_to(self, x: Optional[float] = None, y: Optional[float] = None, z: Optional[float] = None) -> None:
        """Move the selection so the middle of its bounding box is at the given coordinates.

        Models and planes (by their origin) move. One undo step; nothing happens (and no undo step is made) when
        no axis is given or the middle is already there.

        Args:
            x: where the middle should be along x, in the project's unit; None leaves x where it is.
            y: where the middle should be along y; None leaves y where it is.
            z: where the middle should be along z; None leaves z where it is.

        Raises:
            ValueError: when nothing is selected, or a position is not a finite number.

        Example:
            project.move_to(x=0, y=0)
        """
        if not self.selection and not self.plane_selection:
            raise ValueError("Select something to move.")
        wanted = [x, y, z]
        if any(v is not None and not np.isfinite(v) for v in wanted):
            raise ValueError("A position must be a number.")
        middle, _ = self.selection_extent()
        delta = np.array([0.0 if v is None else float(v) - middle[i] for i, v in enumerate(wanted)])
        if not delta.any():
            return
        self._transform(geometry.move_matrix(delta))

    def resize_to(self, x: Optional[float] = None, y: Optional[float] = None, z: Optional[float] = None,
                  keep_proportions: bool = True) -> None:
        """Scale the selected models so their bounding box measures the given size, as one undo step.

        The scaling is about the middle of the box. With `keep_proportions` exactly one axis may be given and all
        three axes are scaled by the same factor. Without it each given axis is scaled on its own and the others
        are left alone.

        Args:
            x: the size along x, in the project's unit; greater than zero. None: not given.
            y: the size along y; None: not given.
            z: the size along z; None: not given.
            keep_proportions: True to scale all axes by the same factor (give one size only); False to scale each
                given axis on its own.

        Raises:
            ValueError: when nothing is selected, or a plane is selected (planes cannot be resized).
            ValueError: when no size is given, or a size is not greater than zero.
            ValueError: when several sizes are given with `keep_proportions`.
            ValueError: when the selection has no size along a given axis.
        """
        if not self.selection and not self.plane_selection:
            raise ValueError("Select something to resize.")
        if self.plane_selection:
            raise ValueError("Planes cannot be resized. Select models only. (For a photo, use set_photo or scale.)")
        given = {axis: v for axis, v in zip("xyz", (x, y, z)) if v is not None}
        if not given:
            raise ValueError("Give a size along at least one axis.")
        if any(not np.isfinite(v) or v <= 0 for v in given.values()):
            raise ValueError("A size must be greater than zero.")
        if keep_proportions and len(given) > 1:
            raise ValueError("Give one size to keep proportions, or turn keep proportions off.")
        _, size = self.selection_extent()
        factors = np.ones(3)
        for axis, value in given.items():
            current = size["xyz".index(axis)]
            if current <= 1e-12:
                raise ValueError(f"The selection has no size along {axis.upper()} to change.")
            factors["xyz".index(axis)] = value / current
        if keep_proportions:
            factors[:] = factors["xyz".index(next(iter(given)))]
        self._transform(geometry.scale_matrix(factors, self._selection_center()))

    def center_on_origin(self, x: bool = True, y: bool = True, z: bool = True) -> None:
        """Move the selection so the middle of its bounding box is at 0 on each chosen axis.

        Args:
            x: True to center along x.
            y: True to center along y.
            z: True to center along z.

        Raises:
            ValueError: when nothing is selected.
        """
        self.move_to(*(0.0 if on else None for on in (x, y, z)))

    def lay_flat(self, face: Optional[Face] = None, plane: Optional[PlaneOrName] = None) -> None:
        """Turn a model so a face lies on a plane, then move it onto the plane.

        The model of the face turns (its whole group when it is grouped and transform_groups is on). The face's
        outward normal ends up opposite the plane's normal, so the model is on the side the plane's normal points
        to. One undo step; the model is selected afterward.

        Args:
            face: the face to lay flat; None: the one selected face.
            plane: the plane to lay it on, or its name; None: the one selected plane, or else Z = 0 (normal +Z,
                the model above).

        Raises:
            ValueError: when `face` is None and exactly one face is not selected.
        """
        if face is None:
            if len(self.face_selection) != 1:
                raise ValueError("Select one face to lay flat.")
            face = self.face_selection[0]
        model, region = face
        if plane is None and len(self.plane_selection) == 1:
            plane = self.plane_selection[0]
        if plane is None:
            origin, up = np.zeros(3), np.array([0.0, 0.0, 1.0])
        else:
            origin, up = np.asarray(plane.origin, dtype=float), np.asarray(plane.normal, dtype=float)
            up = up / np.linalg.norm(up)
        item = face_item(model, region)
        normal, center = item.normal, item.center
        want = -up
        axis = np.cross(normal, want)
        sine, cosine = float(np.linalg.norm(axis)), float(np.dot(normal, want))
        if sine < 1e-9 and cosine > 0:
            turn = np.eye(4)
        else:
            if sine < 1e-9:  # facing exactly away: turn half a revolution about any axis across the normal
                axis = np.cross(normal, [1.0, 0.0, 0.0] if abs(normal[0]) < 0.9 else [0.0, 1.0, 0.0])
            turn = geometry.rotate_matrix(axis, np.degrees(np.arctan2(sine, cosine)), center)
        height = float(np.dot(center - origin, up))  # the center stays put in the turn
        matrix = geometry.move_matrix(-height * up) @ turn
        group = self.group_of(model) if self.transform_groups else None
        wanted = {id(m) for m in (group.members if group else [model])}
        before = self._snapshot()
        for each in [m for m in self.models if id(m) in wanted]:
            old = each.mesh
            each.mesh = Mesh(geometry.apply(matrix, old.vertices), old.triangles)
            self.last_moves[id(each)] = (old, each.mesh, matrix)
        self.select([model])
        self._commit(before)

    def array_layout(self, count: Count3 = (1, 1, 1), gap: Union[float, Sequence[float]] = (0.0, 0.0, 0.0)) -> dict:
        """Work out where a grid array of the selection would put its copies, changing nothing.

        Args:
            count: copies in a row along x as one whole number, or (x, y, z) numbers of positions in each
                direction, the original included.
            gap: the space between neighbors, in the project's unit; one number or (x, y, z) for each direction.

        Returns:
            A dict: "copies" is a 4 x 4 matrix per copy (each moves every selected model); "original",
            "axis_point" and "axis_direction" are None. See array.

        Raises:
            ValueError: when nothing is selected, or a count is less than 1.
        """
        if not self.selection:
            raise ValueError("nothing selected to array")
        count = (int(count), 1, 1) if isinstance(count, (int, float)) else tuple(int(c) for c in count)
        if any(c < 1 for c in count):
            raise ValueError("Each count must be at least 1.")
        pts = np.vstack([m.mesh.vertices for m in self.selection])
        step = pts.max(axis=0) - pts.min(axis=0) + np.array(gap, dtype=float)
        copies = [geometry.move_matrix(np.array([i, j, k], dtype=float) * step)
                  for i in range(count[0]) for j in range(count[1]) for k in range(count[2]) if (i, j, k) != (0, 0, 0)]
        return {"copies": copies, "original": None, "axis_point": None, "axis_direction": None}

    def array(self, count: Count3 = (1, 1, 1), gap: Union[float, Sequence[float]] = (0.0, 0.0, 0.0),
              name: Optional[str] = None, group: Union[bool, str] = False) -> list[Model]:
        """Make a grid of copies of the selected models, as one undo step.

        The copies are spaced by the size of the selection plus the gap. The originals and the copies are
        selected. A copy of a grouped model joins the same group.

        Args:
            count: positions along x as one whole number, or (x, y, z) numbers of positions in each direction,
                the original included.
            gap: the space between neighbors, in the project's unit; one number or (x, y, z) for each direction.
            name: the name of the copies, made unique; None: the source's name counted on ("Sphere 3").
            group: False: the copies are ungrouped, as Duplicate makes them. True or a name: the originals and the
                copies go into one new group, named for the source ("Box array") or with the name given, and
                the originals leave the groups they were in.

        Returns:
            The new copies, as a list (not the originals).

        Raises:
            ValueError: when nothing is selected, or a count is less than 1.

        Example:
            copies = project.array(count=(3, 2, 1), gap=0.5)
        """
        layout = self.array_layout(count, gap)
        before = self._snapshot()
        originals = list(self.selection)
        copies = []
        for matrix in layout["copies"]:
            sandbox.checkpoint()  # a long array can be stopped between copies
            for model in originals:
                # Copies count on from the source's number: "Sphere 3", "endcap 2".
                new = Model(Mesh(geometry.apply(matrix, model.mesh.vertices), model.mesh.triangles),
                            load_unit=model.load_unit, name=self._copy_name(model, name, copies),
                            **model.look)
                copies.append(new)
        self.models.extend(copies)
        if group:
            self._put_in_array_group(originals, copies, group)
        self.selection = originals + copies
        self._commit(before)
        return copies

    def _put_in_array_group(self, originals, copies, group):
        """Put the originals and their copies into one new group, named `group` if it is a name, else for the
        source ("Box array"). The originals leave the groups they were in, as with group(); empty groups go."""
        for model in originals:
            old = self.group_of(model)
            if old is not None:
                old.members = [m for m in old.members if m is not model]
        self.groups = [g for g in self.groups if g.members]
        if isinstance(group, str) and group.strip():
            name = naming.unique_name(group.strip(), self.groups)
        else:
            source = originals[0].name if len(originals) == 1 else "Models"
            name = naming.unique_name(f"{source} array", self.groups)
        new = Group(name, list(originals) + list(copies))
        self.groups.append(new)
        return new

    def _copy_name(self, model, name, made):
        """The name of a copy of `model` being made: `name` (made unique) if one was given, else the source's
        name counted on."""
        if name and name.strip():
            return naming.unique_name(name.strip(), self.models + made)
        return naming.array_name(model.name, self.models + made)

    def array_around_layout(self, axis: Axis = "z", count: int = 2, angle: float = 360.0,
                            radius: Optional[float] = None, rise: float = 0.0, about: About = None) -> dict:
        """Work out where array_around would put everything, changing nothing.

        Args:
            axis: "x", "y" or "z".
            count: total positions, the original included; at least 2.
            angle: total angle in degrees.
            radius: distance from the axis to the middle of the selection, in the project's unit; None or 0 leaves
                it where it is.
            rise: how far each copy is moved further along the axis than the one before.
            about: where the axis goes through: None or "middle", "origin", or a point (x, y, z).

        Returns:
            A dict: "copies" is a 4 x 4 matrix per copy, taking the selected models from where they are now to
            where that copy goes; "original" is the matrix the originals are moved by first (when a radius was
            given), or None; "axis_point" and "axis_direction" are the axis.

        Raises:
            ValueError: when `axis` is not x, y or z, or `about` is not valid.
            ValueError: when nothing is selected, or `count` is less than 2.
        """
        if axis not in ("x", "y", "z"):
            raise ValueError("The axis must be x, y or z.")
        self._about_point(about, np.zeros(3))  # checks it
        if not self.selection:
            raise ValueError("nothing selected to array")
        count = int(count)
        if count < 2:
            raise ValueError("Count must be at least 2 (the original and one copy).")
        i = "xyz".index(axis)
        unit = np.zeros(3)
        unit[i] = 1.0
        pts = np.vstack([m.mesh.vertices for m in self.selection])
        middle = (pts.max(axis=0) + pts.min(axis=0)) / 2
        point = self._about_point(about, middle)
        shift = np.zeros(3)
        if radius:
            away = (middle - point) - ((middle - point) @ unit) * unit
            if np.linalg.norm(away) < 1e-9:
                away = np.zeros(3)
                away[(i + 1) % 3] = 1.0
            else:
                away = away / np.linalg.norm(away)
            current = np.linalg.norm((middle - point) - ((middle - point) @ unit) * unit)
            shift = away * (float(radius) - current)
        full = np.isclose(abs(angle), 360.0)
        first = geometry.move_matrix(shift)
        copies = []
        for n in range(1, count):
            degrees = n * angle / count if full else n * angle / (count - 1)
            copies.append(geometry.move_matrix(unit * rise * n) @ geometry.rotate_matrix(unit, degrees, point) @ first)
        return {"copies": copies, "original": first if np.any(shift) else None, "axis_point": point,
                "axis_direction": unit}

    def array_around(self, axis: Axis = "z", count: int = 2, angle: float = 360.0, radius: Optional[float] = None,
                     rise: float = 0.0, about: About = None, name: Optional[str] = None,
                     group: Union[bool, str] = False) -> list[Model]:
        """Make copies of the selected models turned about an axis, as one undo step.

        `count` is the total number of positions including the original, so it makes count - 1 new models. With a
        total angle of 360 the copies are 360 / count apart (the last stops short of the first); with any other
        angle the first is at 0 and the last at `angle`, the rest evenly between. The axis runs through `about`.
        With a radius, the selection (the original too) is first moved straight toward or away from the axis until
        its middle is that far from it; a middle exactly on the axis is moved along +X for a Z axis, +Y for an X
        axis and +Z for a Y axis. The new copies, not the originals, become the selection. array_around_layout says
        where everything would go without doing it.

        Args:
            axis: "x", "y" or "z".
            count: total positions, the original included; at least 2.
            angle: total angle in degrees, counterclockwise seen from the axis's tip.
            radius: distance from the axis to the middle of the selection, in the project's unit; None or 0 leaves
                the models where they are.
            rise: how far each copy is moved further along the axis than the one before, so a ring becomes a helix.
            about: where the axis goes through: None or "middle" (the middle the selection had before any move),
                "origin", or a point (x, y, z).
            name: the name of the copies, made unique; None: the source's name counted on.
            group: False: the copies are ungrouped, as Duplicate makes them. True or a name: the originals and the
                copies go into one new group (see array), named for the source or with the name given.

        Returns:
            The new copies, as a list (not the originals).

        Raises:
            ValueError: when `axis` is not x, y or z, or `about` is not valid.
            ValueError: when nothing is selected, or `count` is less than 2.

        Example:
            project.select("Block")
            copies = project.array_around("z", count=4, radius=3, name="spoke")
        """
        layout = self.array_around_layout(axis, count, angle, radius, rise, about)
        originals = list(self.selection)
        sources = [(model, model.mesh) for model in originals]  # where the copies are worked out from
        before = self._snapshot()
        if layout["original"] is not None:
            for model in originals:
                old = model.mesh
                model.mesh = Mesh(geometry.apply(layout["original"], old.vertices), old.triangles)
                self.last_moves[id(model)] = (old, model.mesh, layout["original"])
        copies = []
        for matrix in layout["copies"]:
            sandbox.checkpoint()
            for model, source in sources:
                new = Model(Mesh(geometry.apply(matrix, source.vertices), source.triangles),
                            load_unit=model.load_unit, name=self._copy_name(model, name, copies),
                            **model.look)
                copies.append(new)
        self.models.extend(copies)
        if group:
            self._put_in_array_group(originals, copies, group)
        self.selection = copies
        self._commit(before)
        return copies

    def add_plane(self, axis: Axis, offset: float, name: Optional[str] = None) -> Plane:
        """Add a plane across an axis.

        Args:
            axis: "x", "y" or "z": the plane is perpendicular to this axis.
            offset: where the plane crosses the axis, in the project's unit.
            name: the name of the plane, made unique; None: a name from the axis and offset.

        Returns:
            The new plane.

        Raises:
            ValueError: when `axis` is not x, y or z.
        """
        if axis not in ("x", "y", "z"):
            raise ValueError("A plane's axis must be x, y or z.")
        return self._add(naming.named_plane(Plane(axis, offset), self.planes), name)

    def add_plane_at(self, origin: Point, normal: Direction, name: Optional[str] = None) -> Plane:
        """Add a plane through a point with a normal, which need not be along an axis.

        Args:
            origin: a point (x, y, z) on the plane, in the project's unit.
            normal: the direction (x, y, z) the plane faces; need not be of length 1.
            name: the name of the plane, made unique; None: a name chosen from the plane.

        Returns:
            The new plane.

        Raises:
            ValueError: when `normal` is (0, 0, 0).
        """
        if not np.linalg.norm(np.asarray(normal, dtype=float)):
            raise ValueError("A plane needs a normal.")
        return self._add(naming.named_plane(Plane.at(origin, normal), self.planes), name)

    def add_photo(self, path: FilePath, view: View = "front", plane: Optional[PlaneOrName] = None,
                  width: Optional[float] = None, height: Optional[float] = None, opacity: float = 1.0,
                  name: Optional[str] = None, offset: Optional[float] = None) -> Plane:
        """Show a photo on a plane, as a backdrop to model against.

        A new plane is made for it, just behind the shown models as seen from `view`, unless `plane` is given. The
        photo stands upright, reads correctly from `view`, is centered on the models and is as tall as they are
        (100 mm when there are none). Its plane is selected. The middle of the photo is the plane's origin, so
        `translate`, `move_to`, `rotate` and `scale` with `on=` that plane move, turn and resize the photo; see
        also `set_photo` and `resize_photo`. The photo is for looking at only: no export carries it, and splitting or
        mirroring with its plane works as with any other.

        The picture is stored in the project file, so anyone the project is sent to gets the photo too. The place and
        time a phone writes into its photos are left out.

        Args:
            path: the picture: a JPEG, PNG, BMP, GIF, TIFF or WebP file.
            view: the view it is seen from: "front", "back", "left", "right", "top" or "bottom".
            plane: an existing plane to put it on, or its name; the plane must not be edge-on in `view`. A photo
                already on it is replaced. None: a new plane.
            width: how wide the photo is, in the project's unit; the height follows.
            height: how tall the photo is, in the project's unit; the width follows. Give both to stretch the photo.
            opacity: from 0.0 (invisible) to 1.0 (solid, the default).
            name: the name of the plane, made unique; None: "Front photo" for a new plane, and so on.
            offset: where a new plane is along the axis it is seen along, as in `add_plane`; None: just behind the
                models. Not for a photo on an existing plane.

        Returns:
            The plane that holds the photo.

        Raises:
            ValueError: when the file is not a picture that can be read, a size is not more than zero, `view`
                is not one of the six, `plane` is edge-on in it, or both `plane` and `offset` are given.

        Example:
            side = project.add_photo("horse.jpg", view="right", height=80)
            project.translate(z=5, on=side)
            project.set_photo(side, opacity=0.5)
        """
        if view not in photos.VIEWS:
            raise ValueError(f"view must be one of {', '.join(photos.VIEWS)}, not {view!r}")
        if plane is not None and offset is not None:
            raise ValueError("An offset is for a new plane. To move an existing plane, use translate or move_to.")
        toward = np.asarray(photos.VIEWS[view][0], dtype=float)
        alpha = colors.opacity(opacity)
        data, pixels = photos.read(path)
        shown = [m.mesh.vertices for m in self.models if m.visible and len(m.mesh.vertices)]
        points = np.vstack(shown) if shown else np.zeros((1, 3))
        middle = (points.min(axis=0) + points.max(axis=0)) / 2
        if plane is not None:
            side = float(np.dot(toward, plane.normal))
            if abs(side) < 1e-6:
                raise ValueError(f"{plane.name} is edge-on in the {view} view, so a photo on it could not be seen.")
            facing = np.asarray(plane.normal, dtype=float) * np.sign(side)
        else:
            facing = toward
        across, up = photos.upright(facing)
        if width is None and height is None:
            tall = float(np.ptp(points @ up))
            height = tall if tall > 1e-9 else 10.0 / UNIT_TO_CM[self.unit]
        photo = photos.Photo(data, pixels, tuple(across), tuple(up), 1.0, alpha).sized(width, height)
        before = self._snapshot()
        if plane is None:
            if not shown:
                middle = up * photo.height / 2 if up[2] else np.zeros(3)  # standing on the ground
            if offset is None:
                offset = self.offset_behind(view)
            index = int(np.argmax(np.abs(toward)))
            axis, origin = "xyz"[index], np.array(middle, dtype=float)
            origin[index] = float(offset)
            plane = Plane(axis, 0.0)
            plane.origin = origin
            plane.name = naming.unique_name((name or "").strip() or f"{view.capitalize()} photo", self.planes)
            self.planes.append(plane)
        else:
            normal = np.asarray(plane.normal, dtype=float)
            plane.origin = middle - ((middle - plane.origin) @ normal) * normal  # the same plane, centered
            plane.locked = False
            if name and name.strip():
                plane.name = naming.unique_name(name.strip(), [p for p in self.planes if p is not plane])
        plane.photo = photo
        self.select([plane])
        self._commit(before)
        return plane

    def offset_behind(self, view):
        """The offset of a plane a little behind the shown models as seen from `view`, so that nothing pokes through
        a photo on it; 0 without models."""
        shown = [m.mesh.vertices for m in self.models if m.visible and len(m.mesh.vertices)]
        if not shown:
            return 0.0
        low = np.min([v.min(axis=0) for v in shown], axis=0)
        high = np.max([v.max(axis=0) for v in shown], axis=0)
        toward = photos.VIEWS[view][0]
        index = int(np.argmax(np.abs(toward)))
        gap = 0.05 * float(np.linalg.norm(high - low))
        return float(low[index] - gap if toward[index] > 0 else high[index] + gap)

    @contextlib.contextmanager
    def one_undo_step(self):
        """Everything done inside is one undo step. An error inside takes all of it back."""
        before, steps = self._snapshot(), len(self._undo)
        try:
            yield
        except Exception:
            del self._undo[steps:]
            self._restore(before)
            self._notify("content")
            raise
        if len(self._undo) > steps:
            del self._undo[steps:]
            self._undo.append((before, self._snapshot()))

    @staticmethod
    def _photo_on(plane, change=False):
        """The photo on a plane; with `change`, refused when it is locked."""
        if plane.photo is None:
            raise ValueError(f"{plane.name} has no photo.")
        if change and plane.locked:
            raise ValueError("The photo is locked. Unlock it to move, turn or resize it.")
        return plane.photo

    def set_photo(self, plane: PlaneOrName, width: Optional[float] = None, height: Optional[float] = None,
                  turn: Optional[float] = None, opacity: Optional[float] = None,
                  locked: Optional[bool] = None) -> None:
        """Change the size, turn, opacity or lock of the photo on a plane, as one undo step.

        The middle of the photo stays where it is. Only the settings given are changed.

        Args:
            plane: the plane that holds the photo, or its name.
            width: how wide the photo is, in the project's unit; the height follows.
            height: how tall the photo is, in the project's unit; the width follows. Give both to stretch the photo.
            turn: degrees from upright, counterclockwise as seen from the side the photo reads from.
            opacity: from 0.0 (invisible) to 1.0 (solid).
            locked: True to keep the photo where it is: it cannot be moved, turned or resized, and clicks in the 3D
                view go through it. False to unlock it.

        Raises:
            ValueError: when the plane has no photo, no setting is given, or a value is not valid.
            ValueError: when the size or turn of a locked photo is changed without unlocking it.

        Example:
            project.set_photo("Front photo", height=120, opacity=0.5)
            project.set_photo("Front photo", locked=True)
        """
        if all(v is None for v in (width, height, turn, opacity, locked)):
            raise ValueError("Say what to change: width, height, turn, opacity or locked.")
        photo = self._photo_on(plane)
        moves = not (width is None and height is None and turn is None)
        if moves and locked is not False:
            self._photo_on(plane, change=True)
        if width is not None or height is not None:
            photo = photo.sized(width, height)
        if turn is not None:
            if not np.isfinite(turn):
                raise ValueError("A turn must be a number of degrees.")
            photo = photo.turned_to(float(turn))
        if opacity is not None:
            photo = replace(photo, opacity=colors.opacity(opacity))
        before = self._snapshot()
        plane.photo = photo
        if locked is not None:
            plane.locked = bool(locked)
        self._commit(before)

    def resize_photo(self, plane: PlaneOrName, a: Point, b: Point, distance: float) -> None:
        """Resize the photo on a plane so that two points on it are a known distance apart, as one undo step.

        Point `a` stays where it is. Use it when the real distance between two things in the photo is known.

        Args:
            plane: the plane that holds the photo, or its name.
            a: a point (x, y, z) on the photo.
            b: another point (x, y, z) on the photo.
            distance: how far apart they should be, in the project's unit.

        Raises:
            ValueError: when the plane has no photo, or the photo is locked.
            ValueError: when the points are the same, or `distance` is not more than zero.

        Example:
            project.resize_photo("Front photo", (0, 0, 10), (0, 0, 60), 75)
        """
        self._photo_on(plane, change=True)
        a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
        if a.shape != (3,) or b.shape != (3,):
            raise ValueError("a and b are points: three numbers (x, y, z)")
        apart = float(np.linalg.norm(b - a))
        if apart < 1e-9:
            raise ValueError("Pick two different points on the photo.")
        if not np.isfinite(distance) or distance <= 0:
            raise ValueError("The distance must be more than zero.")
        normal = np.asarray(plane.normal, dtype=float)
        a = a - ((a - plane.origin) @ normal) * normal  # on the plane, so that the plane itself stays put
        matrix = geometry.scale_matrix([float(distance) / apart] * 3, a)
        before = self._snapshot()
        plane.photo = plane.photo.moved(matrix)
        plane.origin = geometry.apply(matrix, plane.origin[None, :])[0]
        self._commit(before)

    def remove_photo(self, plane: PlaneOrName) -> None:
        """Take the photo off a plane, leaving the plane, as one undo step.

        Args:
            plane: the plane that holds the photo, or its name.

        Raises:
            ValueError: when the plane has no photo.
        """
        self._photo_on(plane)
        before = self._snapshot()
        plane.photo, plane.locked = None, False
        self._commit(before)

    def _add(self, plane, name=None):
        before = self._snapshot()
        if name and name.strip():
            plane.name = naming.unique_name(name.strip(), self.planes)
        self.planes.append(plane)
        self._commit(before)
        return plane

    def mirror(self, axis: Optional[Axis] = None, plane: Optional[PlaneOrName] = None, name: Optional[str] = None) -> list[Model]:
        """Add a mirrored copy of each selected model and select the copies.

        The originals stay where they are. The mirror is across the plane given, or else across the axis through
        the center of the selection. Each copy joins the groups its original is in.

        Args:
            axis: "x", "y" or "z": mirror across the plane through the middle of the selection perpendicular to
                this axis. Used when `plane` is None.
            plane: mirror across this plane, or its name.
            name: the name of the copies, made unique; None: "<name> mirror".

        Returns:
            The mirrored copies, as a list.

        Raises:
            ValueError: when nothing is selected.
            ValueError: when neither a plane nor an axis (x, y or z) is given.

        Example:
            project.mirror("x")
        """
        if not self.selection:
            raise ValueError("nothing selected to mirror")
        if plane is not None:
            origin, normal = np.asarray(plane.origin, dtype=float), np.asarray(plane.normal, dtype=float)
        else:
            if axis not in ("x", "y", "z"):
                raise ValueError("A mirror needs an axis (x, y or z) or a plane.")
            pts = np.vstack([m.mesh.vertices for m in self.selection])
            origin = (pts.max(axis=0) + pts.min(axis=0)) / 2
            normal = np.zeros(3)
            normal["xyz".index(axis)] = 1.0
        before = self._snapshot()
        copies = {}
        for model in self.selection:
            vertices = np.asarray(model.mesh.vertices, dtype=float)
            distance = (vertices - origin) @ normal
            mirrored = vertices - 2 * distance[:, None] * normal[None, :]
            # Reflection turns the surface inside out unless the triangles are reversed.
            triangles = np.asarray(model.mesh.triangles)[:, [0, 2, 1]]
            chosen = (name or "").strip()
            copies[id(model)] = Model(Mesh(mirrored, triangles), load_unit=model.load_unit,
                                      **model.look,
                                      name=naming.unique_name(chosen, self.models + list(copies.values()))
                                      if chosen else f"{model.name} mirror")
        self.models = self.models + list(copies.values())
        for group in self.groups:
            for member in list(group.members):
                if id(member) in copies:
                    group.members.append(copies[id(member)])
        self.selection = list(copies.values())
        self.plane_selection = []
        self.face_selection = []
        self._commit(before)
        return self.selection

    def split(self, plane: PlaneOrName, on: Optional[Models] = None, keep: Literal["both", "above", "below"] = "both",
              joints: Optional[dict] = None) -> list[Model]:
        """Cut models with a plane. Without `on`, the selected models are cut.

        With keep="both" each becomes two closed halves, named "<name> low" and "<name> high". With keep="above"
        (the side the plane's normal points to) or "below" only that piece is kept: it replaces the model and
        keeps its name. The pieces are selected. A model the plane misses is left as it is; the names of those
        are left in `last_skipped`.

        `joints` (only with keep="both") adds joints so the pieces line up when put back together, made on the
        exact solids (see meshmaster.joints): {"kind": "pegs", "count", "diameter", "length", "clearance"} or
        {"kind": "dovetail", "count", "width", "depth", "clearance"}, in the project's unit; a missing value is
        chosen from the cut (one dovetail unless `count` says more; several are spread evenly across the cut). Pegs
        and the dovetail tabs are on the piece above the plane.

        Args:
            plane: the plane to cut with, or its name.
            keep: "both" keeps both halves, "above" the part on the side the plane's normal points to, "below" the
                other part.
            joints: None for no joints, or a dict as above.

        Returns:
            The new pieces, as a list (models the plane missed are named in project.last_skipped).

        Raises:
            ValueError: when `keep` is not "both", "above" or "below", or joints are given with another `keep`.
            ValueError: when there is nothing to split, or a model is not closed (watertight).
            ValueError: when the plane does not cut any of the models, or a cut leaves an open surface.
            ValueError: when the joints do not fit; nothing is changed.

        Example:
            pieces = project.split("cut", on="Block")
            project.group(pieces, name="halves")
        """
        if joints is not None:
            if keep != "both":
                raise ValueError("Joints need both pieces: keep both pieces, or choose no joints.")
            joints = joinery.normalized(joints, self.unit)
        if keep not in ("both", "above", "below"):
            raise ValueError("Keep both pieces, the part above the plane or the part below it.")
        import pyvista as pv

        targets = list(self.selection) if on is None else self._models_in([m for m in on if isinstance(m, Model)],
                                                                          [g for g in on if isinstance(g, Group)])
        if not targets:
            raise ValueError("nothing selected to split")
        for model in targets:
            if not self.is_watertight(model):
                raise ValueError(f"{model.name} is not closed, so it cannot be split. "
                                 "Close its holes first.")
        normal, origin = plane.normal, plane.origin
        halves_by_model = {}
        skipped = []  # models the plane does not cut; they are left as they are
        for model in targets:
            if joints is not None:
                pieces = self._joined_pieces(model, plane, joints)
                if pieces is None:
                    skipped.append(model.name)
                    continue
                halves_by_model[id(model)] = [
                    Model(mesh, load_unit=model.load_unit, **model.look,
                          name=f"{model.name} {side}") for side, mesh in zip(("low", "high"), pieces)]
                continue
            tris = np.asarray(model.mesh.triangles, dtype=np.int64)
            surface = pv.PolyData(np.asarray(model.mesh.vertices, dtype=float),
                                  np.hstack([np.full((len(tris), 1), 3), tris]).ravel())
            low = surface.clip_closed_surface(normal=-normal, origin=origin)
            high = surface.clip_closed_surface(normal=normal, origin=origin)
            if low.n_faces == 0 or high.n_faces == 0:
                skipped.append(model.name)
                continue
            pieces = (("low", low), ("high", high))
            if keep != "both":
                pieces = (("", high if keep == "above" else low),)
            halves = [
                Model(Mesh(np.asarray(half.points, dtype=float),
                           np.asarray(half.regular_faces, dtype=int)),
                      load_unit=model.load_unit, **model.look,
                      name=f"{model.name} {side}" if side else model.name)
                for side, half in pieces]
            for half in halves:
                if not self.is_watertight(half):
                    raise ValueError(f"Cutting {model.name} left an open surface, so nothing was split. "
                                     "Try a different plane position.")
            halves_by_model[id(model)] = halves
        if not halves_by_model:
            raise ValueError("The plane does not cut any of the selected models.")
        before = self._snapshot()
        new_models = []
        for model in self.models:
            new_models.extend(halves_by_model.get(id(model), [model]))
        self.models = new_models
        for group in self.groups:
            members = []
            for member in group.members:
                members.extend(halves_by_model.get(id(member), [member]))
            group.members = members
        self.selection = [half for pair in halves_by_model.values() for half in pair]
        self._commit(before)
        self.last_skipped = skipped
        return [half for pair in halves_by_model.values() for half in pair]

    def _joined_pieces(self, model, plane, joints):
        """The meshes of a model's two pieces (low, high) cut with joints, each remembered as an exact solid; None
        when the plane misses the model."""
        part = solids.solid_of(model.mesh).part
        origin, normal = tuple(plane.origin), tuple(plane.normal)
        try:
            high, low = part.split(smlibpy.Plane(origin, z_dir=normal), keep="both")
        except smlibpy.ModelingError:  # nothing of the part on one side: the plane misses it
            return None
        if high is None or low is None or high.volume <= 0 or low.volume <= 0:
            return None
        low, high = joinery.join(low, high, origin, normal, joints, self.unit)
        return solids.from_part(low).mesh, solids.from_part(high).mesh

    def is_selected(self, item: Item) -> bool:
        """Say whether a model, plane or group is selected.

        A group is selected when all of its models are.

        Args:
            item: the model, plane or group, or its name.

        Returns:
            True or False.
        """
        item = lookup.one(self, item, lookup.ORDER, "project.is_selected")
        if isinstance(item, Group):
            return bool(item.members) and all(any(m is s for s in self.selection) for m in item.members)
        return any(item is s for s in [*self.selection, *self.plane_selection])

    def set_view(self, name: str) -> None:
        """Set the camera of the 3D view.

        Only what is on screen changes, not the project. It is shown once a script has run successfully.

        Args:
            name: "top", "bottom", "front", "back", "left" or "right" to look from there (zoom and pan stay);
                "fit" to bring every shown model into view; "fit selection" for the selected ones; or the name of
                a saved view.

        Raises:
            ValueError: when there is no such view.

        Example:
            project.set_view("front")
            project.set_view("fit")
        """
        if name not in VIEW_NAMES and not any(v.name == name for v in self.views):
            saved = ", ".join(repr(v.name) for v in self.views)
            raise ValueError(f"There is no view {name!r}. Use one of {', '.join(VIEW_NAMES)}"
                             + (f", or a saved view: {saved}" if saved else "") + ".")
        self._view_requests.append(name)
        if not self._running:
            self._notify("view")

    def take_view_requests(self):
        """The views asked for since the last call, oldest first (the window shows them)."""
        asked, self._view_requests = self._view_requests, []
        return asked

    def is_watertight(self, model: ModelOrName) -> bool:
        """Say whether a model's surface is closed (it has no holes).

        Args:
            model: the model, or its name.

        Returns:
            True when the surface is closed, False when it has open edges.
        """
        return faces.is_closed(model.mesh)

    def describe(self) -> dict:
        """The project as plain data (numbers, text, lists and dicts), for a person or an assistant to read.

        Returns:
            A dict: unit; models (each: name, size, min, max, volume, triangles, closed, visible, color ("#rrggbb"
            or None for the usual color), opacity, group); groups
            (name, members); planes (name, normal, origin, and photo: None, or its width, height, turn, opacity
            and locked; its middle is the origin); scripts (names); selected (model names); faces (the
            selected faces: model, normal, center, area, size).

        Example:
            info = project.describe()
            print([m["name"] for m in info["models"] if not m["closed"]])
        """
        models = []
        for model in self.models:
            low, high = model.bounds
            group = self.group_of(model)
            models.append({
                "name": model.name,
                "size": [_short(v) for v in high - low],
                "min": [_short(v) for v in low],
                "max": [_short(v) for v in high],
                "volume": _short(abs(model.mesh.volume)),
                "triangles": len(model.mesh.triangles),
                "closed": bool(faces.is_closed(model.mesh)),
                "visible": model.visible,
                "color": None if model.color is None else colors.hex_of(model.color),
                "opacity": model.opacity,
                "group": None if group is None else group.name,
            })
        return {
            "unit": self.unit,
            "models": models,
            "groups": [{"name": g.name, "members": [m.name for m in g.members]} for g in self.groups],
            "planes": [{"name": p.name, "normal": [float(v) for v in p.normal], "origin": [float(v) for v in p.origin],
                        "photo": None if p.photo is None else {
                            "width": _short(p.photo.width), "height": _short(p.photo.height),
                            "turn": _short(p.photo.turn), "opacity": p.photo.opacity, "locked": p.locked}}
                       for p in self.planes],
            "scripts": list(self.scripts),
            "selected": [m.name for m in self.selection],
            "faces": [self._face_facts(model, region) for model, region in self.face_selection],
        }

    @staticmethod
    def _face_facts(model, region):
        item = face_item(model, region)
        points = item.triangles.reshape(-1, 3)
        corners = item.triangles
        area = 0.5 * np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1).sum()
        normal = item.normal if model.mesh.volume >= 0 else -item.normal
        return {"model": model.name, "normal": [_short(v) for v in normal],
                "center": [_short(v) for v in face_middle(item)], "area": _short(area),
                "size": [_short(v) for v in points.max(axis=0) - points.min(axis=0)]}

    def render(self, path: FilePath, view: str = "iso", size: tuple = (800, 600),
               models: Optional[Items] = None, photos: bool = True, perspective: bool = True,
               camera: Optional[dict] = None) -> None:
        """Write a PNG picture of the project, drawn off screen (no window needed).

        Shown photos on planes are drawn too, except in a view that sees them edge-on.

        Args:
            path: the PNG file to write.
            view: "iso", "front", "back", "left", "right", "top" or "bottom"; or "sheet" for four views (iso, front, top, right) in one picture.
            size: (width, height) in pixels.
            models: the models to draw (or their names); None: every shown model.
            photos: False to leave the photos out.
            perspective: False to draw without perspective, so things keep their proportions however far away they
                are. Best for comparing a model with a photo behind it.
            camera: draw from exactly this camera instead of from `view`: a dict with position, look_at and up (each
                (x, y, z)) and, if wanted, view_angle in degrees. The marks a person draws on the view come with one.

        Raises:
            ValueError: for an unknown view or a camera that cannot be used, or when there is nothing to draw.

        Example:
            project.render("look.png", view="front")
        """
        from meshmaster import render as drawing

        chosen = [m for m in self.models if m.visible] if models is None else lookup.many(self, models, ("model",), "project.render")
        shown = [p for p in self.planes if p.photo is not None and not p.hidden] if photos else []
        drawing.render(chosen, path, view, tuple(size), photo_planes=shown, perspective=perspective,
                       camera=camera)

    def render_orbit(self, path: FilePath, axis: Axis = "z", degrees: float = 360.0, seconds: float = 5.0,
                     fps: float = 12, clockwise: bool = True, back_and_forth: bool = False, loop: bool = True,
                     size: tuple = (600, 450), background: Optional[Color] = "white", view: str = "iso",
                     models: Optional[Items] = None, photos: bool = False, camera: Optional[dict] = None,
                     centered: bool = False) -> None:
        """Write an animated GIF in which the project turns, drawn off screen.

        Args:
            path: the GIF file to write.
            axis: the axis it turns around, through the middle of the picture.
            degrees: how far it turns; 360 is once around.
            seconds: the time for one full rotation of 360 degrees. Half a turn takes half as long.
            fps: frames a second, up to 50. More is smoother, and a larger file.
            clockwise: which way the models turn, as seen from the + end of the axis (from above, for z). False:
                counterclockwise.
            back_and_forth: True to turn there and then back again.
            loop: False to play once and stop.
            size: (width, height) in pixels.
            background: a color, or None for a see-through background.
            view: where it starts: "iso", "front", "back", "left", "right", "top" or "bottom", with everything in the picture.
            models: the models to draw (or their names); None: every shown model.
            photos: True to draw the shown photos on planes too. They are flat, so they can hide the model from behind.
            camera: start from exactly this camera instead of from `view`, and turn around the place it looks at: a
                dict as for `render`.
            centered: True to make that view the middle of the turn instead of its start. With degrees=90 it turns
                from 45 degrees on one side of the view to 45 degrees on the other.

        Raises:
            ValueError: for a name that does not end in .gif, for settings that cannot be used, or when there is
                nothing to draw.

        Example:
            project.render_orbit("turn.gif", degrees=90, centered=True, back_and_forth=True)
        """
        from meshmaster import render as drawing

        chosen = [m for m in self.models if m.visible] if models is None else lookup.many(self, models, ("model",), "project.render_orbit")
        shown = [p for p in self.planes if p.photo is not None and not p.hidden] if photos else []
        drawing.render_orbit(chosen, path, axis, degrees, seconds, fps, clockwise, back_and_forth, loop, tuple(size),
                             None if background is None else colors.parse(background), view, camera, shown, centered)

    def polygon_count(self, model: ModelOrName) -> int:
        """Count the triangles of a model.

        Args:
            model: the model, or its name.

        Returns:
            The number of triangles.
        """
        return len(model.mesh.triangles)

    def reduce_polygons(self, on: Optional[Items] = None, keep: Optional[float] = None,
                        count: Optional[int] = None, tolerance: Optional[float] = None) -> list[Model]:
        """Reduce the triangles of models while keeping their shape. One undo step.

        The surface stays closed: a closed model stays closed. The shape moves a little where the surface curves.
        Give keep or count, not both. With count, the count is the total for all the models, shared out among them
        in proportion to their triangles. Nothing changes if any model would be refused.

        Args:
            on: a model, group, name or pattern, or a list of them; None: the selection.
            keep: the fraction of triangles to keep, between 0 and 1, such as 0.5 for half. None with count None: 0.5.
            count: the number of triangles wanted in total, shared among the models. It must be less than their
                triangles together.
            tolerance: the most the surface may move, in the project unit. None: no limit. Each model's surface
                moves no more than this, or the reduction is refused.

        Returns:
            The models that were reduced, as a list.

        Raises:
            ValueError: when nothing is selected, when keep is not between 0 and 1, when a count is not less than
                the triangles together, when a closed model would be opened, or when the surface would move more
                than the tolerance.

        Example:
            project.reduce_polygons(keep=0.25)
            project.reduce_polygons("Scan*", count=20000, tolerance=0.1)
        """
        from meshmaster.decimate import reduce_all
        if keep is None and count is None:
            keep = 0.5
        models, planes, groups = self._split_items(on, "reduce")
        targets = [m for m in self._models_in(models, groups) if len(m.mesh.triangles)]
        if not targets:
            raise ValueError("nothing selected to reduce: select models, or pass the models to reduce")
        meshes = reduce_all([m.mesh for m in targets], keep=keep, count=count, tolerance=tolerance)
        reduced = list(zip(targets, meshes))
        before = self._snapshot()
        for model, mesh in reduced:
            model.mesh = mesh
        self._commit(before)
        return [model for model, _ in reduced]

    def decrease(self, blend: Optional[float] = None, on: Optional[Items] = None, detail: Optional[float] = None,
                 name: Optional[str] = None) -> Model:
        """Fill the creases where shapes meet, so they flow into each other like clay. One undo step.

        Several models become one, with the places where they meet filled too. Their parts may overlap. Gaps and
        grooves narrower than about twice the blend are filled as well, so cut fine lines afterward. The surface is
        made anew: sharp outside edges are rounded by about one detail, and exact faces are dropped.

        Args:
            blend: how round the creases become: the radius of a ball that just fits in them afterward, in the
                project unit. None: 3% of the longest side of the models together.
            on: a model, group, name or pattern, or a list of them; None: the selection.
            detail: the size of the smallest shapes kept, in the project unit. Half of it takes four to eight times
                as long. None: chosen from the blend and the size.
            name: the name of the result. None: the name of the first model.

        Returns:
            The model made, in the first model's color. It is selected.

        Raises:
            ValueError: when nothing is selected, when blend or detail is not more than 0, when a model is not
                closed, or when the detail is too fine for the size of the models.

        Example:
            project.decrease(blend=3, on=["Body", "Leg*"])
        """
        from meshmaster import decrease
        models, planes, groups = self._split_items(on, "decrease")
        targets = [m for m in self._models_in(models, groups) if len(m.mesh.triangles)]
        if not targets:
            raise ValueError("nothing selected to decrease: select models, or pass the models to decrease")
        if blend is None:
            blend = decrease.usual_blend([m.mesh for m in targets])
        mesh = decrease.fill_creases([m.mesh for m in targets], blend, detail,
                                     lambda: sandbox.checkpoint("filling the creases"))
        before = self._snapshot()
        lead, others = targets[0], targets[1:]
        if others:
            self._remove_models(others)
        lead.mesh = mesh
        lead.wireframe = all(m.wireframe for m in targets)
        if name and name.strip():
            lead.name = naming.unique_name(name.strip(), [m for m in self.models if m is not lead])
        self.selection = [lead]
        self._commit(before)
        return lead

    def project_polygon_count(self) -> int:
        """Count the triangles of all the models in the project.

        Returns:
            The number of triangles.
        """
        return sum(self.polygon_count(m) for m in self.models)

    def undo(self) -> None:
        """Take back the last step. Does nothing when there is none.
        """
        if not self._undo:
            return
        step = self._undo.pop()
        self._restore(step[0])
        self._redo.append(step)
        self._mark_after_history()

    def redo(self) -> None:
        """Do again the step that undo took back. Does nothing when there is none.
        """
        if not self._redo:
            return
        step = self._redo.pop()
        self._restore(step[1])
        self._undo.append(step)
        self._mark_after_history()

    def _mark_after_history(self):
        """After undo or redo: the project is unchanged only when it is back at the step it was saved at."""
        top = self._undo[-1] if self._undo else None
        self.dirty = self._display_changed or top is not self._saved_top
        self._notify("content")

    def _display_change(self):
        """How something is displayed changed. That is saved with the project but is never an undo step."""
        self.dirty = True
        self._display_changed = True
        self._notify("display")

    def save(self, path: FilePath) -> None:
        """Write the project to a file: its models, groups, planes, names, unit and selection.

        Undo history is not saved.

        Args:
            path: the file to write.
        """
        files.write(path, self)
        self.dirty = False
        self._saved_top = self._undo[-1] if self._undo else None
        self._display_changed = False
        self._notify("saved")

    def set_unit(self, unit: UnitName) -> None:
        """Change the project's unit, scaling every model and plane so each keeps its real size.

        One undo step.

        Args:
            unit: "millimeter", "centimeter" or "inch".

        Raises:
            ValueError: when the unit is not one of those.
        """
        if unit not in UNIT_TO_CM:
            raise ValueError(f"unknown unit: {unit}")
        factor = UNIT_TO_CM[self.unit] / UNIT_TO_CM[unit]
        before = self._snapshot()
        for model in self.models:
            model.mesh = model.mesh.scale(factor)
        for plane in self.planes:  # a plane keeps its place among the models
            plane.origin = plane.origin * factor
            if plane.photo is not None:
                plane.photo = replace(plane.photo, width=plane.photo.width * factor)
        self.unit = unit
        self._commit(before)

    def load_stl(self, path: FilePath, unit: UnitName) -> Model:
        """Add the model in an STL file, named after the file.

        Args:
            path: the STL file.
            unit: the unit the numbers in the file are in: "millimeter", "centimeter" or "inch"; they are
                converted to the project's unit.

        Returns:
            The new model.
        """
        return self.add_stl_mesh(import_stl(path), Path(path).stem, unit)

    @staticmethod
    def read_stl(path: FilePath) -> Mesh:
        """Read the mesh in an STL file, as written (no unit applied).

        Pass it to add_stl_mesh to import it.

        Args:
            path: the STL file.

        Returns:
            The mesh.
        """
        return import_stl(path)

    def add_stl_mesh(self, mesh: Mesh, name: str, unit: UnitName) -> Model:
        """Add an already-read STL mesh whose numbers are in `unit`, converted to the project's unit.

        Args:
            mesh: the mesh, from read_stl.
            name: the name of the new model, made unique.
            unit: the unit the mesh's numbers are in: "millimeter", "centimeter" or "inch".

        Returns:
            The new model.
        """
        factor = UNIT_TO_CM[unit] / UNIT_TO_CM[self.unit]
        before = self._snapshot()
        model = Model(mesh.scale(factor), load_unit=unit, name=naming.unique_name(name, self.models))
        self.models.append(model)
        self._commit(before)
        return model

    def _write_stl(self, models, path, binary, unit=None):
        """Write the models in `unit`. STL files carry no unit, and programs usually read the numbers as
        millimeters, so a file written in centimeters shows up a tenth of its size."""
        vertices, triangles, offset = [], [], 0
        for model in models:
            vertices.append(model.mesh.vertices)
            triangles.append(model.mesh.triangles + offset)
            offset += len(model.mesh.vertices)
        factor = UNIT_TO_CM[self.unit] / UNIT_TO_CM[unit or self.unit]
        combined = Mesh(np.vstack(vertices) * factor, np.vstack(triangles))
        export_stl(combined, path, ascii=not binary)

    def add_shape(self, kind: Literal["box", "cylinder", "cone", "sphere", "tube", "torus", "capsule", "pyramid"],
                  name: Optional[str] = None, **sizes: float) -> Model:
        """Add a basic shape and select it.

        The sizes are in the project's unit; the ones not given have defaults. The sizes each kind takes
        (defaults in brackets): box: size=(x, y, z) [(1, 1, 1)]; cylinder: diameter [1], height [1], segments;
        cone: diameter [1], height [1], segments; sphere: diameter [1], segments; tube: outer_diameter [2],
        inner_diameter [1], height [1], segments; torus: ring_diameter [3], thickness [1], segments;
        capsule: diameter [1], length [2], segments; pyramid: sides [4], base [1], height [1]. Segments (None by
        default) is how many flat sides a round shape has.

        Args:
            kind: "box", "cylinder", "cone", "sphere", "tube", "torus", "capsule" or "pyramid".
            name: the name of the model, made unique; None: the kind and a number ("Cylinder 1").
            sizes: the sizes for the kind, as keyword arguments, for example diameter=2, height=6.

        Returns:
            The new model.

        Raises:
            ValueError: when `kind` is not one of the shapes.

        Example:
            peg = project.add_shape("cylinder", diameter=2, height=6, name="peg")
        """
        builders = {
            "box": lambda size=(1, 1, 1): shapes.box(size),
            "cylinder": lambda diameter=1, height=1, segments=None: shapes.cylinder(diameter, height, segments),
            "cone": lambda diameter=1, height=1, segments=None: shapes.cone(diameter, height, segments),
            "sphere": lambda diameter=1, segments=None: shapes.sphere(diameter, segments),
            "tube": lambda outer_diameter=2, inner_diameter=1, height=1, segments=None:
                shapes.tube(outer_diameter, inner_diameter, height, segments),
            "torus": lambda ring_diameter=3, thickness=1, segments=None: shapes.torus(ring_diameter, thickness, segments),
            "capsule": lambda diameter=1, length=2, segments=None: shapes.capsule(diameter, length, segments),
            "pyramid": lambda sides=4, base=1, height=1: shapes.pyramid(sides, base, height),
        }
        if kind not in builders:
            raise ValueError(f"unknown shape: {kind}")
        vertices, triangles = builders[kind](**sizes)
        label = kind.capitalize()
        before = self._snapshot()
        model = Model(Mesh(vertices, triangles), load_unit=self.unit,
                      name=naming.unique_name(name.strip(), self.models) if name and name.strip()
                      else f"{label} {naming.next_number(label, self.models)}")
        self.models.append(model)
        self.selection = [model]
        self._commit(before)
        return model

    def add_text(self, text: str, font: Optional[str] = None, size: float = 10.0, depth: float = 2.0,
                 align: str = "center", facing: str = "front", position: Sequence[float] = (0.0, 0.0, 0.0),
                 spin: float = 0.0, line_spacing: float = 1.5, radius: Optional[float] = None,
                 angle: Optional[float] = None, curve: str = "outward", on_face: Optional[Face] = None,
                 offset: float = 0.0, shift: Sequence[float] = (0.0, 0.0), operation: Optional[str] = None,
                 name: Optional[str] = None) -> Model:
        """Add lettering as a solid model and select it.

        The letters stand `depth` deep and face one of the standard views (the Front view by default, so they read
        left to right from the front). Join the model to another with `boolean` to raise text, or cut it from one to
        sink the text in. Letters with holes (O, A, B) and separate pieces (i, a word) come out right.

        Markup in the text: `**bold**`, `*italic*` and `***both***`; `\\*` is a plain star. A new line ("\\n")
        starts another line.

        Args:
            text: the text, with optional markup and new lines.
            font: a bundled font family by name (`fonts.names()`: Lato, Bricolage Grotesque, Lora, IBM Plex Serif,
                IBM Plex Mono, Erica One, Nothing You Could Do; "Lora Bold" is Lora with bold as the base style) or
                the path of a .ttf or .otf file; None: Lato. A style a family lacks shows in the nearest one.
            size: the height of capital letters, in the project's unit.
            depth: how far the letters stand out, in the project's unit.
            align: how lines sit against each other and the origin: "left" (lines start at it), "center" or "right"
                (lines end at it).
            facing: the view the text reads from: "front", "back", "left", "right", "top" or "bottom"; the letters
                stand out toward that view.
            position: where the middle of the text goes (x, y, z) in the project's unit.
            spin: degrees to turn the text about the direction it faces, counterclockwise as the viewer sees it.
            line_spacing: the distance between lines, as a multiple of `size`.
            radius: None: flat text. A number: bend the text around a cylinder of this radius (the project's unit),
                measured at the back of the letters. The text is centered on `position`.
            angle: None, or the degrees of arc the text should cover; the radius follows from the text's length. Give
                `radius` or `angle`, not both.
            curve: "outward": the letters stand on the outside of the cylinder (it lies behind the text, readable
                from outside); "inward": on the inside (the cylinder lies in front of the text, readable from inside).
            on_face: a face (for example `project.face_selection[0]`) to lay the text on: it is turned to lie on the
                face, reading upright (up is the world's +Z along the face; +Y on a face looking up or down), centered
                on the face's center. `facing` and `position` are not used then (use `offset` and `shift`).
            offset: with `on_face`, how far the back of the letters is from the face along its outward normal, in the
                project's unit: 0 stands them on the face, negative sinks them in (-depth: flush with the face).
            shift: with `on_face`, (across, up) distances from the face's center, along the way the text reads and up
                the face.
            operation: with `on_face`: None adds the text as a model of its own; "join" adds it to the face's model
                (raised letters), "cut" cuts it from that model (sunk letters), as one undo step. The model keeps its
                name, color and group.
            name: the name of the model, made unique; None: "Text" and a number. Not used with "join" or "cut".

        Returns:
            The new model; with `operation`, the face's model, changed.

        Raises:
            ValueError: for empty text, a size, depth or line_spacing that is not positive, an unknown font, align,
                facing, curve or operation, a radius or angle that does not fit (a text that would wrap a full turn, a
                radius not bigger than the depth inside), an operation or position without or against `on_face`, a
                character the font lacks, a glyph the geometry kernel cannot build, or a join or cut the kernel refuses.

        Example:
            label = project.add_text("Shelf **3**", font="Lora", size=8, depth=1.5, position=(0, -20, 30))
            band = project.add_text("AROUND THE JAR", size=6, depth=1, radius=30, position=(0, -30, 20))
            project.select_face(box, 4)
            project.add_text("No. 7", size=5, depth=1, on_face=project.face_selection[0], offset=-1, operation="cut")
        """
        if operation not in (None, "join", "cut"):
            raise ValueError("operation must be None, 'join' or 'cut'")
        if operation and on_face is None:
            raise ValueError(f"{operation} needs on_face: the face of the model to {operation} the text to")
        target = None
        if on_face is not None:
            if any(float(c) != 0.0 for c in position):
                raise ValueError("position is not used with on_face: use offset and shift to place the text")
            target, region = on_face
            item = face_item(target, region)
            normal = item.normal if target.mesh.volume >= 0 else -item.normal
            facing, position = lettering.place_on_face(face_middle(item), normal, offset, shift)
        mesh, _, letters = lettering.build(text, font, size, depth, align, facing, position, spin, line_spacing, radius,
                                           angle, curve, want_part=True)
        if operation:
            return self._text_on_model(target, letters, mesh, operation)
        # not remembered as a solid: matching a long text's faces is slow, and shaping the text later makes its
        # solid from the triangles like any model's
        before = self._snapshot()
        model = Model(mesh, load_unit=self.unit,
                      name=naming.unique_name(name.strip(), self.models) if name and name.strip()
                      else f"Text {naming.next_number('Text', self.models)}")
        self.models.append(model)
        self.selection = [model]
        self._commit(before)
        return model

    def _text_on_model(self, target, letters, letters_mesh, operation):
        """Join lettering to a model or cut it from it, on exact solids where the model has one, so letters that
        touch the face exactly (or sit flush in it) combine cleanly. The model keeps its name, color and group."""
        try:
            solid = solids.solid_of(target.mesh)
        except ValueError:
            solid = None  # too many faces to make an exact solid (a scan): use the triangles
        result = None
        if solid is not None:
            try:
                part = solid.part.fuse(letters) if operation == "join" else solid.part.cut(letters)
                result = part.mesh(angle=solids.ANGLE)
            except (ModelingError, KernelError):
                result = None
        if result is None:
            result = self._combine("union" if operation == "join" else "difference", [_outward(target)],
                                   [letters_mesh], f"{'joining' if operation == 'join' else 'cutting'} the text")
            part = None
        if len(result.triangles) == 0:
            raise ValueError("The result is empty, so nothing was changed.")
        before = self._snapshot()
        target.mesh = Mesh(np.asarray(result.vertices), np.asarray(result.triangles))
        if part is not None and len(target.mesh.triangles) <= self._REMEMBER_SOLID_TRIANGLES:
            solids.adopt(part, target.mesh)  # later shaping stays exact; skipped for long texts (matching is slow)
        self.selection = [target]
        self._commit(before)
        return target

    _REMEMBER_SOLID_TRIANGLES = 2500

    # ---- the verbs: each takes models, planes and groups (or names, patterns, lists) -------------------------

    def _split_items(self, items, verb):
        """(models, planes, groups) of the items given; nothing given means the selection."""
        if items is None:
            items = [*self.selection, *self.plane_selection]
            if not items:
                raise ValueError(f"nothing selected to {verb}")
        elif not isinstance(items, (list, tuple)):
            items = [items]
        if not items:
            raise ValueError(f"nothing to {verb}")
        return ([i for i in items if isinstance(i, Model)], [i for i in items if isinstance(i, Plane)],
                [i for i in items if isinstance(i, Group)])

    @staticmethod
    def _models_in(models, groups):
        """The models, then the members of the groups, each once."""
        found = []
        for m in [*models, *(m for g in groups for m in g.members)]:
            if not any(m is f for f in found):
                found.append(m)
        return found

    def delete(self, on: Optional[Items] = None) -> None:
        """Delete models, planes and groups (a group's models go with it), as one undo step.

        Args:
            on: a model, plane or group, a name or pattern, or a list of them; None: the selection.

        Raises:
            ValueError: when nothing is given and nothing is selected.

        Example:
            project.delete("Block")
        """
        models, planes, groups = self._split_items(on, "delete")
        before = self._snapshot()
        if planes:
            self.planes = [p for p in self.planes if not any(p is t for t in planes)]
            self.plane_selection = [p for p in self.plane_selection if not any(p is t for t in planes)]
        doomed = self._models_in(models, groups)
        if doomed:
            self._remove_models(doomed)
        self._commit(before)

    def duplicate(self, on: Optional[Items] = None, name: Optional[str] = None) -> list[Union[Model, Plane, Group]]:
        """Copy models, planes and groups, as one undo step.

        A group is copied with copies of its models. The copies of models and planes are selected.

        Args:
            on: a model, plane or group, a name or pattern, or a list of them; None: the selection.
            name: the name of the copy, made unique; None: the original's name counted on. With several copies
                of a kind, only groups, or else models, take the name.

        Returns:
            The copies, as a list (models, planes and groups).

        Raises:
            ValueError: when nothing is given and nothing is selected.

        Example:
            copies = project.duplicate("Block", name="spare")
        """
        models, planes, groups = self._split_items(on, "duplicate")
        loose = [m for m in models if not any(m is x for g in groups for x in g.members)]
        before = self._snapshot()
        wanted = name.strip() if name and name.strip() else None
        copies, made = [], []

        def copy_of(model, label=None):
            copy = self._copy_model(model, taken=self.models + copies)
            if label:
                copy.name = naming.unique_name(label, self.models + copies)
            copies.append(copy)
            return copy

        made.extend(copy_of(m, wanted if not groups else None) for m in loose)
        new_groups = []
        for group in groups:
            members = [copy_of(m) for m in group.members]
            made.extend(members)
            label = naming.unique_name(wanted, self.groups + new_groups) if wanted else \
                f"Group {naming.next_number('Group', self.groups + new_groups)}"
            new_groups.append(Group(label, members))
        made.extend(new_groups)
        plane_copies = []
        for plane in planes:
            copy = naming.named_plane(plane.copy(plane.base), self.planes + plane_copies)
            if wanted and not groups and not loose:
                copy.name = naming.unique_name(wanted, self.planes + plane_copies)
            plane_copies.append(copy)
        made.extend(plane_copies)
        self.models.extend(copies)
        self.groups.extend(new_groups)
        self.planes.extend(plane_copies)
        self.selection = copies
        self.plane_selection = plane_copies
        self._commit(before)
        return made

    def set_appearance(self, on: Optional[Items] = None, visible: Optional[bool] = None,
                       wireframe: Optional[bool] = None, color: Optional[Color] = None,
                       opacity: Optional[float] = None) -> None:
        """Change how models, planes and groups are drawn in the 3D view.

        Only the settings given are changed; the rest are left as they are. All are saved with the project. A
        change of color or opacity is an undo step; showing, hiding and wireframe are display state, which is not.
        A 3MF export carries the color, a GLB export the color and the opacity, and an STL export neither.

        Args:
            on: a model, plane or group, a name or pattern, or a list of them; None: the selection.
            visible: False to hide them, True to show them again.
            wireframe: True to draw models as wireframe (edges only), False for shaded. Planes have none.
            color: the models' own color: (red, green, blue) each 0 to 255, "#rrggbb", or a name such as "red".
                "default" goes back to the usual model color.
                Planes have none.
            opacity: from 0.0 (invisible) to 1.0 (solid, the default). Planes have none (for a photo, use
                set_photo).

        Raises:
            ValueError: when no setting is given, or nothing is given and nothing is selected.
            ValueError: when `wireframe`, `color` or `opacity` is given for a plane.
            ValueError: when `color` is not a color or `opacity` is not from 0 to 1.

        Example:
            project.set_appearance("peg*", visible=False)
            project.set_appearance("Block", wireframe=True)
            project.set_appearance("oxygen*", color="red", opacity=0.6)
            project.set_appearance("Block", color=(40, 160, 160))
            project.set_appearance("Block", color="default", opacity=1)
        """
        if visible is None and wireframe is None and color is None and opacity is None:
            raise ValueError("Say what to change: visible, wireframe, color or opacity.")
        reset = isinstance(color, str) and color.strip().lower() == "default"
        rgb = None if color is None or reset else colors.parse(color)
        alpha = None if opacity is None else colors.opacity(opacity)
        models, planes, groups = self._split_items(on, "change")
        for setting, value in (("wireframe", wireframe), ("color", color), ("opacity", opacity)):
            if planes and value is not None:
                raise ValueError(f"A plane has no {setting}; give models or groups for {setting}.")
        before = self._snapshot()
        targets = self._models_in(models, groups)
        looks = [(m.color, m.opacity) for m in targets]
        for model in targets:
            if visible is not None:
                model.hidden = not visible
            if wireframe is not None:
                model.wireframe = bool(wireframe)
            if reset or rgb is not None:
                model.color = rgb
            if alpha is not None:
                model.opacity = alpha
        if visible is not None:
            for plane in planes:
                plane.hidden = not visible
        if visible is not None or wireframe is not None:
            self._display_change()
        if [(m.color, m.opacity) for m in targets] != looks:
            self._commit(before)

    def rename(self, item: Item, name: str) -> None:
        """Give a model, plane or group a new name, as one undo step.

        Nothing happens when the name is the same.

        Args:
            item: the model, plane or group, or its name.
            name: the new name; spaces at the ends are dropped. It is not made unique.

        Raises:
            ValueError: when the name is empty.

        Example:
            project.rename("Block", "Base")
        """
        name = name.strip()
        if not name:
            raise ValueError("A name cannot be empty.")
        if name == item.name:
            return  # unchanged, so there is nothing to undo
        before = self._snapshot()
        item.name = name
        self._commit(before)

    def group(self, on: Optional[Items] = None, name: Optional[str] = None) -> Group:
        """Put models into a new group, taking them out of the groups they were in.

        A group given stands for its models. Groups left empty are removed. One undo step.

        Args:
            on: models or groups, names or patterns, or a list of them; None: the selection.
            name: the name of the group, made unique; None: "Group 1", counted on.

        Returns:
            The new group.

        Raises:
            ValueError: when nothing is given and nothing is selected.
            ValueError: when a plane is given (planes cannot be grouped).

        Example:
            project.group(["Block", "peg"], name="assembly")
        """
        models, planes, groups = self._split_items(on, "group")
        if planes:
            raise ValueError("Planes cannot be grouped; give models.")
        models = self._models_in(models, groups)
        before = self._snapshot()
        for model in models:
            old = self.group_of(model)
            if old is not None:
                old.members = [m for m in old.members if m is not model]
        self.groups = [g for g in self.groups if g.members]
        group = Group(naming.unique_name(name.strip(), self.groups) if name and name.strip()
                      else f"Group {naming.next_number('Group', self.groups)}", models)
        self.groups.append(group)
        self._commit(before)
        return group

    def ungroup(self, on: Optional[Items] = None) -> None:
        """Take models out of their groups, or take groups apart.

        A group given is dissolved; a model given leaves its group. Groups left empty are removed. Nothing happens
        (and no undo step is made) when there is nothing to take apart.

        Args:
            on: models or groups, names or patterns, or a list of them; None: the selection.

        Raises:
            ValueError: when nothing is given and nothing is selected.
        """
        models, planes, groups = self._split_items(on, "ungroup")
        grouped = [m for m in models if self.group_of(m) is not None]
        if not grouped and not any(any(g is x for x in self.groups) for g in groups):
            return  # nothing to take apart, so there is nothing to undo
        before = self._snapshot()
        self.groups = [g for g in self.groups if not any(g is x for x in groups)]
        for group in self.groups:
            group.members = [m for m in group.members if not any(m is x for x in models)]
        self.groups = [g for g in self.groups if g.members]
        self._commit(before)

    def move_to_group(self, on: Items, group: GroupOrName) -> None:
        """Put models into an existing group, taking them out of the groups they were in.

        Nothing happens (and no undo step is made) when they are all in it already.

        Args:
            on: models or groups, names or patterns, or a list of them; None: the selection.
            group: the group, or its name.

        Raises:
            ValueError: when the group is not in the project.
        """
        if not any(g is group for g in self.groups):
            raise ValueError("that group is not in the project")
        models, planes, groups = self._split_items(on, "move")
        models = [m for m in self._models_in(models, groups) if not any(m is x for x in group.members)]
        if not models:
            return  # already there, so there is nothing to undo
        before = self._snapshot()
        for old in self.groups:
            old.members = [m for m in old.members if not any(m is x for x in models)]
        group.members.extend(models)
        self.groups = [g for g in self.groups if g.members]
        self._commit(before)

    def _remove_models(self, doomed):
        ids = {id(m) for m in doomed}
        self.models = [m for m in self.models if id(m) not in ids]
        for group in self.groups:
            group.members = [m for m in group.members if id(m) not in ids]
        self.groups = [g for g in self.groups if g.members]
        self.selection = [m for m in self.selection if id(m) not in ids]

    def _copy_model(self, model, taken=None):
        taken = self.models if taken is None else taken
        return Model(Mesh(model.mesh.vertices.copy(), model.mesh.triangles.copy()),
                     load_unit=model.load_unit, name=naming.copy_name(model.name, taken), **model.look)

    def export_stl(self, path: FilePath, binary: bool = True, unit: Optional[UnitName] = None) -> None:
        """Write the selected models to one STL file.

        Args:
            path: the file to write.
            binary: True for a binary STL, False for text.
            unit: the unit to write the numbers in: "millimeter", "centimeter" or "inch"; None: the project's
                unit. STL files carry no unit, and programs usually read the numbers as millimeters.

        Raises:
            ValueError: when nothing is selected.
        """
        if not self.selection:
            raise ValueError("nothing selected to export")
        self._write_stl(self.selection, path, binary, unit)

    def export_3mf(self, path: FilePath, together: bool = True) -> None:
        """Write the selected models to one 3MF file, with their names and colors, for printing in color.

        The file says its own unit, so it opens at the right size. A model without a color is written light gray.
        Opacity is left out.

        Args:
            path: the file to write.
            together: True to join the models of each group as the parts of one object, and the models in no group
                as the parts of one more, so a slicer keeps them lined up; False to make every model an object of
                its own, which a slicer can move by itself.

        Raises:
            ValueError: when nothing is selected.
        """
        if not self.selection:
            raise ValueError("nothing selected to export")
        color_files.write_3mf(path, self._export_objects(list(self.selection), together, Path(path).stem), self.unit)

    def export_glb(self, path: FilePath) -> None:
        """Write the selected models to one GLB file, with their names, colors and opacity, for showing on a screen.

        Many viewers, web pages and presentation programs open GLB files. It is not meant for printing.

        Args:
            path: the file to write.

        Raises:
            ValueError: when nothing is selected.
        """
        if not self.selection:
            raise ValueError("nothing selected to export")
        color_files.write_glb(path, self._export_objects(list(self.selection), True, Path(path).stem), self.unit)

    def _export_objects(self, models, together, name):
        """The models as (name, models) for each object of a 3MF or GLB file. `name` is for the models in no group,
        when no group is there."""
        if not together:
            return [(m.name, [m]) for m in models]
        objects, loose = [], [m for m in models if self.group_of(m) is None]
        for group in self.groups:
            members = [m for m in models if self.group_of(m) is group]
            if members:
                objects.append((group.name, members))
        if len(loose) == 1:
            objects.append((loose[0].name, loose))
        elif loose:
            objects.append((f"{loose[0].name} and {len(loose) - 1} more" if objects else name, loose))
        return objects

    def export_selection_separately(self, folder: FilePath, binary: bool = True, keep_groups: bool = True,
                                    unit: Optional[UnitName] = None,
                                    file_type: Literal["stl", "3mf", "glb"] = "stl",
                                    together: bool = True) -> list[Path]:
        """Write one file per selected model, named after it.

        Args:
            folder: the folder to write into.
            binary: True for binary STL files, False for text.
            keep_groups: True to write a group whose models are all selected as one file named after the group.
            unit: the unit to write the numbers of STL files in: "millimeter", "centimeter" or "inch"; None: the
                project's unit. The other kinds say their own unit.
            file_type: the kind of file: "stl", "3mf" (with colors, for printing) or "glb" (with colors, for a screen).
            together: for a group in one 3MF file, True to join its models as the parts of one object.

        Returns:
            The paths of the files written, as a list.

        Raises:
            ValueError: when nothing is selected, or for an unknown file_type.
        """
        if file_type not in ("stl", "3mf", "glb"):
            raise ValueError(f'file_type must be "stl", "3mf" or "glb", not {file_type!r}')
        if not self.selection:
            raise ValueError("nothing selected to export")
        paths = []
        for stem, models in self.export_files(keep_groups):
            path = Path(folder) / f"{stem}.{file_type}"
            if file_type == "stl":
                self._write_stl(models, path, binary, unit)
            elif file_type == "3mf":
                color_files.write_3mf(path, self._export_objects(models, together, stem), self.unit)
            else:
                color_files.write_glb(path, self._export_objects(models, True, stem), self.unit)
            paths.append(path)
        return paths

    def export_files(self, keep_groups: bool = True) -> list[tuple[str, list[Model]]]:
        """Say what export_selection_separately would write, changing nothing.

        Args:
            keep_groups: True to count a group whose models are all selected as one file named after the group.

        Returns:
            The files, as a list of (file name without its ending, models), one per file.
        """
        units = []
        handled = set()
        if keep_groups:
            for group in self.groups:
                members = group.members
                if members and all(any(m is s for s in self.selection) for m in members):
                    units.append((group.name, list(members)))
                    handled.update(id(m) for m in members)
        units += [(m.name, [m]) for m in self.selection if id(m) not in handled]
        files, used = [], set()
        for name, models in units:
            stem, k = naming.safe_filename(name), 2
            while stem in used:
                stem = f"{naming.safe_filename(name)} {k}"
                k += 1
            used.add(stem)
            files.append((stem, models))
        return files


lookup.install(Project)  # calls that take models, planes or groups also take their names
