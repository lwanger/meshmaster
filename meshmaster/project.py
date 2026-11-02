import base64
import io
import json
from functools import reduce
from datetime import date
from pathlib import Path

import numpy as np
from smlibpy import Mesh, export_stl, import_stl

from meshmaster import shapes

UNIT_TO_CM = {"centimeter": 1.0, "millimeter": 0.1, "inch": 2.54}


class Model:
    def __init__(self, mesh, load_unit="centimeter", hidden=False, name="Model"):
        self.mesh = mesh
        self.load_unit = load_unit
        self.hidden = hidden
        self.name = name

    @property
    def triangles(self):
        return self.mesh.vertices[self.mesh.triangles]


def _encode_models(models):
    encoded = []
    for model in models:
        buf = io.BytesIO()
        np.savez(buf, vertices=model.mesh.vertices, triangles=model.mesh.triangles,
                 load_unit=np.array(model.load_unit), hidden=np.array(model.hidden),
                 name=np.array(model.name))
        encoded.append(base64.b64encode(buf.getvalue()).decode("ascii"))
    return encoded


def _decode_models(encoded):
    models = []
    for index, text in enumerate(encoded):
        data = np.load(io.BytesIO(base64.b64decode(text)))
        name = str(data["name"]) if "name" in data.files else f"Model {index + 1}"
        models.append(Model(Mesh(data["vertices"], data["triangles"]), str(data["load_unit"]),
                            bool(data["hidden"]), name))
    return models


class Project:
    def __init__(self):
        self.version = 1
        self.unit = "centimeter"
        self.models = []
        self.selection = []
        self.history = []
        self._snapshots = {}
        self._undo = []
        self._redo = []
        self.scripts = {}

    @classmethod
    def new(cls):
        return cls()

    @classmethod
    def open(cls, path):
        data = json.loads(Path(path).read_text())
        project = cls()
        project.version = data["version"]
        project.unit = data["unit"]
        project.history = data["history"]
        project._snapshots = data["snapshots"]
        project.models = _decode_models(data["current"])
        project.selection = [project.models[i] for i in data["selection"]]
        project.scripts = data.get("scripts", {})
        return project

    def add_script(self, name, source):
        self.scripts[name] = source

    def run_script(self, name):
        exec(compile(self.scripts[name], name, "exec"), {"project": self})

    def export_script(self, name, path):
        Path(path).write_text(self.scripts[name])

    def select(self, models):
        self.selection = [m for m in self.models if any(m is x for x in models)]

    def select_all(self):
        self.selection = list(self.models)

    def invert_selection(self):
        self.selection = [m for m in self.models if not any(m is x for x in self.selection)]

    def can_undo(self):
        return bool(self._undo)

    def _selection_center(self):
        pts = np.vstack([m.mesh.vertices for m in self.selection])
        return (pts.max(axis=0) + pts.min(axis=0)) / 2

    def _snapshot(self):
        return {
            "pairs": [(m, m.mesh) for m in self.models],
            "selection": list(self.selection),
        }

    def _restore(self, snap):
        self.models = [m for m, _ in snap["pairs"]]
        for model, mesh in snap["pairs"]:
            model.mesh = mesh
        self.selection = list(snap["selection"])

    def _commit(self, before):
        self._undo.append((before, self._snapshot()))
        self._redo.clear()

    def _transform(self, change):
        if not self.selection:
            raise ValueError("nothing selected to transform")
        center = self._selection_center()
        before = self._snapshot()
        for model in self.selection:
            model.mesh = Mesh(change(model.mesh.vertices, center), model.mesh.triangles)
        self._commit(before)

    def boolean(self, operation, keep_originals=False):
        if len(self.selection) < 2:
            raise ValueError("a boolean needs at least two selected models")
        meshes = [m.mesh for m in self.selection]
        if operation == "union":
            result = reduce(lambda a, b: a + b, meshes)
        elif operation == "intersection":
            result = reduce(lambda a, b: a & b, meshes)
        elif operation == "difference":
            result = meshes[0]
            for other in meshes[1:]:
                result = result - other
        else:
            raise ValueError(f"unknown boolean: {operation}")
        before = self._snapshot()
        new = Model(result, load_unit=self.unit)
        if not keep_originals:
            chosen = self.selection
            self.models = [m for m in self.models if not any(m is c for c in chosen)]
        self.models.append(new)
        self.selection = [new]
        self._commit(before)
        return new

    def translate(self, x=0.0, y=0.0, z=0.0):
        offset = np.array([x, y, z], dtype=float)
        self._transform(lambda v, c: v + offset)

    def rotate(self, axis="z", degrees=0.0):
        unit = {"x": [1, 0, 0], "y": [0, 1, 0], "z": [0, 0, 1]}[axis]
        k = np.array(unit, dtype=float)
        theta = np.radians(degrees)
        K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
        R = np.eye(3) + np.sin(theta) * K + (1 - np.cos(theta)) * (K @ K)
        self._transform(lambda v, c: (v - c) @ R.T + c)

    def scale(self, factor=None, x=None, y=None, z=None):
        if factor is not None:
            f = np.array([factor, factor, factor], dtype=float)
        else:
            f = np.array([x if x is not None else 1.0,
                          y if y is not None else 1.0,
                          z if z is not None else 1.0], dtype=float)
        self._transform(lambda v, c: (v - c) * f + c)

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
                        new = Model(Mesh(model.mesh.vertices + offset, model.mesh.triangles),
                                    load_unit=model.load_unit)
                        copies.append(new)
        self.models.extend(copies)
        self.selection = originals + copies
        self._commit(before)

    def is_watertight(self, model):
        tris = model.mesh.triangles
        edges = np.sort(np.vstack([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1)
        _, counts = np.unique(edges, axis=0, return_counts=True)
        return bool(np.all(counts == 2))

    def polygon_count(self, model):
        return len(model.mesh.triangles)

    def project_polygon_count(self):
        return sum(self.polygon_count(m) for m in self.models)

    def touches_or_overlaps(self, a, b, tolerance=1e-6):
        pa = a.mesh.vertices
        pb = b.mesh.vertices
        separated = np.maximum(pb.min(axis=0) - pa.max(axis=0), pa.min(axis=0) - pb.max(axis=0))
        return bool(np.all(separated <= tolerance))

    def overlaps(self, a, b, tolerance=1e-6):
        shared = (a.mesh & b.mesh)
        if len(shared.triangles) == 0:
            return False
        tris = shared.vertices[shared.triangles]
        volume = float(np.einsum("ij,ij->i", tris[:, 0], np.cross(tris[:, 1], tris[:, 2])).sum() / 6.0)
        return abs(volume) > tolerance

    def undo(self):
        if not self._undo:
            return
        before, after = self._undo.pop()
        self._restore(before)
        self._redo.append((before, after))

    def redo(self):
        if not self._redo:
            return
        before, after = self._redo.pop()
        self._restore(after)
        self._undo.append((before, after))

    def can_operate(self):
        return len(self.selection) > 0

    def hide(self, model):
        model.hidden = True

    def show(self, model):
        model.hidden = False

    def version_geometry(self, version):
        encoded = self._snapshots.get(str(version))
        return None if encoded is None else _decode_models(encoded)

    def _plan_save(self, keep_previous_geometry, note=""):
        version = self.version + 1
        history = [dict(entry) for entry in self.history]
        snapshots = dict(self._snapshots)
        if not keep_previous_geometry:
            for entry in history:
                entry["geometry_kept"] = False
                snapshots.pop(str(entry["version"]), None)
        current = _encode_models(self.models)
        history.append({"version": version, "note": note, "date": date.today().isoformat(),
                        "geometry_kept": True})
        snapshots[str(version)] = current
        selection = [i for i, m in enumerate(self.models) if any(m is x for x in self.selection)]
        data = {"version": version, "unit": self.unit, "history": history,
                "snapshots": snapshots, "current": current, "selection": selection,
                "scripts": self.scripts}
        return version, history, snapshots, data

    def projected_save_size(self, keep_previous_geometry=True, note=""):
        *_, data = self._plan_save(keep_previous_geometry, note)
        return len(json.dumps(data).encode("utf-8"))

    def save(self, path, note="", keep_previous_geometry=True):
        version, history, snapshots, data = self._plan_save(keep_previous_geometry, note)
        Path(path).write_text(json.dumps(data))
        self.version = version
        self.history = history
        self._snapshots = snapshots

    def set_unit(self, unit):
        if unit not in UNIT_TO_CM:
            raise ValueError(f"unknown unit: {unit}")
        factor = UNIT_TO_CM[self.unit] / UNIT_TO_CM[unit]
        for model in self.models:
            model.mesh = model.mesh.scale(factor)
        self.unit = unit

    def set_load_unit(self, model, unit):
        if unit not in UNIT_TO_CM:
            raise ValueError(f"unknown unit: {unit}")
        factor = UNIT_TO_CM[unit] / UNIT_TO_CM[model.load_unit]
        model.mesh = model.mesh.scale(factor)
        model.load_unit = unit

    def load_stl(self, path, unit):
        mesh = import_stl(path)
        factor = UNIT_TO_CM[unit] / UNIT_TO_CM[self.unit]
        model = Model(mesh.scale(factor), load_unit=unit, name=Path(path).stem)
        self.models.append(model)
        return model

    def _write_stl(self, models, path, binary):
        vertices, triangles, offset = [], [], 0
        for model in models:
            vertices.append(model.mesh.vertices)
            triangles.append(model.mesh.triangles + offset)
            offset += len(model.mesh.vertices)
        combined = Mesh(np.vstack(vertices), np.vstack(triangles))
        export_stl(combined, path, ascii=not binary)

    def add_shape(self, kind, **sizes):
        builders = {
            "box": lambda size=(1, 1, 1): shapes.box(size),
            "cylinder": lambda diameter=1, height=1: shapes.cylinder(diameter, height),
            "cone": lambda diameter=1, height=1: shapes.cone(diameter, height),
            "sphere": lambda diameter=1: shapes.sphere(diameter),
            "pyramid": lambda sides=4, base=1, height=1: shapes.pyramid(sides, base, height),
            "teapot": lambda size=1: shapes.teapot(size),
        }
        if kind not in builders:
            raise ValueError(f"unknown shape: {kind}")
        vertices, triangles = builders[kind](**sizes)
        label = kind.capitalize()
        number = sum(1 for m in self.models if m.name.startswith(label + " ")) + 1
        before = self._snapshot()
        model = Model(Mesh(vertices, triangles), load_unit=self.unit, name=f"{label} {number}")
        self.models.append(model)
        self.selection = [model]
        self._commit(before)
        return model

    def export_stl(self, path, binary=True):
        if not self.selection:
            raise ValueError("nothing selected to export")
        self._write_stl(self.selection, path, binary)

    def export_selection_separately(self, folder, binary=True):
        if not self.selection:
            raise ValueError("nothing selected to export")
        paths = []
        for index, model in enumerate(self.selection, start=1):
            path = Path(folder) / f"model-{index}.stl"
            self._write_stl([model], path, binary)
            paths.append(path)
        return paths
