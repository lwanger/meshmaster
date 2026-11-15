"""Find out why the Windows taskbar shows a generic icon for MeshMaster.

Run from the project folder:   uv run python tools/diagnose_taskbar_icon.py
It opens three small windows, one after another. Close each one to go on to the next, and note which icon
the TASKBAR shows for each (not the window's own title bar):

  1. "Same id"  - the taskbar id MeshMaster uses, exactly as the app sets it.
  2. "New id"   - a taskbar id Windows has never seen, so nothing it remembers can get in the way.
  3. "No id"    - no taskbar id at all; Windows should group it under Python and show Python's icon.

It also prints whether Windows really received the window's icon. Copy everything it prints into the chat.
"""
import ctypes
import sys
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QLabel

from meshmaster import icon

WM_GETICON, ICON_SMALL, ICON_BIG = 0x007F, 0, 1


def set_id(app_id):
    if sys.platform == "win32" and app_id:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)


def read_id():
    if sys.platform != "win32":
        return "(not Windows)"
    shell32 = ctypes.windll.shell32
    pointer = ctypes.c_wchar_p()
    result = shell32.GetCurrentProcessExplicitAppUserModelID(ctypes.byref(pointer))
    return pointer.value if result == 0 else "(none set)"


def report(window, label):
    if sys.platform != "win32":
        print(f"[{label}] not on Windows: nothing to check")
        return
    send = ctypes.windll.user32.SendMessageW
    send.restype = ctypes.c_void_p
    hwnd = int(window.winId())
    big = send(hwnd, WM_GETICON, ICON_BIG, 0)
    small = send(hwnd, WM_GETICON, ICON_SMALL, 0)
    print(f"[{label}] taskbar id now: {read_id()}")
    print(f"[{label}] Windows has the window's big icon: {'yes' if big else 'NO'}; small icon: {'yes' if small else 'NO'}")


def main():
    choice = sys.argv[1] if len(sys.argv) > 1 else "all"
    steps = {"1": ("Same id", icon.APP_ID), "2": ("New id", f"MeshMaster.IconTest.{int(time.time())}"),
             "3": ("No id", None)}
    if choice == "all":
        # Each step needs a fresh process: a process keeps the first id it sets.
        import subprocess
        for key in ("1", "2", "3"):
            print(f"--- window {key}: {steps[key][0]} --- look at the taskbar, then close the window")
            subprocess.run([sys.executable, __file__, key], check=False)
        print("--- done: tell Claude which taskbar icon each window had, and paste the lines above")
        return
    label, app_id = steps[choice]
    set_id(app_id)
    app = QApplication(sys.argv)
    app.setWindowIcon(icon.app_icon())
    print(f"[{label}] Qt icon sizes: {[s.width() for s in icon.app_icon().availableSizes()]}")
    window = QLabel(f"  {label}: look at this window's icon on the TASKBAR, then close me.  ")
    window.setWindowTitle(f"Icon test - {label}")
    window.setWindowIcon(icon.app_icon())
    window.resize(460, 90)
    window.show()
    QTimer.singleShot(500, lambda: report(window, label))
    if "--no-wait" in sys.argv:
        QTimer.singleShot(800, app.quit)
    app.exec()


if __name__ == "__main__":
    main()
