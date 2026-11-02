import json
from pathlib import Path


class Project:
    def __init__(self):
        self.version = 1
        self.models = []

    @classmethod
    def new(cls):
        return cls()

    def save(self, path):
        self.version += 1
        Path(path).write_text(json.dumps({"version": self.version}))
