"""Push or pull a face: the face moves along its outward normal and the faces around it follow. A positive
distance pulls it out (the model grows), a negative one pushes it in. One undo step."""
import numpy as np
import pytest
import smlibpy

from meshmaster import faces, solids
from meshmaster.project import Project
from meshmaster.selection import Face


def box_project():
    project = Project.new()
    box = project.add_shape("box")  # 1 x 1 x 1, z from 0 to 1
    project.select([])
    return project, box


def triangle_on(model, point, normal):
    """A triangle whose middle is nearest the point among those facing along the normal."""
    triangles = model.mesh.vertices[model.mesh.triangles]
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    facing = (normals / np.linalg.norm(normals, axis=1)[:, None]) @ np.asarray(normal, dtype=float) > 0.999
    distance = np.linalg.norm(triangles.mean(axis=1) - point, axis=1) + np.where(facing, 0, 1e9)
    return int(np.argmin(distance))


def pick_face(project, model, point, normal):
    project.select_face(model, triangle_on(model, point, normal))
    return project.face_selection[0]


def test_pulling_the_top_up_makes_the_box_taller():
    project, box = box_project()
    face = pick_face(project, box, (0, 0, 1), (0, 0, 1))
    project.push_pull(face, 0.5)
    assert box.mesh.vertices[:, 2].max() == pytest.approx(1.5)
    assert box.mesh.volume == pytest.approx(1.5)
    assert faces.is_closed(box.mesh)


def test_pushing_a_side_in_makes_the_box_narrower():
    project, box = box_project()
    face = pick_face(project, box, (0.5, 0, 0.5), (1, 0, 0))
    project.push_pull(face, -0.25)
    assert box.mesh.vertices[:, 0].max() == pytest.approx(0.25)
    assert box.mesh.volume == pytest.approx(0.75)


def test_the_moved_face_stays_selected():
    project, box = box_project()
    face = pick_face(project, box, (0, 0, 1), (0, 0, 1))
    project.push_pull(face, 0.5)
    [after] = project.face_selection
    assert after.model is box
    assert np.allclose(box.mesh.vertices[box.mesh.triangles[list(after.triangles)]][:, :, 2], 1.5)


def test_it_is_one_undo_step():
    project, box = box_project()
    before = box.mesh
    project.push_pull(pick_face(project, box, (0, 0, 1), (0, 0, 1)), 0.5)
    project.undo()
    assert box.mesh is before
    project.redo()
    assert box.mesh.volume == pytest.approx(1.5)


def test_half_of_a_split_face_moves_alone():
    project, box = box_project()
    solid = solids.solid_of(box.mesh)
    split = solids.from_part(solid.part.imprint(smlibpy.Line((0, -0.5, 1), (0, 0.5, 1))))  # across the top
    box.mesh = split.mesh
    face = pick_face(project, box, (0.25, 0, 1), (0, 0, 1))  # the half where x > 0
    assert len(face.triangles) < len([t for t in range(len(box.mesh.triangles))
                                      if np.allclose(box.mesh.vertices[box.mesh.triangles[t]][:, 2], 1)])
    project.push_pull(face, 0.5)
    assert box.mesh.volume == pytest.approx(1.25)  # a step: only half the top rose
    assert box.mesh.vertices[:, 2].max() == pytest.approx(1.5)
    project2, box2 = box_project()
    box2.mesh = split.mesh
    project2.push_pull(pick_face(project2, box2, (-0.25, 0, 1), (0, 0, 1)), -0.5)
    assert box2.mesh.volume == pytest.approx(0.75)  # half the top pushed down: a notch


def test_a_face_can_be_pushed_again_and_again():
    project, box = box_project()
    project.push_pull(pick_face(project, box, (0, 0, 1), (0, 0, 1)), 0.5)
    project.push_pull(project.face_selection[0], 0.5)
    assert box.mesh.volume == pytest.approx(2.0)


def test_pushing_through_the_whole_model_is_refused():
    project, box = box_project()
    face = pick_face(project, box, (0, 0, 1), (0, 0, 1))
    with pytest.raises(ValueError):
        project.push_pull(face, -1.5)
    assert box.mesh.volume == pytest.approx(1.0)


def test_nothing_to_push_without_one_face():
    project, box = box_project()
    with pytest.raises(ValueError, match="one face"):
        project.push_pull(None, 1.0)
    assert isinstance(Face(box, [0]), Face)


def test_a_click_on_a_shaped_model_picks_a_face_of_its_solid():
    project, box = box_project()
    solid = solids.solid_of(box.mesh)
    split = solids.from_part(solid.part.imprint(smlibpy.Line((0, -0.5, 1), (0, 0.5, 1))))
    box.mesh = split.mesh
    left = pick_face(project, box, (-0.25, 0, 1), (0, 0, 1))
    project.select([])
    right = pick_face(project, box, (0.25, 0, 1), (0, 0, 1))
    assert set(left.triangles).isdisjoint(right.triangles)


# ---- the arrow on the face (seen through the test_gizmo FakeView: looking straight down,
# (x, y, z) shows at (100 + 10x, 100 - 10y))

def side_face_gizmo():
    from meshmaster.gizmo import Gizmo
    from tests.test_gizmo import FakeView

    project, box = box_project()
    face = pick_face(project, box, (0.5, 0, 0.5), (1, 0, 0))  # the +X side: its arrow points along X
    gizmo = Gizmo(project, FakeView())
    gizmo.set_mode("push")
    return project, box, gizmo, FakeView()


def test_the_push_arrow_stands_on_the_face_along_its_normal():
    project, box, gizmo, view = side_face_gizmo()
    [arrow] = gizmo.handles()
    assert arrow.name == "push" and arrow.kind == "arrow"
    base, tip = arrow.polyline[0], arrow.polyline[-1]
    assert np.allclose(base, [0.5, 0, 0.5])
    assert tip[0] > base[0] and np.allclose(tip[1:], base[1:])


def test_no_arrow_without_exactly_one_face():
    project, box, gizmo, view = side_face_gizmo()
    project.select([box])
    assert gizmo.handles() == []


def test_dragging_the_arrow_pulls_the_face_on_release():
    project, box, gizmo, view = side_face_gizmo()
    tip = gizmo.handles()[0].polyline[-1]
    x, y = view.to_display(tip)
    assert gizmo.begin(x, y)
    gizmo.move(x + 5, y)  # half a unit out along X
    text, _ = gizmo.readout()
    assert text.startswith("Pull 0.50")
    assert len(gizmo.push_preview()) == len(project.face_selection[0].triangles)
    assert box.mesh.volume == pytest.approx(1.0)  # nothing changes until release
    gizmo.end()
    assert box.mesh.volume == pytest.approx(1.5)


def test_dragging_inward_pushes_and_ctrl_snaps():
    from meshmaster import settings

    settings.update(snap_move=0.25)
    project, box, gizmo, view = side_face_gizmo()
    x, y = view.to_display(gizmo.handles()[0].polyline[-1])
    gizmo.begin(x, y)
    gizmo.move(x - 2.7, y, snap=True)  # 0.27 in, snapped to 0.25
    assert gizmo.readout()[0].startswith("Push 0.25")
    gizmo.end()
    assert box.mesh.volume == pytest.approx(0.75)


def test_a_push_that_cannot_be_made_leaves_the_model_and_says_why():
    project, box, gizmo, view = side_face_gizmo()
    x, y = view.to_display(gizmo.handles()[0].polyline[-1])
    gizmo.begin(x, y)
    gizmo.move(x - 30, y)  # three units in: through the whole box
    gizmo.end()
    assert box.mesh.volume == pytest.approx(1.0)
    assert gizmo.last_error


# ---- the tool in the window

@pytest.fixture
def window(make_window):
    project, box = box_project()
    window = make_window(project)
    window.resize(1200, 800)
    window.show()
    window.choose_tool("push_pull")
    return window


def test_the_tool_is_on_the_rail_with_the_key_p(window):
    assert window.tool_key_actions["P"].shortcut().toString() == "P"
    assert window.tool_title() == "Push or pull"
    assert window.gizmo.mode == "push"


def test_in_the_tool_a_click_picks_a_face(window):
    assert window.viewport.click_picks_faces


def test_typing_a_distance_and_pressing_enter_pulls_the_face(window):
    project = window.project
    box = project.models[0]
    pick_face(project, box, (0, 0, 1), (0, 0, 1))
    window.refresh()
    panel = window.push_pull_panel
    panel.distance.setText("0.5")
    assert panel.button.text() == "Pull out" and panel.button.isEnabled()
    window.apply_tool()
    assert box.mesh.volume == pytest.approx(1.5)


def test_without_one_face_the_button_waits(window):
    window.project.select([window.project.models[0]])
    window.refresh()
    assert not window.push_pull_panel.button.isEnabled()
    assert "Click one face" in window.push_pull_panel.hint.text()


def test_a_push_too_far_says_why_on_the_page(window):
    project = window.project
    box = project.models[0]
    pick_face(project, box, (0, 0, 1), (0, 0, 1))
    window.refresh()
    window.push_pull_panel.distance.setText("-3")
    window.apply_tool()
    assert window.push_pull_panel.status.text()
    assert box.mesh.volume == pytest.approx(1.0)


def test_dragging_the_arrow_shows_a_preview_of_the_face(window):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    project = window.project
    box = project.models[0]
    pick_face(project, box, (0, 0, 1), (0, 0, 1))
    window.refresh()
    viewport = window.viewport
    arrow = window.gizmo.handles()[0].polyline
    x, y = (round(v) for v in viewport.to_display(arrow[0] + 0.8 * (arrow[-1] - arrow[0])))
    QTest.mousePress(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(x, y))
    QTest.mouseMove(viewport, QPoint(x, y - 40))
    assert viewport.push_preview_shown()
    assert viewport.readout_label.text().startswith("Pull ")
    QTest.mouseRelease(viewport, Qt.LeftButton, Qt.NoModifier, QPoint(x, y - 40))
    assert not viewport.push_preview_shown()
    assert box.mesh.volume > 1.0


# ---- faces whose neighbors cannot follow: the face's outline is pulled out or pushed in as a block

@pytest.mark.parametrize("kind", ["sphere", "cylinder", "torus"])
def test_any_flat_face_of_a_round_shape_can_be_pulled_out_or_pushed_in(kind):
    project = Project.new()
    model = project.add_shape(kind)
    project.select([])
    solid = solids.solid_of(model.mesh)
    index = max(range(len(solid.faces())), key=lambda i: solid.faces()[i].area)
    area = solid.faces()[index].area
    project.select_face(model, solid.triangles_of(index)[0])
    volume = model.mesh.volume
    project.push_pull(project.face_selection[0], 0.05)
    assert model.mesh.volume == pytest.approx(volume + 0.05 * area, rel=1e-3)
    assert faces.is_closed(model.mesh)
    project.undo()
    project.push_pull(project.face_selection[0], -0.02)
    assert model.mesh.volume == pytest.approx(volume - 0.02 * area, rel=1e-3)
