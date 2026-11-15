"""The app icon: a letter M built from eight triangles in shades of orange, on a dark rounded tile.

It is drawn in code on a 96 x 96 grid, so it is sharp at every size and there is no artwork to keep in step.
`meshmaster.ico` beside this file is the same drawing saved for the Windows shortcut; write_ico() makes it again."""
import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF

GRID = 96
TILE_COLOR = "#2b3340"
# Each facet is three corners on the grid and its color. Lighter facets face the light, as on a real mesh.
FACETS = (
    (((18, 74), (18, 22), (32, 74)), "#f0a040"),  # left leg
    (((18, 22), (32, 22), (32, 74)), "#f8c47f"),
    (((32, 22), (48, 46), (32, 46)), "#f5b467"),  # left diagonal
    (((32, 46), (48, 46), (48, 70)), "#e39233"),
    (((48, 46), (64, 22), (64, 46)), "#d98d2b"),  # right diagonal
    (((48, 46), (64, 46), (48, 70)), "#c97a1c"),
    (((64, 22), (78, 22), (64, 74)), "#f0a040"),  # right leg
    (((78, 22), (78, 74), (64, 74)), "#c97a1c"),
)
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)
ICO_SIZES = (16, 24, 32, 48, 64, 256)
ICO_PATH = Path(__file__).with_name("meshmaster.ico")
APP_ID = "MeshMaster.MeshMaster"
_claimed = False


def _set_app_id(app_id):
    import ctypes

    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)


def claim_taskbar_entry():
    """On Windows, give this process its own taskbar entry. Without it Windows groups the window under
    python.exe and shows Python's icon instead of ours. It must run before the first window is shown; it
    runs once, however the app was started (main(), an IDE, a script that builds the window itself)."""
    global _claimed
    if _claimed or sys.platform != "win32":
        return
    _claimed = True
    try:
        _set_app_id(APP_ID)
    except (AttributeError, OSError):  # an unusual Windows without the call: keep Python's icon, do not crash
        pass


def icon_pixmap(size):
    """The icon as a square picture `size` pixels across, with clear corners."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(size / GRID, size / GRID)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(TILE_COLOR))
    painter.drawRoundedRect(QRectF(4, 4, 88, 88), 18, 18)
    for corners, color in FACETS:
        painter.setBrush(QColor(color))
        painter.setPen(QPen(QColor(color), 0.5))  # a hairline in the facet's own color closes the seams
        painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in corners]))
    painter.end()
    return pixmap


def app_icon():
    """The icon at every size a title bar, taskbar or About box asks for."""
    icon = QIcon()
    for size in ICON_SIZES:
        icon.addPixmap(icon_pixmap(size))
    return icon


def _png(size):
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    icon_pixmap(size).save(buffer, "PNG")
    buffer.close()
    return bytes(data)


def ico_bytes():
    """The icon as a Windows .ico file: a small directory, then one PNG per size."""
    images = [_png(size) for size in ICO_SIZES]
    offset = 6 + 16 * len(images)
    directory = b""
    for size, image in zip(ICO_SIZES, images):
        side = size % 256  # the format stores 256 as 0
        directory += struct.pack("<BBBBHHII", side, side, 0, 0, 1, 32, len(image), offset)
        offset += len(image)
    return struct.pack("<HHH", 0, 1, len(images)) + directory + b"".join(images)


def write_ico(path=ICO_PATH):
    Path(path).write_bytes(ico_bytes())
