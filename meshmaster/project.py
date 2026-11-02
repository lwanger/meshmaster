import json
from datetime import date
from pathlib import Path

import numpy as np
from smlibpy import Mesh, export_stl, import_stl

UNIT_TO_CM = {"centimeter": 1.0, "millimeter": 0.1, "inch": 2.54}


class Model:
    def __init__(self, mesh):
        self.mesh = mesh

    @property
    def triangles(self):
        return self.mesh.vertices[self.mesh.triangles]


class Project:
    def __init__(self):
        self.version = 1
        self.unit = "centimeter"
        self.models = []
        self.history = []

    @classmethod
    def new(cls):
        return cls()

    @classmethod
    def open(cls, path):
        data = json.loads(Path(path).read_text())
        project = cls()
        project.version = data["version"]
        project.history = data["history"]
        return project

    def save(self, path, note=""):
        self.version += 1
        self.history.append({"version": self.version, "note": note, "date": date.today().isoformat()})
        Path(path).write_text(json.dumps({"version": self.version, "history": self.history}))

    def load_stl(self, path, unit):
        mesh = import_stl(path)
        factor = UNIT_TO_CM[unit] / UNIT_TO_CM[self.unit]
        model = Model(mesh.scale(factor))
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
