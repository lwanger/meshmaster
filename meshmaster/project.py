import base64
import io
import json
from datetime import date
from pathlib import Path

import numpy as np
from smlibpy import Mesh, export_stl, import_stl

UNIT_TO_CM = {"centimeter": 1.0, "millimeter": 0.1, "inch": 2.54}


class Model:
    def __init__(self, mesh, load_unit="centimeter"):
        self.mesh = mesh
        self.load_unit = load_unit

    @property
    def triangles(self):
        return self.mesh.vertices[self.mesh.triangles]


def _encode_models(models):
    encoded = []
    for model in models:
        buf = io.BytesIO()
        np.savez(buf, vertices=model.mesh.vertices, triangles=model.mesh.triangles,
                 load_unit=np.array(model.load_unit))
        encoded.append(base64.b64encode(buf.getvalue()).decode("ascii"))
    return encoded


def _decode_models(encoded):
    models = []
    for text in encoded:
        data = np.load(io.BytesIO(base64.b64decode(text)))
        models.append(Model(Mesh(data["vertices"], data["triangles"]), str(data["load_unit"])))
    return models


class Project:
    def __init__(self):
        self.version = 1
        self.unit = "centimeter"
        self.models = []
        self.history = []
        self._snapshots = {}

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
        return project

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
        data = {"version": version, "unit": self.unit, "history": history,
                "snapshots": snapshots, "current": current}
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

    def export_stl(self, path, binary=True):
        if not self.models:
            raise ValueError("nothing to export")
        vertices, triangles, offset = [], [], 0
        for model in self.models:
            vertices.append(model.mesh.vertices)
            triangles.append(model.mesh.triangles + offset)
            offset += len(model.mesh.vertices)
        combined = Mesh(np.vstack(vertices), np.vstack(triangles))
        export_stl(combined, path, ascii=not binary)
