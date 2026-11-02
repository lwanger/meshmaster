import json
from datetime import date
from pathlib import Path


class Project:
    def __init__(self):
        self.version = 1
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
