import numpy as np

from meshmaster.icons import DRAW, action_icon
from meshmaster.project import Project


def make(make_window):
    project = Project.new()
    project.add_shape("box")
    project.select([])
    return make_window(project)


def test_the_toolbar_is_fixed_and_built_from_the_window_actions(make_window):
    window = make(make_window)
    assert not window.toolbar.isMovable()
    shown = window.toolbar.actions()
    for action in (window.new_action, window.open_action, window.save_action, window.undo_action, window.redo_action,
                   window.import_action, window.export_action, window.group_action, window.ungroup_action,
                   window.view_actions["front"], window.view_actions["top"], window.view_actions["right"],
                   window.reset_view_action):
        assert action in shown
        assert not action.icon().isNull()


def test_center_and_lay_flat_are_disabled_placeholders(make_window):
    window = make(make_window)
    assert window.center_action.text() == "Center on the origin"
    assert not window.center_action.isEnabled() and not window.lay_flat_action.isEnabled()


def test_shaded_and_wire_set_the_shading_of_the_selection(make_window):
    window = make(make_window)
    model = window.project.models[0]
    assert not window.wire_action.isEnabled()
    window.project.select([model])
    window.refresh()
    window.wire_action.trigger()
    assert model.wireframe and window.wire_action.isChecked()
    window.wire_action.trigger()  # setting it again keeps it
    assert model.wireframe
    window.shaded_action.trigger()
    assert not model.wireframe and window.shaded_action.isChecked() and not window.wire_action.isChecked()


def test_the_icons_draw_for_every_name(qapp):
    for name in DRAW:
        assert not action_icon(name).pixmap(24, 24).toImage().isNull()


def test_f_fits_the_selection_and_home_fits_everything(make_window, monkeypatch):
    window = make(make_window)
    box = window.project.models[0]
    calls = []
    monkeypatch.setattr(window.viewport, "fit_bounds", lambda low, high: calls.append((low, high)))
    assert window.fit_selection_action.shortcut().toString() == "F"
    window.project.select([box])
    window.fit_selection_action.trigger()
    low, high = calls[0]
    assert np.allclose(low, box.mesh.vertices.min(axis=0)) and np.allclose(high, box.mesh.vertices.max(axis=0))
    window.project.select([])
    window.fit_selection_action.trigger()  # nothing selected: fit everything
    everything = np.vstack([m.mesh.vertices for m in window.project.models])
    assert np.allclose(calls[1][0], everything.min(axis=0)) and np.allclose(calls[1][1], everything.max(axis=0))
    window.reset_view_action.trigger()
    assert window.reset_view_action.shortcut().toString() == "Home" and len(calls) == 3
    assert np.allclose(calls[2][0], calls[1][0])


def test_fit_bounds_puts_the_box_center_at_the_camera_focus(make_window):
    window = make(make_window)
    window.viewport.fit_bounds([0, 0, 0], [10, 10, 10])
    assert np.allclose(window.viewport.renderer.GetActiveCamera().GetFocalPoint(), [5, 5, 5])


def test_the_menu_bar_reads_file_edit_add_view_tools_scripts_help(make_window):
    window = make(make_window)
    assert [a.text() for a in window.menuBar().actions()] == ["File", "Edit", "Add", "View", "Tools", "Scripts", "Help"]


def test_new_is_the_first_toolbar_button_and_empties_the_project(make_window):
    window = make(make_window)
    assert window.toolbar.actions()[0] is window.new_action
    window.new_action.trigger()  # the tests' stand-in for the unsaved-changes question says "discard"
    assert window.project.models == []
