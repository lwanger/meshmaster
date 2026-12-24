"""The things a project holds: models, planes and groups, and the units a model can be in."""
from dataclasses import dataclass

import numpy as np

UNIT_TO_CM = {"centimeter": 1.0, "millimeter": 0.1, "inch": 2.54}


class Model:
    def __init__(self, mesh, load_unit="centimeter", hidden=False, name="Model", wireframe=False, color=None,
                 opacity=1.0):
        self.mesh = mesh
        self.load_unit = load_unit
        self.hidden = hidden
        self.name = name
        self.wireframe = wireframe  # shown as a wireframe in the viewport rather than shaded
        # The model's own display color, (red, green, blue) each 0 to 255, or None for the theme's model color.
        # 3MF and GLB exports carry it.
        self.color = color
        self.opacity = opacity  # 1.0 is solid, 0.0 invisible; drawn with simple alpha blending; only GLB exports carry it

    @property
    def color(self):
        """The model's own display color, (red, green, blue) each 0 to 255, or None for the usual model color."""
        return self._color

    @color.setter
    def color(self, value):
        from meshmaster import colors  # here: colors is small, but model must load on its own

        if value is None or (isinstance(value, str) and value.strip().lower() == "default"):
            self._color = None
        else:
            self._color = colors.parse(value)

    @property
    def opacity(self):
        return self._opacity

    @opacity.setter
    def opacity(self, value):
        from meshmaster import colors

        self._opacity = colors.opacity(value)

    @property
    def look(self):
        """The display settings a copy of this model, or a piece of it, keeps: pass as Model(..., **look)."""
        return {"hidden": self.hidden, "wireframe": self.wireframe, "color": self.color, "opacity": self.opacity}

    @property
    def triangles(self):
        return self.mesh.vertices[self.mesh.triangles]

    @property
    def visible(self):
        return not self.hidden

    @property
    def bounds(self):
        """The corners of the box around the model: (lowest x, y, z), (highest x, y, z)."""
        v = self.mesh.vertices
        return v.min(axis=0), v.max(axis=0)

    @property
    def size(self):
        """Width, depth and height (x, y, z extents) of the box around the model."""
        low, high = self.bounds
        return high - low

    @property
    def center(self):
        low, high = self.bounds
        return (low + high) / 2

    @property
    def volume(self):
        return self.mesh.volume

    @property
    def triangle_count(self):
        return len(self.mesh.triangles)

    def __repr__(self):
        return f"<Model {self.name!r}>"

    def __str__(self):
        return self.name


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
        # Section view: "off", or the side of the plane that is hidden in the 3D view, "front" (the side the
        # normal points to) or "back". Display state only; nothing is cut.
        self.section = "off"
        # A photos.Photo shown on the plane, its middle at the origin, or None. A locked one is not picked by a
        # click in the 3D view, and stays where it is when what is selected with it is moved.
        self.photo = None
        self.locked = False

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

    def __repr__(self):
        return f"<Plane {self.name!r}>"

    def __str__(self):
        return self.name

    @property
    def extent_points(self):
        """The points that say how much room the plane takes: its photo's corners, or just its origin."""
        return self.origin[None, :] if self.photo is None else self.photo.corners(self.origin)

    def copy(self, name, hidden=None):
        copy = Plane.at(self.origin.copy(), self.normal.copy(), name, self.hidden if hidden is None else hidden)
        copy.photo = self.photo
        return copy


class Group:
    def __init__(self, name, members=None):
        self.name = name
        self.members = list(members or [])

    @property
    def bounds(self):
        low = np.min([m.bounds[0] for m in self.members], axis=0)
        high = np.max([m.bounds[1] for m in self.members], axis=0)
        return low, high

    @property
    def size(self):
        low, high = self.bounds
        return high - low

    @property
    def center(self):
        low, high = self.bounds
        return (low + high) / 2

    def __repr__(self):
        n = len(self.members)
        return f"<Group {self.name!r} of {n} model{'' if n == 1 else 's'}>"

    def __str__(self):
        return self.name


@dataclass(frozen=True)
class SavedView:
    """A named camera: everything needed to bring the 3D view back exactly as it was."""
    name: str
    position: tuple
    focal_point: tuple
    view_up: tuple
    parallel: bool = False
    parallel_scale: float = 1.0
    view_angle: float = 30.0

    def renamed(self, name):
        return SavedView(name, self.position, self.focal_point, self.view_up, self.parallel,
                         self.parallel_scale, self.view_angle)
