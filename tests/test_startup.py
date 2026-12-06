"""Starting the app: something shows at once, and the slow parts load behind it."""
import subprocess
import sys

from PySide6.QtWidgets import QApplication, QSplashScreen


def loaded_after(code):
    """Which heavy modules are loaded after running `code` in a fresh Python."""
    probe = (f"{code}\nimport sys\n"
             "print(sorted(m for m in ('meshmaster.app', 'pyvista', 'smlibpy', 'matplotlib') if m in sys.modules))")
    result = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, timeout=120)
    return result.stdout.strip().splitlines()[-1]


def test_loading_the_start_up_module_leaves_the_heavy_libraries_for_later():
    assert loaded_after("import meshmaster.__main__") == "[]"


def test_asking_for_the_version_answers_without_loading_the_app():
    code = ("import meshmaster.__main__ as m\n"
            "try:\n    m.build_parser().parse_args(['--version'])\nexcept SystemExit:\n    pass")
    assert loaded_after(code) == "[]"


def test_a_start_up_window_shows_before_the_main_window_is_built(qapp, monkeypatch):
    import meshmaster.__main__ as entry
    from meshmaster import app as app_module

    seen = []
    real = app_module.MainWindow

    def recording(project):
        seen.append([type(w).__name__ for w in QApplication.topLevelWidgets()
                     if isinstance(w, QSplashScreen) and w.isVisible()])
        return real(project)

    monkeypatch.setattr(app_module, "MainWindow", recording)
    application, window, splash = entry.start(["meshmaster"])
    try:
        assert seen == [["QSplashScreen"]]
        assert window.isVisible()
        assert not splash.isVisible()  # gone once the window is up
    finally:
        window.project.dirty = False
        window.close()


def test_the_start_up_window_names_the_app_and_its_version():
    from meshmaster import __version__
    from meshmaster.__main__ import splash_text

    assert splash_text() == f"MeshMaster {__version__}\nStarting…"


def loaded_of(code, names):
    """Which of the named modules are loaded after running `code` in a fresh Python."""
    probe = f"{code}\nimport sys\nprint(sorted(m for m in {names!r} if m in sys.modules))"
    result = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, timeout=120)
    return result.stdout.strip().splitlines()[-1]


HEAVY = ("PySide6", "pyvista", "smlibpy", "numpy", "matplotlib", "meshmaster.project", "meshmaster.app")


def test_a_session_command_only_sends_a_request_so_it_loads_none_of_the_app():
    # `meshmaster session list` and the rest talk to a session that is already running: no Qt, no kernel, no 3D
    code = ("import contextlib, io\nimport meshmaster.__main__ as m\n"
            "with contextlib.redirect_stdout(io.StringIO()):\n    m.main(['meshmaster', 'session', 'list'])")
    assert loaded_of(code, HEAVY) == "[]"


def test_a_run_with_no_window_does_not_load_qt():
    code = "import meshmaster.__main__ as m\nm.main(['meshmaster', '--quit'])"
    assert loaded_of(code, ("PySide6", "matplotlib", "meshmaster.app")) == "[]"


def test_the_project_code_loads_without_the_3d_libraries():
    # pyvista and VTK are for drawing and a few checks; a script run with no window starts without them
    assert loaded_of("import meshmaster.project", ("pyvista", "vtkmodules", "matplotlib", "PySide6")) == "[]"


def test_the_mcp_server_starts_without_loading_the_project_code():
    # a client waits for the server to start; the kernel and numpy load on the first call that needs them
    code = ("import meshmaster.mcp_server as m\n"
            "m.build_server(m.Target())")
    assert loaded_of(code, HEAVY) == "[]"
