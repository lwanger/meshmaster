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


TASKBAR_RETRY_MS = 1500  # when to hand Windows the icon again, once the 3D view has finished starting
_windows_icons = []  # icon handles given to Windows; kept for the life of the process, as Windows uses them


def give_window_our_icon(hwnd):
    """On Windows, make sure the taskbar shows our icon for the window `hwnd`.

    Qt gives the window our icon, but leaves its window class with Windows' generic one. When the taskbar
    asks a new window for its icon and the window is too busy to answer (the 3D view keeps it busy while the
    app starts), Windows uses the class icon instead, and keeps it. So the class gets our icon too, and the
    window is handed it again, which makes the taskbar look again."""
    if sys.platform != "win32":
        return
    try:
        _hand_windows_our_icon(hwnd)
    except (AttributeError, OSError):  # keep the generic icon rather than crash
        pass


def _hand_windows_our_icon(hwnd):
    import ctypes

    user32 = ctypes.windll.user32
    user32.LoadImageW.restype = ctypes.c_void_p
    user32.LoadImageW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_uint]
    user32.SetClassLongPtrW.restype = ctypes.c_size_t
    user32.SetClassLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_size_t]
    user32.SendMessageW.restype = ctypes.c_size_t
    user32.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_size_t]
    image_icon, load_from_file = 1, 0x10
    wm_seticon, icon_small, icon_big = 0x0080, 0, 1
    gclp_hicon, gclp_hiconsm = -14, -34
    sizes = {icon_big: (user32.GetSystemMetrics(11), user32.GetSystemMetrics(12)),  # SM_CXICON, SM_CYICON
             icon_small: (user32.GetSystemMetrics(49), user32.GetSystemMetrics(50))}  # SM_CXSMICON, SM_CYSMICON
    for which, slot in ((icon_big, gclp_hicon), (icon_small, gclp_hiconsm)):
        width, height = sizes[which]
        # A fresh handle each time: a window handed the icon it already has does not make the taskbar look again.
        handle = user32.LoadImageW(None, str(ICO_PATH), image_icon, width, height, load_from_file)
        if not handle:
            raise OSError(f"could not load {ICO_PATH}")
        _windows_icons.append(handle)
        user32.SetClassLongPtrW(hwnd, slot, handle)
        user32.SendMessageW(hwnd, wm_seticon, which, handle)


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
