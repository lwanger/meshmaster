"""Find out why the Windows taskbar shows a generic icon for MeshMaster.

Run from the project folder:   uv run python tools/diagnose_taskbar_icon.py
It starts the real MeshMaster twice, one after the other. Close each one to go on to the next, and note which
icon the TASKBAR shows each time:

  A. "Launcher" - started the way `uv run meshmaster` starts it, through the meshmaster launcher program.
  B. "Python"   - started with `python -m meshmaster`, without the launcher.

While each one is open it lists every window the MeshMaster process has, and for each whether Windows holds
the MeshMaster icon for it or Windows' generic one. Copy everything it prints into the chat.

`uv run python tools/diagnose_taskbar_icon.py simple` runs the earlier test: three small plain windows.
"""
import ctypes
import shutil
import subprocess
import sys
import time
from pathlib import Path

WM_GETICON, ICON_SMALL, ICON_BIG, ICON_SMALL2 = 0x007F, 0, 1, 2
GCLP_HICON, GCLP_HICONSM = -14, -34
GWL_EXSTYLE, GW_OWNER = -20, 4
WS_EX_TOOLWINDOW, WS_EX_APPWINDOW = 0x80, 0x40000
IDI_APPLICATION = 32512
PROGRAMS = {"python.exe", "pythonw.exe", "meshmaster.exe"}


# ---------- the earlier test: plain windows in this process ----------

def simple(argv):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication, QLabel

    from meshmaster import icon

    steps = {"1": ("Same id", icon.APP_ID), "2": ("New id", f"MeshMaster.IconTest.{int(time.time())}"),
             "3": ("No id", None)}
    choice = argv[0] if argv else "all"
    if choice == "all":
        for key in steps:  # each needs a fresh process: a process keeps the first id it sets
            print(f"--- window {key}: {steps[key][0]} --- look at the taskbar, then close the window")
            subprocess.run([sys.executable, __file__, "simple", key], check=False)
        return
    label, app_id = steps[choice]
    if sys.platform == "win32" and app_id:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    app = QApplication(sys.argv)
    app.setWindowIcon(icon.app_icon())
    window = QLabel(f"  {label}: look at this window's icon on the TASKBAR, then close me.  ")
    window.setWindowTitle(f"Icon test - {label}")
    window.setWindowIcon(icon.app_icon())
    window.resize(460, 90)
    window.show()
    if "--no-wait" in argv:
        QTimer.singleShot(800, app.quit)
    app.exec()


# ---------- the real app, looked at from outside ----------

def windows_of_programs():
    """Every top-level window (shown or hidden) that belongs to python.exe, pythonw.exe or meshmaster.exe."""
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    found = []

    def program_of(hwnd):
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        handle = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return pid.value, "?"
        try:
            size = ctypes.c_ulong(1024)
            name = ctypes.create_unicode_buffer(1024)
            kernel32.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size))
            return pid.value, name.value
        finally:
            kernel32.CloseHandle(handle)

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def visit(hwnd, _):
        pid, program = program_of(hwnd)
        if Path(program).name.lower() in PROGRAMS:
            found.append((hwnd, pid, program))
        return True

    user32.EnumWindows(visit, 0)
    return found


def describe(hwnd):
    user32 = ctypes.windll.user32
    user32.SendMessageW.restype = ctypes.c_void_p
    user32.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
    user32.GetClassLongPtrW.restype = ctypes.c_size_t
    user32.GetClassLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.GetWindow.restype = ctypes.c_void_p
    user32.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.LoadIconW.restype = ctypes.c_void_p
    generic = user32.LoadIconW(None, ctypes.c_void_p(IDI_APPLICATION))

    def name(handle):
        if not handle:
            return "none"
        return "GENERIC" if handle == generic else "own icon"

    title = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(ctypes.c_void_p(hwnd), title, 256)
    kind = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(ctypes.c_void_p(hwnd), kind, 256)
    extended = user32.GetWindowLongW(hwnd, GWL_EXSTYLE) & 0xFFFFFFFF
    owner = user32.GetWindow(hwnd, GW_OWNER)
    flags = [f for f, on in (("tool window", extended & WS_EX_TOOLWINDOW), ("app window", extended & WS_EX_APPWINDOW),
                             ("owned", owner)) if on]
    return (f"    window {hwnd:#x} class={kind.value!r} title={title.value[:50]!r} "
            f"shown={'yes' if user32.IsWindowVisible(ctypes.c_void_p(hwnd)) else 'no'} {' '.join(flags)}\n"
            f"      icons: big={name(user32.SendMessageW(hwnd, WM_GETICON, ICON_BIG, 0))} "
            f"small={name(user32.SendMessageW(hwnd, WM_GETICON, ICON_SMALL, 0))} "
            f"small2={name(user32.SendMessageW(hwnd, WM_GETICON, ICON_SMALL2, 0))} "
            f"class={name(user32.GetClassLongPtrW(hwnd, GCLP_HICON))} "
            f"class-small={name(user32.GetClassLongPtrW(hwnd, GCLP_HICONSM))}")


def look_at(label, command):
    print(f"\n=== {label}: {' '.join(command)}")
    print("    Wait for MeshMaster to open. Note its TASKBAR icon, then close it.")
    before = {hwnd for hwnd, _, _ in windows_of_programs()}
    process = subprocess.Popen(command)
    shown = False
    for _ in range(120):  # up to a minute for the window to appear
        time.sleep(0.5)
        if process.poll() is not None:
            print(f"    MeshMaster closed early (exit code {process.returncode})")
            return
        titles = [describe(h) for h, _, _ in windows_of_programs() if h not in before]
        if any("title='MeshMaster" in t and "shown=yes" in t for t in titles):
            shown = True
            break
    time.sleep(2)  # let it finish starting
    if not shown:
        print("    no MeshMaster window appeared within a minute")
    for hwnd, pid, program in windows_of_programs():
        if hwnd not in before:
            print(f"    process {pid} {program}")
            print(describe(hwnd))
    process.wait()


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "simple":
        simple(sys.argv[2:])
        return
    if sys.platform != "win32":
        print("This looks at the Windows taskbar: run it on Windows.")
        return
    launcher = shutil.which("meshmaster") or str(Path(sys.executable).parent / "meshmaster.exe")
    look_at("A. Launcher", [launcher, "--demo"])
    look_at("B. Python", [sys.executable, "-m", "meshmaster", "--demo"])
    print("\n=== done: tell Claude which taskbar icon A and B had, and paste everything above")


if __name__ == "__main__":
    main()
