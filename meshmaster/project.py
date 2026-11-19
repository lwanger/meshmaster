import contextlib
import io
from pathlib import Path

import numpy as np
import smlibpy
from smlibpy import Mesh, export_stl, import_stl

from meshmaster import faces, files, geometry, joints as joinery, lookup, naming, settings, shapes, solids
from meshmaster.booleans import combine
from meshmaster.faces import flat_face  # also imported from here by tests and scripts
from meshmaster.files import FILE_FORMAT, ProjectFileError  # noqa: F401  (imported from here elsewhere)
from meshmaster.measure import face_item, measure, plane_item
from meshmaster.model import UNIT_TO_CM, Group, Model, Plane  # noqa: F401  (imported from here elsewhere)
from meshmaster.selection import Edge, Face, Selection, Vertex
from meshmaster.shells import overlapping_shells

# Booleans on more triangles than the boolean_warning_triangles setting are warned about before they start:
# they can take a long time. This is the setting's built-in value, kept as a name for code that refers to it.
LARGE_BOOLEAN_TRIANGLES = 100_000


VIEW_NAMES = ("top", "bottom", "front", "back", "left", "right", "fit", "fit selection")


class BooleanPlan:
    """Everything a boolean needs, checked up front. `base` and `cutters` are Meshes with outward surfaces."""

    def __init__(self, operation, keep_originals, base, cutters, models, name=None):
        self.name = name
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
        self.namespace = None  # the variables the last run left, for run_line to use (see run_source)
        self.last_output = ""  # what the last run or line printed
        self.last_skipped = []  # names of models the last split's plane did not cut
        self.dirty = False  # True once the project has changed since it was last saved or opened
        self._saved_top = None  # the newest undo step when the project was last saved (None: no steps)
        self._display_changed = False  # hide, show or wireframe since the last save: not undo steps

    def __repr__(self):
        def count(n, word):
            return f"{n} {word}{'' if n == 1 else 's'}"
        return (f"<Project: {count(len(self.models), 'model')}, {count(len(self.planes), 'plane')}, "
                f"{count(len(self.groups), 'group')}, {count(len(self.scripts), 'script')}>")

    __str__ = __repr__

    @classmethod
    def new(cls):
        project = cls()
        project.unit = settings.get().default_unit
        return project

    @classmethod
    def open(cls, path):
        """The project saved at `path`. Raises ProjectFileError, with a message for the person, when it cannot."""
        project = files.read(path, cls())
        project.dirty = False
        return project

    def add_script(self, name, source):
        """Keep a script in the project, by name. Saved with the project; not an undo step."""
        self.scripts[name] = source
        self._display_change()

    def remove_script(self, name):
        """Take a script out of the project. Not an undo step."""
        if name not in self.scripts:
            raise ValueError(f"There is no script named {name!r} in this project.")
        del self.scripts[name]
        self._display_change()

    def run_script(self, name):
        """Run a stored script on this project, as one undo step: one undo takes back everything it did. A script
        that fails changes nothing, and the error goes on up. The script is given `project`."""
        if name not in self.scripts:
            raise ValueError(f"There is no script named {name!r} in this project.")
        self.run_source(self.scripts[name])

    def run_source(self, source):
        """Run Python source on this project (it is given `project`), as one undo step. Source that fails changes
        nothing, and the error goes on up: error_line says which line of the source it was. The run starts with
        no variables of its own, so a script stands on its own; the ones it makes stay afterward for run_line to
        use, and what it prints is kept in last_output."""
        namespace = {"project": self}
        self._run(compile(source, SOURCE_NAME, "exec"), namespace)
        self.namespace = namespace

    def run_line(self, line):
        """Run one line, as one undo step. An expression (project.find()) gives back its value as text; a
        statement runs and gives back None. A line that fails changes nothing, and the error goes on up. The
        line can use, and make, variables that stay from line to line and from the last run_source."""
        if self.namespace is None:
            self.namespace = {"project": self}
        try:
            code = compile(line.strip(), SOURCE_NAME, "eval")
        except SyntaxError:
            self._run(compile(line, SOURCE_NAME, "exec"), self.namespace)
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
            with contextlib.redirect_stdout(printed):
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

    def export_script(self, name, path, project_path=None):
        """Write a stored script as a standalone .py file that runs with `python file.py`. It starts with a header
        that opens the project saved at `project_path` (or starts a new project), and then has the script's calls."""
        if name not in self.scripts:
            raise ValueError(f"There is no script named {name!r} in this project.")
        opens = f"Project.open({str(project_path)!r})" if project_path else "Project.new()"
        header = (f"{_HEADER_START}\n# Run with:  python {Path(path).name}\n"
                  f"from meshmaster.project import Project\n\nproject = {opens}\n{_HEADER_END}\n")
        Path(path).write_text(header + self.scripts[name].lstrip("\n"))

    def import_script(self, path, name=None):
        """Keep the Python file at `path` as a script of this project, under `name` (the file's name by default,
        with a number added when that is taken). A header written by export_script is left off, as the script is
        given `project` when it runs. Returns the name."""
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
    def selection(self):
        """The selected models, in project order."""
        return self.selected.models

    @selection.setter
    def selection(self, models):
        self.selected.set_kind("model", models)

    @property
    def plane_selection(self):
        return self.selected.planes

    @plane_selection.setter
    def plane_selection(self, planes):
        self.selected.set_kind("plane", planes)

    @property
    def face_selection(self):
        """The selected faces, each unpacking as (model, triangle indices), in the order they were picked."""
        return self.selected.faces

    @face_selection.setter
    def face_selection(self, faces):
        self.selected.set_kind("face", faces)

    @property
    def vertex_selection(self):
        return self.selected.vertices

    @property
    def edge_selection(self):
        """The selected edges of models' solids, in the order they were picked (see solids.py)."""
        return self.selected.edges

    def select(self, models=None):
        """Select exactly these things and nothing else: a model, plane or group, or its name, or a list of them
        (a group stands for all its members). Nothing (None or an empty list) selects nothing. Planes select as
        planes, as a click on one does in the window."""
        self.selected.replace(models)

    def set_plane_hidden(self, plane, hidden):
        self.set_planes_hidden([plane], hidden)

    def set_planes_hidden(self, planes, hidden):
        """Hide or show planes. Like hiding a model, this is not an undo step."""
        planes = [p for p in planes if p.hidden != bool(hidden)]
        if not planes:
            return
        for plane in planes:
            plane.hidden = bool(hidden)
        self._display_change()

    @property
    def section_plane(self):
        """The plane that is the section view, or None. At most one plane is."""
        return next((p for p in self.planes if p.section != "off"), None)

    def set_section(self, plane, side):
        """Hide one side of `plane` in the 3D view ("front": where its normal points, "back": the other side)
        or turn the section off ("off"). Any other plane that was the section is turned off. Display state, like
        hiding: nothing is cut and it is not an undo step."""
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

    def toggle_section(self, plane):
        """Switch the section view on this plane on or off. On, it keeps the side its normal points to (above an
        XY plane) and hides the other; Flip section side swaps them."""
        self.set_section(plane, "off" if plane.section != "off" else "back")

    def flip_section(self, plane):
        """Hide the other side of a plane that is the section view."""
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

    def duplicate_planes(self, planes=None):
        targets = list(self.plane_selection if planes is None else planes)
        if not targets:
            raise ValueError("no plane selected to duplicate")
        before = self._snapshot()
        copies = []
        for plane in targets:
            copy = naming.named_plane(plane.copy(plane.base), self.planes + copies)
            copies.append(copy)
        self.planes.extend(copies)
        self.plane_selection = copies
        self._commit(before)

    def delete_planes(self, planes=None):
        targets = list(self.plane_selection if planes is None else planes)
        if not targets:
            raise ValueError("no plane selected to delete")
        before = self._snapshot()
        self.planes = [p for p in self.planes if not any(p is t for t in targets)]
        self.plane_selection = []
        self._commit(before)

    def select_face(self, model, index, add=False):
        """Select the flat face that triangle `index` of a model belongs to.

        Without `add` the face replaces the selection, unless it is the only face already selected,
        in which case it is deselected. With `add` (Ctrl+Shift) the face is added, or removed if it
        is already selected. A face is a list of (model, triangle indices)."""
        solid = None if self.pick_single_triangles else solids.known(model.mesh)
        if solid is not None:  # a shaped model: its faces are the solid's (half of a split face is a face)
            region = solid.triangles_of(int(solid.face_of_triangle[index]))
        else:
            region = flat_face(model.mesh, index, single=self.pick_single_triangles)
        self._pick_one_kind(Face(model, region), "face", add)

    def select_vertex(self, model, index, add=False):
        """Select a corner of a model, with the same rules as a face: other kinds stay selected."""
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

    def measurement(self):
        """Angle and distances between the two selected items (faces or planes), or None unless exactly
        two are selected. Worked out from the selection each time; it is not saved with the project."""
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

    def add_plane_on_face(self, offset=0.0):
        """A plane through the center of the one selected face, parallel to it, facing the same way.
        The offset moves it along the face normal (positive is the way the face faces)."""
        if len(self.face_selection) != 1:
            raise ValueError("Select one face first.")
        model, region = self.face_selection[0]
        corners = np.asarray(model.mesh.vertices)[np.asarray(model.mesh.triangles)[list(region)]]
        first = corners[0]
        normal = np.cross(first[1] - first[0], first[2] - first[0])
        normal = normal / np.linalg.norm(normal)
        origin = np.unique(corners.reshape(-1, 3), axis=0).mean(axis=0) + float(offset) * normal
        return self.add_plane_at(origin, normal)  # the face stays selected, so another offset can follow

    def add_plane_parallel(self, offset=0.0):
        """A plane parallel to the one selected plane, moved along its normal by the offset."""
        if len(self.plane_selection) != 1:
            raise ValueError("Select one plane first.")
        plane = self.plane_selection[0]
        origin = np.asarray(plane.origin, dtype=float) + float(offset) * np.asarray(plane.normal, dtype=float)
        return self.add_plane_at(origin, plane.normal)  # the plane stays selected

    def find(self, kind="model", name=None, group=None, selected=None):
        """The models (kind="model", the default), planes ("plane") or groups ("group"), or all three ("all"),
        as a list, narrowed by: `name` (exact; a wildcard pattern such as "peg*"; or, if it has regexp characters, a regular expression; or a compiled re.compile), `group` (only members of that
        group, by object or name; for models) and `selected` (True: only the selected ones, False: only the
        others)."""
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

    def get(self, name):
        """The one model, plane or group called `name`. Says so when there is none, or more than one."""
        return lookup.by_name(self, name)

    def select_all(self):
        """Select every model. Planes and faces are deselected, as with any other change of selection."""
        self.select_items(self.models)

    def invert_selection(self):
        self.select_items([m for m in self.models if not any(m is x for x in self.selection)])

    def can_undo(self):
        return bool(self._undo)

    def group_of(self, model):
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

    def _selection_center(self):
        """The middle of the selected models and planes together."""
        points = [m.mesh.vertices for m in self._targets()]
        points += [np.asarray(p.origin, dtype=float)[None, :] for p in self.plane_selection]
        if not points:
            raise ValueError("nothing selected to transform")
        pts = np.vstack(points)
        return (pts.max(axis=0) + pts.min(axis=0)) / 2

    def select_planes(self, planes):
        """Select exactly these planes; nothing else stays selected."""
        self.selected.replace(planes)

    def select_items(self, models=(), planes=()):
        """Select exactly these models and planes; faces and vertices are deselected."""
        self.selected.replace([*models, *planes])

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
            "groups": [(g, g.name, list(g.members)) for g in self.groups],
            "selection": list(self.selection),
            "picked": self.selected.items(),  # every kind, so undo gives back the faces or edges a step was made on
            "planes": list(self.planes),
            "plane_hidden": [(p, p.hidden) for p in self.planes],
            "plane_names": [(p, p.base, p.renamed) for p in self.planes],
            "plane_geometry": [(p, p.origin.copy(), p.normal.copy()) for p in self.planes],
        }

    def _restore(self, snap):
        self.unit = snap["unit"]
        self.face_selection = []
        self.models = [m for m, _ in snap["pairs"]]
        for model, mesh in snap["pairs"]:
            model.mesh = mesh
        for model, name in snap["names"]:
            model.name = name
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
        (hidden, shown, wireframe) and "saved". Returns a function that stops the listening."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener) if listener in self._listeners else None

    def _notify(self, *what):
        for listener in list(self._listeners):
            listener(set(what))

    def _transform(self, matrix):
        """Apply a 4 x 4 matrix (see geometry.py) to the selected models and planes, as one undo step."""
        if not self.selection and not self.plane_selection:
            raise ValueError("nothing selected to transform")
        before = self._snapshot()
        flips = geometry.reflects(matrix)
        for model in self._targets():
            old = model.mesh
            # A mirror turns the surface inside out unless the triangles are reversed.
            triangles = old.triangles[:, [0, 2, 1]] if flips else old.triangles
            model.mesh = Mesh(geometry.apply(matrix, old.vertices), triangles)
            self.last_moves[id(model)] = (old, model.mesh, matrix)
        for plane in self.plane_selection:
            origin = geometry.apply(matrix, plane.origin[None, :])[0]
            tip = geometry.apply(matrix, (plane.origin + plane.normal)[None, :])[0]
            normal = tip - origin
            plane.origin = origin
            plane.normal = normal / np.linalg.norm(normal)
        self._commit(before)

    def transform_by(self, matrix):
        """Move, turn or scale the selection by a 4 x 4 matrix, as one undo step.
        The on-screen controls call this once, when a drag is released."""
        self._transform(np.asarray(matrix, dtype=float))

    def transform_targets(self):
        """The models a transform acts on: the selection, widened to whole groups when that is switched on."""
        return self._targets()

    def selection_extent(self):
        """The middle and the size along X, Y and Z of the selected models and planes together."""
        points = [m.mesh.vertices for m in self._targets()]
        points += [np.asarray(p.origin, dtype=float)[None, :] for p in self.plane_selection]
        if not points:
            raise ValueError("nothing selected")
        pts = np.vstack(points)
        return (pts.max(axis=0) + pts.min(axis=0)) / 2, pts.max(axis=0) - pts.min(axis=0)

    def boolean(self, operation, keep_originals=False, base=None, name=None):
        """Combine the selection. For difference, the base is kept and every other selected model is cut away.

        With no base given, the first selected model in project order is the base. Runs in this thread;
        the window runs the same plan in a worker process instead (see booleans.BooleanWorker). Returns the new
        model; `name` names it.
        """
        plan = self.plan_boolean(operation, keep_originals=keep_originals, base=base, name=name)
        result = combine(operation, plan.base, plan.cutters)
        return self.finish_boolean(plan, result.vertices, result.triangles)

    def plan_boolean(self, operation, keep_originals=False, base=None, name=None):
        """Check a boolean and collect what the kernel needs. Raises ValueError for anything refused up front."""
        if len(self.selection) < 2:
            raise ValueError("a boolean needs at least two selected models")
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
                           models=list(self.selection), name=name)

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
        chosen = (plan.name or "").strip()
        new = Model(result, load_unit=self.unit,
                    name=naming.unique_name(chosen, self.models) if chosen
                    else f"{label} {naming.next_number(label, self.models)}",
                    wireframe=wireframe)
        if not plan.keep_originals:
            self._remove_models(plan.models)
        self.models.append(new)
        self.selection = [new]
        self._commit(before)
        return new

    def translate(self, x=0.0, y=0.0, z=0.0):
        self._transform(geometry.move_matrix([x, y, z]))

    def rotate(self, axis="z", degrees=0.0, about=None):
        """Turn the selection about an axis through `about` (the middle of the selection if not given)."""
        unit = {"x": [1, 0, 0], "y": [0, 1, 0], "z": [0, 0, 1]}[axis]
        center = self._selection_center() if about is None else np.asarray(about, dtype=float)
        self._transform(geometry.rotate_matrix(unit, degrees, center))

    def scale(self, factor=None, x=None, y=None, z=None, about=None):
        """Scale the selected models, leaving `about` where it is (the middle of the selection if not given)."""
        if self.plane_selection:
            raise ValueError("Planes can only be moved or rotated.")
        if factor is not None:
            f = np.array([factor, factor, factor], dtype=float)
        else:
            f = np.array([x if x is not None else 1.0,
                          y if y is not None else 1.0,
                          z if z is not None else 1.0], dtype=float)
        center = self._selection_center() if about is None else np.asarray(about, dtype=float)
        self._transform(geometry.scale_matrix(f, center))

    def select_edge(self, model, index, add=False):
        """Select edge `index` of the model's solid. Without `add` it replaces the selected edges; with `add` it
        is added, or removed if it was selected."""
        self._pick_one_kind(Edge(model, index, model.mesh), "edge", add)

    def chamfer(self, length):
        """Cut the selected edges flat, `length` back along both faces. One undo step."""
        self._round_edges(lambda part, edges: part.chamfer(edges, length), length, "chamfer")

    def fillet(self, radius):
        """Round the selected edges to `radius`. One undo step; the round stays exact for later steps."""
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

    def split_face(self, model, a, b):
        """Divide a face of the model's solid along the line from point `a` to point `b`, both on the outline of
        the same face. The shape does not change; each side becomes a face of its own. One undo step."""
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

    def push_pull(self, face, distance):
        """Move a face of a model along its outward normal by `distance`: out (positive) or in; the faces
        around it follow. Works on the model's exact solid (see solids.py). One undo step; the moved face stays
        selected."""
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

    def move_to(self, x=None, y=None, z=None):
        """Move the selection (models, and planes by their origin) so the middle of its bounding box is at the
        given coordinates. An axis given as None stays where it is. One undo step; nothing happens (and no undo
        step is made) when no axis is given or the middle is already there."""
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

    def resize_to(self, x=None, y=None, z=None, keep_proportions=True):
        """Scale the selected models about the middle of their bounding box so the box measures the given size
        along each given axis. One undo step.

        With keep_proportions (the default) exactly one axis may be given and all three axes are scaled by the
        same factor; giving several is a ValueError. Without it each given axis is scaled on its own and the
        others are left alone. A size must be greater than zero; an axis the selection has no thickness along
        cannot be resized, and planes cannot be resized."""
        if not self.selection and not self.plane_selection:
            raise ValueError("Select something to resize.")
        if self.plane_selection:
            raise ValueError("Planes cannot be resized. Select models only.")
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

    def center_on_origin(self, x=True, y=True, z=True):
        """Move the selection so the middle of its bounding box is at 0 on each axis that is True."""
        self.move_to(*(0.0 if on else None for on in (x, y, z)))

    def lay_flat(self, face=None, plane=None):
        """Turn the model of a face (its whole group when grouped and transform_groups is on) so the face
        lies on a plane, then move it onto the plane. The face's outward normal ends up opposite the plane's
        normal, so the model is on the side the plane's normal points to.

        `face` defaults to the one selected face; `plane` to the one selected plane, or else Z = 0 (normal +Z,
        the model above). One undo step. The model is selected afterward."""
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

    def array_layout(self, count=(1, 1, 1), gap=(0.0, 0.0, 0.0)):
        """Where a grid array of the selection would put its copies, changing nothing: {"copies": a 4x4 matrix
        per copy (each moves every selected model), "original": None, "axis_point": None, "axis_direction":
        None}. See array."""
        if not self.selection:
            raise ValueError("nothing selected to array")
        count = tuple(int(c) for c in count)
        if any(c < 1 for c in count):
            raise ValueError("Each count must be at least 1.")
        pts = np.vstack([m.mesh.vertices for m in self.selection])
        step = pts.max(axis=0) - pts.min(axis=0) + np.array(gap, dtype=float)
        copies = [geometry.move_matrix(np.array([i, j, k], dtype=float) * step)
                  for i in range(count[0]) for j in range(count[1]) for k in range(count[2]) if (i, j, k) != (0, 0, 0)]
        return {"copies": copies, "original": None, "axis_point": None, "axis_direction": None}

    def array(self, count=(1, 1, 1), gap=(0.0, 0.0, 0.0), name=None):
        layout = self.array_layout(count, gap)
        before = self._snapshot()
        originals = list(self.selection)
        copies = []
        for matrix in layout["copies"]:
            for model in originals:
                # Copies count on from the source's number: "Sphere 3", "endcap 2".
                new = Model(Mesh(geometry.apply(matrix, model.mesh.vertices), model.mesh.triangles),
                            load_unit=model.load_unit, name=self._copy_name(model, name, copies),
                            hidden=model.hidden, wireframe=model.wireframe)
                copies.append(new)
                group = self.group_of(model)
                if group is not None:  # a copy of a grouped model belongs to the same group
                    group.members.append(new)
        self.models.extend(copies)
        self.selection = originals + copies
        self._commit(before)
        return copies

    def _copy_name(self, model, name, made):
        """The name of a copy of `model` being made: `name` (made unique) if one was given, else the source's
        name counted on."""
        if name and name.strip():
            return naming.unique_name(name.strip(), self.models + made)
        return naming.array_name(model.name, self.models + made)

    def array_around_layout(self, axis="z", count=2, angle=360.0, radius=None, rise=0.0, about="middle"):
        """Where array_around would put everything, changing nothing: {"copies": a 4x4 matrix per copy, taking
        the selected models from where they are now to where that copy goes; "original": the matrix the
        originals are moved by first (a distance from the axis was given), or None; "axis_point" and
        "axis_direction": the axis}. The arguments and errors are those of array_around."""
        if axis not in ("x", "y", "z"):
            raise ValueError("The axis must be x, y or z.")
        if about not in ("middle", "origin"):
            raise ValueError("The axis goes through the middle or the origin.")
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
        point = middle if about == "middle" else np.zeros(3)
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

    def array_around(self, axis="z", count=2, angle=360.0, radius=None, rise=0.0, about="middle", name=None):
        """Copies of the selected models turned about an axis (x, y or z), as one undo step.

        `count` is the total number of positions including the original, as in the grid array, so it makes
        count - 1 new models (at least 1). With a total `angle` of 360 the copies are 360 / count apart (the last
        stops short of the first); with any other angle the first is at 0 and the last at `angle`, the rest evenly
        between. Degrees are counterclockwise seen from the axis's tip. The axis runs through the middle of the
        selection (`about="middle"`) or the origin (`about="origin"`). `radius` is the distance from the axis to the
        middle of the selection: None or 0 leaves the models where they are; otherwise the selection (the original
        too) is first moved straight toward or away from the axis until its middle is that far from it. The axis stays where it
        was, so with about="middle" it passes through the middle the selection had before the move. A middle
        exactly on the axis is moved along +X for a Z axis, +Y for an X axis and +Z for a Y axis.
        `rise` moves each copy further along the axis than the one before, so a ring becomes a helix.
        The new copies, not the originals, become the selection. Returns them. array_around_layout says where
        everything would go without doing it."""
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
            for model, source in sources:
                new = Model(Mesh(geometry.apply(matrix, source.vertices), source.triangles),
                            load_unit=model.load_unit, name=self._copy_name(model, name, copies),
                            hidden=model.hidden, wireframe=model.wireframe)
                copies.append(new)
                group = self.group_of(model)
                if group is not None:
                    group.members.append(new)
        self.models.extend(copies)
        self.selection = copies
        self._commit(before)
        return copies

    def add_plane(self, axis, offset, name=None):
        if axis not in ("x", "y", "z"):
            raise ValueError("A plane's axis must be x, y or z.")
        return self._add(naming.named_plane(Plane(axis, offset), self.planes), name)

    def add_plane_at(self, origin, normal, name=None):
        """Add a plane through a point with a normal, which need not be along an axis."""
        if not np.linalg.norm(np.asarray(normal, dtype=float)):
            raise ValueError("A plane needs a normal.")
        return self._add(naming.named_plane(Plane.at(origin, normal), self.planes), name)

    def _add(self, plane, name=None):
        before = self._snapshot()
        if name and name.strip():
            plane.name = naming.unique_name(name.strip(), self.planes)
        self.planes.append(plane)
        self._commit(before)
        return plane

    def rename_plane(self, plane, name):
        name = name.strip()
        if not name:
            raise ValueError("A plane needs a name.")
        if name == plane.name:
            return  # unchanged, so it stays automatic and there is nothing to undo
        before = self._snapshot()
        plane.name = name
        self._commit(before)

    def mirror(self, axis=None, plane=None, name=None):
        """Add a mirrored copy of each selected model and select the copies. The originals stay where they are.

        The mirror is across the plane given, or else across the axis (x, y or z) through the center of the
        selection. Each copy joins the groups its original is in."""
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
                                      hidden=model.hidden, wireframe=model.wireframe,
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

    def split(self, plane, models=None, keep="both", joints=None):
        """Cut each target model with the plane. With keep="both" each becomes two closed halves, named "<name> low"
        and "<name> high". With keep="above" (the side the plane's normal points to) or "below" only that piece is
        kept: it replaces the model and keeps its name. The pieces are selected. A model the plane misses is left
        as it is; the names of those are left in `last_skipped`. Returns the new pieces.

        `joints` (only with keep="both") adds joints so the pieces line up when put back together, made on the exact
        solids (see meshmaster.joints): {"kind": "pegs", "count", "diameter", "length", "clearance"} or
        {"kind": "dovetail", "width", "depth", "clearance"}, in the project unit; a missing value is chosen from the
        cut. Pegs and the dovetail tab are on the piece above the plane. If the joints do not fit, a ValueError says
        why and nothing is changed."""
        if joints is not None:
            if keep != "both":
                raise ValueError("Joints need both pieces: keep both pieces, or choose no joints.")
            joints = joinery.normalized(joints, self.unit)
        if keep not in ("both", "above", "below"):
            raise ValueError("Keep both pieces, the part above the plane or the part below it.")
        import pyvista as pv

        targets = list(self.selection if models is None else models)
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
                    Model(mesh, load_unit=model.load_unit, hidden=model.hidden, wireframe=model.wireframe,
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
                      load_unit=model.load_unit, hidden=model.hidden, wireframe=model.wireframe,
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

    def is_selected(self, item):
        """True when this model, plane or group (or its name) is selected; a group is selected when all of its
        models are."""
        item = lookup.one(self, item, lookup.ORDER, "project.is_selected")
        if isinstance(item, Group):
            return bool(item.members) and all(any(m is s for s in self.selection) for m in item.members)
        return any(item is s for s in [*self.selection, *self.plane_selection])

    def set_view(self, name):
        """Set the camera: "top", "bottom", "front", "back", "left" or "right" turn it to look from there (zoom
        and pan stay); "fit" brings every shown model into view, "fit selection" the selected ones; or the name
        of a saved view. Only what is on screen changes, not the project. Shown once a script has run
        successfully."""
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

    def is_watertight(self, model):
        return faces.is_closed(model.mesh)

    def polygon_count(self, model):
        return len(model.mesh.triangles)

    def project_polygon_count(self):
        return sum(self.polygon_count(m) for m in self.models)

    def undo(self):
        if not self._undo:
            return
        step = self._undo.pop()
        self._restore(step[0])
        self._redo.append(step)
        self._mark_after_history()

    def redo(self):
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

    def set_wireframe(self, model, on):
        model.wireframe = bool(on)
        self._display_change()

    def set_group_wireframe(self, group, on):
        for model in group.members:
            model.wireframe = bool(on)
        self._display_change()

    def hide(self, model):
        model.hidden = True
        self._display_change()

    def show(self, model):
        model.hidden = False
        self._display_change()

    def save(self, path):
        """Write the current models, groups, names, units and selection. Undo history is not saved."""
        files.write(path, self)
        self.dirty = False
        self._saved_top = self._undo[-1] if self._undo else None
        self._display_changed = False
        self._notify("saved")

    def set_unit(self, unit):
        if unit not in UNIT_TO_CM:
            raise ValueError(f"unknown unit: {unit}")
        factor = UNIT_TO_CM[self.unit] / UNIT_TO_CM[unit]
        before = self._snapshot()
        for model in self.models:
            model.mesh = model.mesh.scale(factor)
        for plane in self.planes:  # a plane keeps its place among the models
            plane.origin = plane.origin * factor
        self.unit = unit
        self._commit(before)

    def load_stl(self, path, unit):
        return self.add_stl_mesh(import_stl(path), Path(path).stem, unit)

    @staticmethod
    def read_stl(path):
        """The mesh in an STL file, as written (no unit applied). Pass it to add_stl_mesh to import it."""
        return import_stl(path)

    def add_stl_mesh(self, mesh, name, unit):
        """Add an already-read STL mesh whose numbers are in `unit`, converted to the project's unit."""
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

    def add_shape(self, kind, name=None, **sizes):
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
                     load_unit=model.load_unit, hidden=model.hidden, name=naming.copy_name(model.name, taken),
                     wireframe=model.wireframe)

    def group(self, models=None, name=None):
        models = list(self.selection if models is None else models)
        if not models:
            raise ValueError("nothing selected to group")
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

    def ungroup(self, group):
        before = self._snapshot()
        self.groups = [g for g in self.groups if g is not group]
        self._commit(before)

    def ungroup_models(self, models=None):
        """Take the selected models out of whatever groups they are in; they are then outside every group."""
        models = list(self.selection if models is None else models)
        if not models:
            raise ValueError("nothing selected to ungroup")
        before = self._snapshot()
        for group in self.groups:
            group.members = [m for m in group.members if not any(m is x for x in models)]
        self.groups = [g for g in self.groups if g.members]
        self._commit(before)

    def move_to_group(self, model, group):
        """Put a model into an existing group, taking it out of the group it was in. A group left with no
        members goes away."""
        if not any(g is group for g in self.groups):
            raise ValueError("that group is not in the project")
        if any(m is model for m in group.members):
            return  # already there, so there is nothing to undo
        before = self._snapshot()
        for old in self.groups:
            old.members = [m for m in old.members if m is not model]
        group.members.append(model)
        self.groups = [g for g in self.groups if g.members]
        self._commit(before)

    def remove_from_group(self, model):
        """Take a model out of its group, if it is in one. A group left with no members goes away."""
        if self.group_of(model) is None:
            return
        before = self._snapshot()
        for group in self.groups:
            group.members = [m for m in group.members if m is not model]
        self.groups = [g for g in self.groups if g.members]
        self._commit(before)

    def rename_model(self, model, name):
        if not name.strip():
            raise ValueError("a name cannot be empty")
        if name.strip() == model.name:
            return  # unchanged, so there is nothing to undo
        before = self._snapshot()
        model.name = name.strip()
        self._commit(before)

    def rename_group(self, group, name):
        if not name.strip():
            raise ValueError("a name cannot be empty")
        if name.strip() == group.name:
            return
        before = self._snapshot()
        group.name = name.strip()
        self._commit(before)

    def delete(self, models=None):
        models = list(self.selection if models is None else models)
        if not models:
            raise ValueError("nothing selected to delete")
        before = self._snapshot()
        self._remove_models(models)
        self._commit(before)

    def delete_selection(self):
        """Delete the selected models and planes together, as one undo step."""
        if not self.selection and not self.plane_selection:
            raise ValueError("nothing selected to delete")
        before = self._snapshot()
        if self.plane_selection:
            targets = list(self.plane_selection)
            self.planes = [p for p in self.planes if not any(p is t for t in targets)]
            self.plane_selection = []
        if self.selection:
            self._remove_models(list(self.selection))
        self._commit(before)

    def duplicate_selection(self):
        """Duplicate the selected models and planes together, as one undo step. The copies are selected."""
        if not self.selection and not self.plane_selection:
            raise ValueError("nothing selected to duplicate")
        before = self._snapshot()
        model_copies = []
        for m in self.selection:
            model_copies.append(self._copy_model(m, taken=self.models + model_copies))
        self.models.extend(model_copies)
        plane_copies = []
        for p in self.plane_selection:
            plane_copies.append(naming.named_plane(p.copy(p.base), self.planes + plane_copies))
        self.planes.extend(plane_copies)
        self.selection = model_copies
        self.plane_selection = plane_copies
        self._commit(before)

    def delete_group(self, group):
        before = self._snapshot()
        self._remove_models(list(group.members))
        self._commit(before)

    def duplicate(self, models=None, name=None):
        """Copies of the models (the selection by default), selected. Returns the copies; `name` names them (a
        number is added to the second and later)."""
        models = list(self.selection if models is None else models)
        if not models:
            raise ValueError("nothing selected to duplicate")
        before = self._snapshot()
        copies = []
        for m in models:
            copy = self._copy_model(m, taken=self.models + copies)
            if name and name.strip():
                copy.name = naming.unique_name(name.strip(), self.models + copies)
            copies.append(copy)
        self.models.extend(copies)
        self.selection = copies
        self._commit(before)
        return copies

    def duplicate_group(self, group):
        before = self._snapshot()
        copies = []
        for m in group.members:
            copies.append(self._copy_model(m, taken=self.models + copies))
        self.models.extend(copies)
        new_group = Group(f"Group {naming.next_number('Group', self.groups)}", copies)
        self.groups.append(new_group)
        self.selection = copies
        self._commit(before)
        return new_group

    def export_stl(self, path, binary=True, unit=None):
        if not self.selection:
            raise ValueError("nothing selected to export")
        self._write_stl(self.selection, path, binary, unit)

    def export_selection_separately(self, folder, binary=True, keep_groups=True, unit=None):
        """One STL per selected model, named after it. With keep_groups, a group whose members are all
        selected is written as one STL named after the group."""
        if not self.selection:
            raise ValueError("nothing selected to export")
        paths = []
        for stem, models in self.export_files(keep_groups):
            path = Path(folder) / f"{stem}.stl"
            self._write_stl(models, path, binary, unit)
            paths.append(path)
        return paths

    def export_files(self, keep_groups=True):
        """What export_selection_separately would write: (file name without .stl, models) per file, read-only.
        With keep_groups, a group whose members are all selected counts as one file named after the group."""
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
