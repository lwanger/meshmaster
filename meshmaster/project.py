import io
import json
import re
import zipfile
from pathlib import Path

import numpy as np
from smlibpy import Mesh, export_stl, import_stl

from meshmaster import faces, geometry, settings, shapes
from meshmaster.booleans import combine
from meshmaster.faces import flat_face  # also imported from here by tests and scripts
from meshmaster.measure import face_item, measure, plane_item
from meshmaster.selection import Face, Selection, Vertex
from meshmaster.shells import overlapping_shells

UNIT_TO_CM = {"centimeter": 1.0, "millimeter": 0.1, "inch": 2.54}
# Written into every project file; a file with a higher number is from a newer MeshMaster.
# 1: one JSON text file (MeshMaster 0.1). 2: a zip of project.json and one geometry file per model.
FILE_FORMAT = 2


class ProjectFileError(ValueError):
    """A project file that cannot be opened. The message is written for the person opening it."""


def _why_not_a_project(path, name):
    """The message for a file that is not a zip: a project from MeshMaster 0.1, or not a project at all."""
    try:
        data = json.loads(Path(path).read_text())
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        return f"{name} is not a MeshMaster project."
    if isinstance(data, dict) and "unit" in data:
        return (f"{name} was saved by MeshMaster 0.1, whose project files this version cannot open. "
                "Open it in MeshMaster 0.1 and export the models as STL, then import them here.")
    return f"{name} is not a MeshMaster project."


def _app_version():
    from meshmaster import __version__  # here, not at the top, so this module loads on its own

    return __version__


class Model:
    def __init__(self, mesh, load_unit="centimeter", hidden=False, name="Model", wireframe=False):
        self.mesh = mesh
        self.load_unit = load_unit
        self.hidden = hidden
        self.name = name
        self.wireframe = wireframe  # shown as a wireframe in the viewport rather than shaded

    @property
    def triangles(self):
        return self.mesh.vertices[self.mesh.triangles]


def _geometry_bytes(model):
    """A model's exact vertices and triangles, as a NumPy archive."""
    buffer = io.BytesIO()
    np.savez(buffer, vertices=np.asarray(model.mesh.vertices), triangles=np.asarray(model.mesh.triangles))
    return buffer.getvalue()


def _model_from(entry, archive):
    data = np.load(io.BytesIO(archive.read(entry["file"])))
    return Model(Mesh(data["vertices"], data["triangles"]), entry["load_unit"], bool(entry["hidden"]),
                 entry["name"], bool(entry["wireframe"]))


def _write_entry(archive, name, content):
    """Write one file into the zip with a fixed date, so saving the same project twice gives the same bytes."""
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    archive.writestr(info, content)


def _named_plane(plane, existing):
    """Give a new plane its default name, "Plane 2". Its shown name adds what it is, e.g. "Plane 2 (XZ at y = 10.00)"."""
    plane.base = f"Plane {_next_number('Plane', existing)}"
    plane.renamed = False
    return plane


class Plane:
    """A cutting plane: a point on it and its unit normal. Planes made from XY, XZ or YZ and an offset
    are axis-aligned; a plane whose normal is not along an axis is described as transformed."""

    LABELS = {"z": "XY", "y": "XZ", "x": "YZ"}

    def __init__(self, axis, offset, name="Plane", hidden=False, renamed=False):
        normal = np.zeros(3)
        normal["xyz".index(axis)] = 1.0
        origin = np.zeros(3)
        origin["xyz".index(axis)] = float(offset)
        self._set(origin, normal, name, hidden, renamed)

    @classmethod
    def at(cls, origin, normal, name="Plane", hidden=False, renamed=False):
        plane = cls.__new__(cls)
        normal = np.asarray(normal, dtype=float)
        plane._set(np.asarray(origin, dtype=float), normal / np.linalg.norm(normal), name, hidden, renamed)
        return plane

    def _set(self, origin, normal, name, hidden, renamed=False):
        self.origin = origin
        self.normal = normal
        self.base = name      # "Plane 2", until the plane is renamed
        self.renamed = renamed
        self.hidden = hidden

    @property
    def name(self):
        """The name shown in the list. Until the plane is renamed it follows the plane's geometry."""
        return self.base if self.renamed else f"{self.base} ({self.describe()})"

    @name.setter
    def name(self, value):
        self.base = value
        self.renamed = True

    @property
    def axis(self):
        """The axis the normal lies along, or None when the plane is transformed."""
        for index in range(3):
            unit = np.zeros(3)
            unit[index] = 1.0
            if np.allclose(np.abs(self.normal), unit, atol=1e-9):
                return "xyz"[index]
        return None

    @property
    def label(self):
        return self.LABELS[self.axis] if self.axis else None

    @property
    def offset(self):
        """Where the plane crosses its axis (aligned planes only; others use the distance from the origin)."""
        if self.axis:
            return float(self.origin["xyz".index(self.axis)])
        return float(self.origin @ self.normal)

    def describe(self):
        if self.axis is None:
            return "transformed"
        return f"{self.label} at {self.axis} = {self.offset:.2f}"

    def copy(self, name, hidden=None):
        return Plane.at(self.origin.copy(), self.normal.copy(), name, self.hidden if hidden is None else hidden)


def _plane_from_file(data, index):
    """A plane from the file: a point and a normal, or the older axis and offset."""
    name = data.get("name") or f"Plane {index + 1}"
    hidden = data.get("hidden", False)
    renamed = data.get("renamed")
    if renamed is None:  # saved before automatic names: a name with its label in brackets was automatic
        match = re.fullmatch(r"(Plane \d+)(?: \(.*\))?", name)
        name, renamed = (match.group(1), False) if match else (name, True)
    if "origin" in data:
        return Plane.at(data["origin"], data["normal"], name, hidden, renamed)
    return Plane(data["axis"], data["offset"], name, hidden, renamed)


class Group:
    def __init__(self, name, members=None):
        self.name = name
        self.members = list(members or [])


# Booleans on more triangles than the boolean_warning_triangles setting are warned about before they start:
# they can take a long time. This is the setting's built-in value, kept as a name for code that refers to it.
LARGE_BOOLEAN_TRIANGLES = 100_000


class BooleanPlan:
    """Everything a boolean needs, checked up front. `base` and `cutters` are Meshes with outward surfaces."""

    def __init__(self, operation, keep_originals, base, cutters, models):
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


def _unique_name(name, taken):
    """The name itself if no model has it, else "name 2", "name 3" and so on."""
    names = {m.name for m in taken}
    candidate, k = name, 2
    while candidate in names:
        candidate = f"{name} {k}"
        k += 1
    return candidate


def _safe_filename(name):
    return re.sub(r'[\\/:*?"<>|]', "_", name)


def _copy_name(name, taken):
    """A numbered name ("Sphere 1") gets the next number for its prefix; any other name gets " copy", then " copy 2" etc."""
    base = re.sub(r"( copy( \d+)?)+$", "", name)
    match = re.fullmatch(r"(.+) (\d+)", base)
    if match:
        return f"{match.group(1)} {_next_number(match.group(1), taken)}"
    names = {m.name for m in taken}
    candidate, k = f"{base} copy", 2
    while candidate in names:
        candidate = f"{base} copy {k}"
        k += 1
    return candidate


def _next_number(prefix, items):
    numbers = []
    for item in items:
        match = re.fullmatch(re.escape(prefix) + r" (\d+)(?: \(.*\))?", item.name)
        if match:
            numbers.append(int(match.group(1)))
    return max(numbers, default=0) + 1


def _array_name(name, taken):
    """Name for an array copy: the source's name with the next number ("Sphere 3"). A name with no number
    counts on from 2 ("endcap 2"), since the source itself is the first."""
    match = re.fullmatch(r"(.+) (\d+)", name)
    base = match.group(1) if match else name
    return f"{base} {max(_next_number(base, taken), 2)}"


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
        self._listeners = []  # told what changed; see subscribe()
        self.selected = Selection(self, on_change=lambda: self._notify("selection"))
        self.pick_single_triangles = False  # a pick takes one triangle, not the whole flat face
        self._measured = None  # (what was measured, the result), so the same selection is not measured twice
        # id(model) -> (mesh before, mesh after, matrix) for each model's latest transform. The 3D view uses it
        # to move what it has drawn instead of working the drawing out again. Not part of undo or the file.
        self.last_moves = {}
        self.dirty = False  # True once the project has changed since it was last saved or opened
        self._saved_top = None  # the newest undo step when the project was last saved (None: no steps)
        self._display_changed = False  # hide, show or wireframe since the last save: not undo steps

    @classmethod
    def new(cls):
        project = cls()
        project.unit = settings.get().default_unit
        return project

    @classmethod
    def open(cls, path):
        name = Path(path).name
        if not zipfile.is_zipfile(path):
            raise ProjectFileError(_why_not_a_project(path, name))
        try:
            with zipfile.ZipFile(path) as archive:
                if "project.json" not in archive.namelist():
                    raise ProjectFileError(f"{name} is not a MeshMaster project.")
                data = json.loads(archive.read("project.json"))
                if not isinstance(data, dict):
                    raise ProjectFileError(f"{name} is not a MeshMaster project.")
                if data.get("format", 0) > FILE_FORMAT:
                    raise ProjectFileError(f"{name} was saved by a newer version of MeshMaster, "
                                           "so this version cannot open it.")
                return cls._from_manifest(data, archive, name)
        except (zipfile.BadZipFile, json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ProjectFileError(f"{name} is not a complete MeshMaster project (damaged: {error}).") from error

    @classmethod
    def _from_manifest(cls, data, archive, name):
        try:
            project = cls()
            project.unit = data["unit"]
            project.models = [_model_from(entry, archive) for entry in data["models"]]
            project.groups = [Group(g["name"], [project.models[i] for i in g["members"]])
                              for g in data.get("groups", [])]
            project.transform_groups = data.get("transform_groups", True)
            project.selection = [project.models[i] for i in data["selection"]]
            project.scripts = data.get("scripts", {})
            project.planes = [_plane_from_file(p, i) for i, p in enumerate(data.get("planes", []))]
        except ProjectFileError:
            raise
        except (KeyError, IndexError, TypeError, ValueError, OSError, zipfile.BadZipFile) as error:
            raise ProjectFileError(f"{name} is not a complete MeshMaster project "
                                   f"(missing or damaged: {error}).") from error
        project.dirty = False
        return project

    def add_script(self, name, source):
        self.scripts[name] = source

    def run_script(self, name):
        exec(compile(self.scripts[name], name, "exec"), {"project": self})

    def export_script(self, name, path):
        Path(path).write_text(self.scripts[name])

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

    def select(self, models):
        """Select exactly these models; nothing else stays selected."""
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

    def duplicate_planes(self, planes=None):
        targets = list(self.plane_selection if planes is None else planes)
        if not targets:
            raise ValueError("no plane selected to duplicate")
        before = self._snapshot()
        copies = []
        for plane in targets:
            copy = _named_plane(plane.copy(plane.base), self.planes + copies)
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
        face = Face(model, flat_face(model.mesh, index, single=self.pick_single_triangles))
        self._pick_one_kind(face, "face", add)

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

    def boolean(self, operation, keep_originals=False, base=None):
        """Combine the selection. For difference, the base is kept and every other selected model is cut away.

        With no base given, the first selected model in project order is the base. Runs in this thread;
        the window runs the same plan in a worker process instead (see booleans.BooleanWorker).
        """
        plan = self.plan_boolean(operation, keep_originals=keep_originals, base=base)
        result = combine(operation, plan.base, plan.cutters)
        return self.finish_boolean(plan, result.vertices, result.triangles)

    def plan_boolean(self, operation, keep_originals=False, base=None):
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
                           models=list(self.selection))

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
        new = Model(result, load_unit=self.unit, name=f"{label} {_next_number(label, self.models)}",
                    wireframe=wireframe)
        if not plan.keep_originals:
            self._remove_models(plan.models)
        self.models.append(new)
        self.selection = [new]
        self._commit(before)
        return new

    def translate(self, x=0.0, y=0.0, z=0.0):
        self._transform(geometry.move_matrix([x, y, z]))

    def rotate(self, axis="z", degrees=0.0):
        unit = {"x": [1, 0, 0], "y": [0, 1, 0], "z": [0, 0, 1]}[axis]
        self._transform(geometry.rotate_matrix(unit, degrees, self._selection_center()))

    def scale(self, factor=None, x=None, y=None, z=None):
        if self.plane_selection:
            raise ValueError("Planes can only be moved or rotated.")
        if factor is not None:
            f = np.array([factor, factor, factor], dtype=float)
        else:
            f = np.array([x if x is not None else 1.0,
                          y if y is not None else 1.0,
                          z if z is not None else 1.0], dtype=float)
        self._transform(geometry.scale_matrix(f, self._selection_center()))

    def array(self, count=(1, 1, 1), gap=(0.0, 0.0, 0.0)):
        if not self.selection:
            raise ValueError("nothing selected to array")
        pts = np.vstack([m.mesh.vertices for m in self.selection])
        extent = pts.max(axis=0) - pts.min(axis=0)
        step = extent + np.array(gap, dtype=float)
        before = self._snapshot()
        originals = list(self.selection)
        copies = []
        for i in range(count[0]):
            for j in range(count[1]):
                for k in range(count[2]):
                    if (i, j, k) == (0, 0, 0):
                        continue
                    offset = np.array([i, j, k], dtype=float) * step
                    for model in originals:
                        # Copies count on from the source's number: "Sphere 3", "endcap 2".
                        name = _array_name(model.name, self.models + copies)
                        new = Model(Mesh(model.mesh.vertices + offset, model.mesh.triangles),
                                    load_unit=model.load_unit, name=name,
                                    hidden=model.hidden, wireframe=model.wireframe)
                        copies.append(new)
                        group = self.group_of(model)
                        if group is not None:  # a copy of a grouped model belongs to the same group
                            group.members.append(new)
        self.models.extend(copies)
        self.selection = originals + copies
        self._commit(before)

    def add_plane(self, axis, offset):
        if axis not in ("x", "y", "z"):
            raise ValueError("A plane's axis must be x, y or z.")
        return self._add(_named_plane(Plane(axis, offset), self.planes))

    def add_plane_at(self, origin, normal):
        """Add a plane through a point with a normal, which need not be along an axis."""
        if not np.linalg.norm(np.asarray(normal, dtype=float)):
            raise ValueError("A plane needs a normal.")
        return self._add(_named_plane(Plane.at(origin, normal), self.planes))

    def _add(self, plane):
        before = self._snapshot()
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

    def mirror(self, axis=None, plane=None):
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
            copies[id(model)] = Model(Mesh(mirrored, triangles), load_unit=model.load_unit,
                                      hidden=model.hidden, wireframe=model.wireframe,
                                      name=f"{model.name} mirror")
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

    def split(self, plane, models=None):
        """Cut each target model with the plane. Each becomes two closed halves, and the halves are selected."""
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
            tris = np.asarray(model.mesh.triangles, dtype=np.int64)
            surface = pv.PolyData(np.asarray(model.mesh.vertices, dtype=float),
                                  np.hstack([np.full((len(tris), 1), 3), tris]).ravel())
            low = surface.clip_closed_surface(normal=-normal, origin=origin)
            high = surface.clip_closed_surface(normal=normal, origin=origin)
            if low.n_faces == 0 or high.n_faces == 0:
                skipped.append(model.name)
                continue
            halves = [
                Model(Mesh(np.asarray(half.points, dtype=float),
                           np.asarray(half.regular_faces, dtype=int)),
                      load_unit=model.load_unit, hidden=model.hidden, wireframe=model.wireframe,
                      name=f"{model.name} {side}")
                for side, half in (("low", low), ("high", high))]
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
        return skipped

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
        selection = [i for i, m in enumerate(self.models) if any(m is x for x in self.selection)]
        index = {id(m): i for i, m in enumerate(self.models)}
        groups = [{"name": g.name, "members": [index[id(m)] for m in g.members if id(m) in index]}
                  for g in self.groups]
        files = {f"models/{i + 1}.npz": model for i, model in enumerate(self.models)}
        data = {"format": FILE_FORMAT, "app": f"MeshMaster {_app_version()}", "unit": self.unit,
                "models": [{"file": file, "name": m.name, "load_unit": m.load_unit, "hidden": m.hidden,
                            "wireframe": m.wireframe} for file, m in files.items()],
                "selection": selection,
                "scripts": self.scripts, "groups": groups, "transform_groups": self.transform_groups,
                "planes": [{"origin": [float(v) for v in p.origin], "normal": [float(v) for v in p.normal],
                            "name": p.base, "renamed": p.renamed, "hidden": p.hidden} for p in self.planes]}
        with zipfile.ZipFile(path, "w") as archive:
            _write_entry(archive, "project.json", json.dumps(data, indent=1))
            for file, model in files.items():
                _write_entry(archive, file, _geometry_bytes(model))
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
        model = Model(mesh.scale(factor), load_unit=unit, name=_unique_name(name, self.models))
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

    def add_shape(self, kind, **sizes):
        builders = {
            "box": lambda size=(1, 1, 1): shapes.box(size),
            "cylinder": lambda diameter=1, height=1: shapes.cylinder(diameter, height),
            "cone": lambda diameter=1, height=1: shapes.cone(diameter, height),
            "sphere": lambda diameter=1: shapes.sphere(diameter),
            "pyramid": lambda sides=4, base=1, height=1: shapes.pyramid(sides, base, height),
        }
        if kind not in builders:
            raise ValueError(f"unknown shape: {kind}")
        vertices, triangles = builders[kind](**sizes)
        label = kind.capitalize()
        before = self._snapshot()
        model = Model(Mesh(vertices, triangles), load_unit=self.unit,
                      name=f"{label} {_next_number(label, self.models)}")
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
                     load_unit=model.load_unit, hidden=model.hidden, name=_copy_name(model.name, taken),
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
        group = Group(name or f"Group {_next_number('Group', self.groups)}", models)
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
            plane_copies.append(_named_plane(p.copy(p.base), self.planes + plane_copies))
        self.planes.extend(plane_copies)
        self.selection = model_copies
        self.plane_selection = plane_copies
        self._commit(before)

    def delete_group(self, group):
        before = self._snapshot()
        self._remove_models(list(group.members))
        self._commit(before)

    def duplicate(self, models=None):
        models = list(self.selection if models is None else models)
        if not models:
            raise ValueError("nothing selected to duplicate")
        before = self._snapshot()
        copies = []
        for m in models:
            copies.append(self._copy_model(m, taken=self.models + copies))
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
        new_group = Group(f"Group {_next_number('Group', self.groups)}", copies)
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
            stem, k = _safe_filename(name), 2
            while stem in used:
                stem = f"{_safe_filename(name)} {k}"
                k += 1
            used.add(stem)
            files.append((stem, models))
        return files
