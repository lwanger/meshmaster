"""The app icon: a letter M built from triangles, on a dark tile."""
import os
import struct

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from meshmaster import icon
from meshmaster.app import MainWindow
from meshmaster.project import Project


@pytest.fixture(scope="module", autouse=True)
def qapp():
    return QApplication.instance() or QApplication([])


def color_at(image, x, y):
    """The pixel at a position given on the icon's own 96 x 96 drawing grid."""
    scale = image.width() / 96
    return image.pixelColor(int(x * scale), int(y * scale))


def test_the_icon_is_an_orange_m_on_a_dark_tile_with_clear_corners():
    image = icon.icon_pixmap(256).toImage()
    assert (image.width(), image.height()) == (256, 256)

    assert color_at(image, 1, 1).alpha() == 0  # outside the rounded corner
    tile = color_at(image, 48, 12)  # above the dip of the M
    assert (tile.red(), tile.green(), tile.blue()) == (0x2b, 0x33, 0x40)
    for x, y in ((24, 60), (72, 60), (40, 36), (56, 36)):  # both legs and both diagonals
        stroke = color_at(image, x, y)
        assert stroke.red() > 180 and stroke.blue() < 150, (x, y)
    gap = color_at(image, 48, 30)  # the notch between the diagonals is tile, not letter
    assert (gap.red(), gap.green(), gap.blue()) == (0x2b, 0x33, 0x40)


def test_the_letter_is_made_of_eight_triangles_in_more_than_one_shade():
    assert len(icon.FACETS) == 8
    assert all(len(points) == 3 for points, _ in icon.FACETS)
    assert len({color for _, color in icon.FACETS}) >= 4


def test_the_icon_comes_in_every_size_a_title_bar_or_taskbar_asks_for():
    sizes = {(size.width(), size.height()) for size in icon.app_icon().availableSizes()}
    assert {(16, 16), (24, 24), (32, 32), (48, 48), (256, 256)} <= sizes


def test_the_icon_is_still_a_letter_at_16_pixels():
    image = icon.icon_pixmap(16).toImage()
    orange = sum(1 for x in range(16) for y in range(16)
                 if image.pixelColor(x, y).red() > 180 and image.pixelColor(x, y).blue() < 150)
    assert 40 <= orange <= 110  # a letter's worth of the 256 pixels: neither a speck nor a filled square


def test_the_window_and_the_about_box_show_the_icon():
    window = MainWindow(Project.new())
    try:
        assert not window.windowIcon().isNull()
        about = window.build_about_dialog()
        assert not about.iconPixmap().isNull()
    finally:
        window.close()


def test_the_ico_file_holds_every_size_and_opens_as_an_image(tmp_path):
    path = tmp_path / "meshmaster.ico"
    icon.write_ico(path)

    data = path.read_bytes()
    reserved, kind, count = struct.unpack("<HHH", data[:6])
    assert (reserved, kind) == (0, 1)  # an icon file
    assert count == len(icon.ICO_SIZES)
    widths = [data[6 + 16 * i] or 256 for i in range(count)]  # a width of 0 means 256
    assert widths == list(icon.ICO_SIZES)
    assert not QImage(str(path)).isNull()


def test_the_ico_file_in_the_package_is_an_icon_with_every_size():
    packaged = icon.ICO_PATH.read_bytes()
    reserved, kind, count = struct.unpack("<HHH", packaged[:6])
    assert (reserved, kind, count) == (0, 1, len(icon.ICO_SIZES))
    assert not QImage(str(icon.ICO_PATH)).isNull()


def test_the_window_claims_its_own_taskbar_entry_however_the_app_was_started(monkeypatch):
    """main() is not the only way in (an IDE, a script that builds the window). Creating the window must
    claim the taskbar entry too, or Windows groups it under Python and shows Python's icon."""
    claimed = []
    monkeypatch.setattr(icon, "_claimed", False)
    monkeypatch.setattr(icon.sys, "platform", "win32")
    monkeypatch.setattr(icon, "_set_app_id", lambda app_id: claimed.append(app_id))

    window = MainWindow(Project.new())
    try:
        assert claimed == [icon.APP_ID]
        assert not QApplication.instance().windowIcon().isNull()
        MainWindow(Project.new()).close()  # a second window does not claim it again
        assert claimed == [icon.APP_ID]
    finally:
        window.close()


def test_claiming_the_taskbar_entry_does_nothing_off_windows(monkeypatch):
    called = []
    monkeypatch.setattr(icon, "_claimed", False)
    monkeypatch.setattr(icon.sys, "platform", "linux")
    monkeypatch.setattr(icon, "_set_app_id", lambda app_id: called.append(app_id))
    icon.claim_taskbar_entry()
    assert called == []


def test_showing_the_window_hands_windows_our_icon_now_and_again_once_started(monkeypatch):
    """The taskbar asks a new window for its icon; while the 3D view is starting up the window is too busy to
    answer, and Windows falls back to the window class's icon, which Qt leaves as the generic one. So the
    window gives Windows our icon as it is shown, and again once start-up is over."""
    from PySide6.QtTest import QTest

    given = []
    monkeypatch.setattr(icon.sys, "platform", "win32")
    monkeypatch.setattr(icon, "_hand_windows_our_icon", lambda hwnd: given.append(hwnd))
    window = MainWindow(Project.new())
    try:
        window.show()
        mine = int(window.winId())  # windows left open by other tests may hand theirs over meanwhile
        assert given.count(mine) == 1
        QTest.qWait(icon.TASKBAR_RETRY_MS + 300)
        assert given.count(mine) == 2
        window.hide()
        window.show()  # only the first showing needs it
        QTest.qWait(icon.TASKBAR_RETRY_MS + 300)
        assert given.count(mine) == 2
    finally:
        window.close()


def test_handing_windows_our_icon_does_nothing_off_windows_and_never_crashes(monkeypatch):
    called = []
    monkeypatch.setattr(icon.sys, "platform", "linux")
    monkeypatch.setattr(icon, "_hand_windows_our_icon", lambda hwnd: called.append(hwnd))
    icon.give_window_our_icon(1234)
    assert called == []

    def fails(hwnd):
        raise OSError("no such call")

    monkeypatch.setattr(icon.sys, "platform", "win32")
    monkeypatch.setattr(icon, "_hand_windows_our_icon", fails)
    icon.give_window_our_icon(1234)  # keeps the generic icon rather than crash
