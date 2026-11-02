class Project:
    def __init__(self):
        self.version = 1
        self.models = []

    @classmethod
    def new(cls):
        return cls()
