"""Opening a project or starting a new one hands it to everything in the window, and STL files and projects
can be dropped onto the window."""
import pyvista as pv
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent

from meshmaster import settings
from meshmaster.project import Project


def saved_project(tmp_path):
    project = Project.new()
    project.add_shape("box")
    path = tmp_path / "saved.meshmaster"
    project.save(path)
    return str(path)


def holders(window):
    """Everything the window keeps that works on a project."""
    return {name: value for name, value in vars(window).items()
            if value is not window and hasattr(value, "project") and not callable(getattr(value, "project"))}


def test_after_open_every_part_of_the_window_works_on_the_opened_project(make_window, tmp_path):
    window = make_window(Project.new())
    window.open_project_from(saved_project(tmp_path))
    stale = [name for name, value in holders(window).items() if value.project is not window.project]
    assert stale == []
    assert "plane_panel" in holders(window)


def test_after_open_the_add_plane_tool_adds_to_the_opened_project(make_window, tmp_path):
    window = make_window(Project.new())
    window.open_project_from(saved_project(tmp_path))
    window.choose_tool("add_plane")
    window.plane_panel.fields["offset"].setText("1")
    window.apply_tool()
    assert len(window.project.planes) == 1
    assert "Planes" in window.model_rows()


def test_after_new_every_part_of_the_window_works_on_the_new_project(make_window):
    window = make_window(Project.new())
    window.new_project()
    assert [n for n, v in holders(window).items() if v.project is not window.project] == []


def stl_file(tmp_path, name="part.stl"):
    path = tmp_path / name
    pv.Box(bounds=(0, 2, 0, 1, 0, 1)).triangulate().save(str(path))
    return str(path)


def drop(window, paths, target=None):
    """Drag files over the window and let go, as the file manager would."""
    target = target or window
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(p) for p in paths])
    enter = QDragEnterEvent(QPointF(20, 20).toPoint(), Qt.CopyAction, data, Qt.LeftButton, Qt.NoModifier)
    window.dragEnterEvent(enter)
    accepted = enter.isAccepted()
    if accepted:
        window.dropEvent(QDropEvent(QPointF(20, 20), Qt.CopyAction, data, Qt.LeftButton, Qt.NoModifier))
    return accepted


def test_dropping_stl_files_imports_them(make_window, tmp_path):
    settings.update(import_unit="millimeter")  # no unit question
    window = make_window(Project.new())
    assert drop(window, [stl_file(tmp_path, "a.stl"), stl_file(tmp_path, "b.stl")])
    assert [m.name for m in window.project.models] == ["a", "b"]


def test_dropping_a_project_opens_it(make_window, tmp_path):
    window = make_window(Project.new())
    assert drop(window, [saved_project(tmp_path)])
    assert len(window.project.models) == 1
    assert window.windowTitle().startswith("MeshMaster - saved")


def test_other_files_are_not_taken(make_window, tmp_path):
    other = tmp_path / "notes.txt"
    other.write_text("hello")
    window = make_window(Project.new())
    assert not drop(window, [str(other)])


def test_the_3d_view_lets_drops_through_to_the_window(make_window):
    window = make_window(Project.new())
    assert window.acceptDrops()
    assert not window.viewport.acceptDrops()  # the view's own drop handling would load files behind our back
