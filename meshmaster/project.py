import base64
import io
import json
from datetime import date
from pathlib import Path

import numpy as np
from smlibpy import Mesh, export_stl, import_stl

from meshmaster import shapes

UNIT_TO_CM = {"centimeter": 1.0, "millimeter": 0.1, "inch": 2.54}


class Model:
    def __init__(self, mesh, load_unit="centimeter", hidden=False):
        self.mesh = mesh
        self.load_unit = load_unit
        self.hidden = hidden

    @property
    def triangles(self):
        return self.mesh.vertices[self.mesh.triangles]


def _encode_models(models):
    encoded = []
    for model in models:
        buf = io.BytesIO()
        np.savez(buf, vertices=model.mesh.vertices, triangles=model.mesh.triangles,
                 load_unit=np.array(model.load_unit), hidden=np.array(model.hidden))
        encoded.append(base64.b64encode(buf.getvalue()).decode("ascii"))
    return encoded


def _decode_models(encoded):
    models = []
    for text in encoded:
        data = np.load(io.BytesIO(base64.b64decode(text)))
        models.append(Model(Mesh(data["vertices"], data["triangles"]), str(data["load_unit"]),
                            bool(data["hidden"])))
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
        return project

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

    def _transform(self, change):
        if not self.selection:
            raise ValueError("nothing selected to transform")
        center = self._selection_center()
        group = []
        for model in self.selection:
            before = model.mesh
            vertices = change(before.vertices, center)
            after = Mesh(vertices, before.triangles)
            group.append((model, before, after))
        for model, _, after in group:
            model.mesh = after
        self._undo.append(group)
        self._redo.clear()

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

    def undo(self):
        if not self._undo:
            return
        group = self._undo.pop()
        for model, before, _ in group:
            model.mesh = before
        self._redo.append(group)

    def redo(self):
        if not self._redo:
            return
        group = self._redo.pop()
        for model, _, after in group:
            model.mesh = after
        self._undo.append(group)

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
                "snapshots": snapshots, "current": current, "selection": selection}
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
        model = Model(mesh.scale(factor), load_unit=unit)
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
        }
        if kind not in builders:
            raise ValueError(f"unknown shape: {kind}")
        vertices, triangles = builders[kind](**sizes)
        model = Model(Mesh(vertices, triangles), load_unit=self.unit)
        self.models.append(model)
        self.selection = [model]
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
