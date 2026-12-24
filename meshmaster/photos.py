"""Photos on planes: a picture shown on a Plane, to model against (no Qt).

The middle of the photo is the plane's origin, so moving, turning or scaling the plane does the same to the photo.
A Photo is never changed in place; a new one takes its place, which is what lets undo keep the old one."""
import functools
import io
from dataclasses import dataclass, replace

import numpy as np

LONGEST_SIDE = 2048  # pixels; a larger picture is made smaller, so a phone photo does not swell the project file
FORMATS = ("JPEG", "PNG", "BMP", "GIF", "TIFF", "WEBP")
SUFFIXES = (".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tif", ".tiff", ".webp")

VIEWS = {  # name: (the direction the photo faces, the way up in it), as the 3D view shows each standard view
    "front": ((0, -1, 0), (0, 0, 1)),
    "back": ((0, 1, 0), (0, 0, 1)),
    "left": ((-1, 0, 0), (0, 0, 1)),
    "right": ((1, 0, 0), (0, 0, 1)),
    "top": ((0, 0, 1), (0, 1, 0)),
    "bottom": ((0, 0, -1), (0, 1, 0)),
}


@dataclass(frozen=True, eq=False)
class Photo:
    data: bytes  # the picture, as a JPEG or PNG file
    pixels: tuple  # its width and height in pixels
    across: tuple  # the direction (length 1) that runs from the photo's left to its right
    up: tuple  # the direction (length 1) from its bottom to its top
    width: float  # in the project's unit
    opacity: float = 1.0
    stretch: float = 1.0  # how much taller it is than the picture's own proportions make it; 1 for not at all

    @property
    def height(self):
        return self.width * self.pixels[1] / self.pixels[0] * self.stretch

    @property
    def facing(self):
        """The direction the photo is read from: seen from the other side it is mirrored."""
        return np.cross(self.across, self.up)

    @property
    def turn(self):
        """Degrees the photo is turned from upright, counterclockwise as seen from the side it faces."""
        across, up = upright(self.facing)
        return float(np.degrees(np.arctan2(np.dot(self.across, up), np.dot(self.across, across))))

    def corners(self, middle):
        """Its corners when its middle is at `middle`: bottom left, bottom right, top right, top left."""
        half_across = np.asarray(self.across) * self.width / 2
        half_up = np.asarray(self.up) * self.height / 2
        middle = np.asarray(middle, dtype=float)
        return np.array([middle - half_across - half_up, middle + half_across - half_up,
                         middle + half_across + half_up, middle - half_across + half_up])

    def sized(self, width=None, height=None):
        """The photo at another size. With one of the two the other follows, so it keeps its proportions; with both
        it is stretched to them. Raises ValueError for a size that is not more than zero."""
        for size in (width, height):
            if size is not None and (not np.isfinite(size) or size <= 0):
                raise ValueError("A photo's size must be more than zero.")
        if width is None:
            width = self.width * height / self.height
        photo = replace(self, width=float(width))
        return photo if height is None else replace(photo, stretch=photo.stretch * float(height) / photo.height)

    def turned_to(self, degrees):
        """The photo turned to `degrees` from upright (see turn)."""
        across, up = upright(self.facing)
        angle = np.radians(degrees)
        return replace(self, across=tuple(np.cos(angle) * across + np.sin(angle) * up),
                       up=tuple(np.cos(angle) * up - np.sin(angle) * across))

    def moved(self, matrix):
        """The photo after a 4 x 4 matrix that keeps shapes (a move, a turn, a mirror, one scale for all axes)."""
        across, up = (matrix[:3, :3] @ np.asarray(v) for v in (self.across, self.up))
        size = float(np.linalg.norm(across))
        return replace(self, across=tuple(across / size), up=tuple(up / np.linalg.norm(up)), width=self.width * size)

    def image(self):
        """The picture as an array (rows from the top, columns, 3 colors or 4 with transparency), 0 to 255."""
        return _decoded(self.data)


@functools.lru_cache(maxsize=8)
def _decoded(data):
    from PIL import Image

    with Image.open(io.BytesIO(data), formats=("JPEG", "PNG")) as image:
        return np.asarray(image.convert("RGBA" if image.mode == "RGBA" else "RGB"))


def upright(facing):
    """(across, up) of a photo that faces `facing` and stands upright: up is as near +Z as it can be, or +Y when
    the photo faces straight up or down."""
    facing = np.asarray(facing, dtype=float)
    facing = facing / np.linalg.norm(facing)
    up = np.array([0.0, 1.0, 0.0]) if abs(facing[2]) > 1 - 1e-9 else np.array([0.0, 0.0, 1.0])
    up = up - (up @ facing) * facing
    up = up / np.linalg.norm(up)
    return np.cross(up, facing), up


def read(path, longest=LONGEST_SIDE):
    """(data, pixels) of the picture in a file: turned the way it was taken, made smaller when it is very large,
    and written afresh, so the place and time a phone stores in its photos are not kept. longest: the most pixels along its longer side.

    Raises ValueError when the file is not a picture that can be read."""
    from PIL import Image, ImageOps  # comes with pyvista (through matplotlib); loaded only when a photo is used

    with open(path, "rb") as stream:  # a missing file is an OSError that says so
        content = stream.read()
    try:
        with Image.open(io.BytesIO(content), formats=FORMATS) as opened:
            image = ImageOps.exif_transpose(opened)
            see_through = image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info
            image = image.convert("RGBA" if see_through else "RGB")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        raise ValueError("That file is not a picture MeshMaster can read. Use a JPEG or PNG file. (iPhone HEIC "
                         "photos need to be saved as JPEG first.)") from error
    image.thumbnail((longest, longest))
    image.info.clear()
    written = io.BytesIO()
    if see_through:
        image.save(written, "PNG")
    else:
        image.save(written, "JPEG", quality=90)
    return written.getvalue(), image.size
