"""What is selected: models, planes, faces and vertices, in one place.

Three verbs change it: replace, toggle and clear. replace and clear can be limited to some kinds, which is
how a Shift-click on a face replaces the selected faces but keeps the selected planes. Everything else in
the app (Select all, a click in the 3D view, a row in the list) is built from these three.

Models and planes are always listed in project order; a Boolean takes the first selected model as its base.
Faces and vertices are listed in the order they were picked. Items are compared by identity: two models
with equal geometry are still two models."""

KINDS = ("model", "plane", "face", "vertex", "edge")


class Face:
    """A flat face of a model: the model and the sorted indices of its triangles.
    It unpacks as (model, triangles), as the rest of the app has always read a face."""

    __slots__ = ("model", "triangles")

    def __init__(self, model, triangles):
        self.model = model
        self.triangles = tuple(int(t) for t in triangles)

    def _key(self):
        return (id(self.model), self.triangles[0])  # a flat face is named by its first triangle

    def __eq__(self, other):
        return isinstance(other, Face) and self._key() == other._key()

    def __hash__(self):
        return hash(self._key())

    def __iter__(self):
        return iter((self.model, self.triangles))

    def __getitem__(self, index):
        return (self.model, self.triangles)[index]

    def __len__(self):
        return 2

    def __repr__(self):
        return f"Face({getattr(self.model, 'name', self.model)!r}, {self.triangles})"


class Vertex:
    """A corner of a model: the model and the index of one of its vertices."""

    __slots__ = ("model", "index")

    def __init__(self, model, index):
        self.model = model
        self.index = int(index)

    def _key(self):
        return (id(self.model), self.index)

    def __eq__(self, other):
        return isinstance(other, Vertex) and self._key() == other._key()

    def __hash__(self):
        return hash(self._key())

    def __iter__(self):
        return iter((self.model, self.index))

    def __repr__(self):
        return f"Vertex({getattr(self.model, 'name', self.model)!r}, {self.index})"


class Edge:
    """An edge of a model's solid (see solids.py): the model, the edge's index among the solid's edges, and the
    mesh the solid belonged to when it was picked. If the model's mesh has changed since, the edge is gone."""

    __slots__ = ("model", "index", "mesh")

    def __init__(self, model, index, mesh):
        self.model = model
        self.index = int(index)
        self.mesh = mesh

    def _key(self):
        return (id(self.model), self.index, id(self.mesh))

    def __eq__(self, other):
        return isinstance(other, Edge) and self._key() == other._key()

    def __hash__(self):
        return hash(self._key())

    def is_current(self):
        return self.model.mesh is self.mesh

    def __repr__(self):
        return f"Edge({getattr(self.model, 'name', self.model)!r}, {self.index})"


class Selection:
    """The selection of one project. `owner` is the project: its `models` and `planes` give the order, and
    anything no longer in them drops out. `on_change` is called once after each change that changes something."""

    def __init__(self, owner, on_change=None):
        self._owner = owner
        self._models = []
        self._planes = []
        self._faces = []
        self._vertices = []
        self._edges = []
        self.on_change = on_change

    # --- reading

    @property
    def models(self):
        present = self._owner.models
        return [m for m in present if any(m is x for x in self._models)]

    @property
    def planes(self):
        present = self._owner.planes
        return [p for p in present if any(p is x for x in self._planes)]

    @property
    def faces(self):
        return [f for f in self._faces if self._has_model(f.model)]

    @property
    def vertices(self):
        return [v for v in self._vertices if self._has_model(v.model)]

    @property
    def edges(self):
        return [e for e in self._edges if self._has_model(e.model) and e.is_current()]

    def items(self):
        return [*self.models, *self.planes, *self.faces, *self.vertices, *self.edges]

    def items_of(self, kind):
        return {"model": self.models, "plane": self.planes, "face": self.faces, "vertex": self.vertices,
                "edge": self.edges}[kind]

    def is_empty(self):
        return not self.items()

    def contains(self, item):
        return any(_same(item, x) for x in self._list_for(item))

    # --- the three verbs

    def replace(self, items, kinds=None):
        """Make the selection exactly `items`. With `kinds`, only items of those kinds are replaced; the
        selected items of other kinds stay."""
        kinds = set(KINDS if kinds is None else kinds)
        with self._reporting():
            for kind in kinds:
                self._set(kind, [])
            for item in items:
                kind = kind_of(item)
                if kind not in kinds:
                    raise ValueError(f"a {kind} cannot be placed in a replace limited to {sorted(kinds)}")
                target = self._list_for(item)
                if not any(_same(item, x) for x in target):
                    target.append(item)

    def toggle(self, item):
        """Add the item, or take it away if it is already selected."""
        with self._reporting():
            target = self._list_for(item)
            if any(_same(item, x) for x in target):
                target[:] = [x for x in target if not _same(item, x)]
            else:
                target.append(item)

    def clear(self, kinds=None):
        with self._reporting():
            for kind in (KINDS if kinds is None else kinds):
                self._set(kind, [])

    # --- the old attribute names on Project read and write through these

    def set_kind(self, kind, items):
        """Set the items of one kind, keeping the others. Faces may be given as (model, triangles) pairs."""
        if kind == "face":
            items = [f if isinstance(f, Face) else Face(*f) for f in items]
        elif kind == "vertex":
            items = [v if isinstance(v, Vertex) else Vertex(*v) for v in items]
        with self._reporting():
            self._set(kind, [])
            target = self._lists()[kind]
            for item in items:
                if not any(_same(item, x) for x in target):
                    target.append(item)

    # --- inside

    def _has_model(self, model):
        return any(model is m for m in self._owner.models)

    def _set(self, kind, items):
        self._lists()[kind][:] = items

    def _lists(self):
        return {"model": self._models, "plane": self._planes, "face": self._faces, "vertex": self._vertices,
                "edge": self._edges}

    def _list_for(self, item):
        return self._lists()[kind_of(item)]

    def _signature(self):
        return ([id(m) for m in self.models], [id(p) for p in self.planes],
                [f._key() for f in self.faces], [v._key() for v in self.vertices], [e._key() for e in self.edges])

    def _reporting(self):
        return _Report(self)


class _Report:
    """Calls on_change once at the end of a change, and only if the selection really changed."""

    def __init__(self, selection):
        self.selection = selection

    def __enter__(self):
        self.before = self.selection._signature()

    def __exit__(self, kind, value, trace):
        if kind is None and self.selection.on_change is not None and self.selection._signature() != self.before:
            self.selection.on_change()


def kind_of(item):
    if isinstance(item, Face):
        return "face"
    if isinstance(item, Vertex):
        return "vertex"
    if isinstance(item, Edge):
        return "edge"
    from meshmaster.project import Plane  # here, not at the top: project imports this module

    return "plane" if isinstance(item, Plane) else "model"


def _same(a, b):
    if isinstance(a, (Face, Vertex, Edge)):
        return a == b
    return a is b
