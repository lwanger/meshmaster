from meshmaster.project import Project


def test_shows_for_empty_project_and_hides_when_shape_added(make_window):
    window = make_window(Project.new())
    assert not window.empty_view.isHidden()
    window.project.add_shape("box")
    window.refresh()
    assert window.empty_view.isHidden()
    window.project.delete(list(window.project.models))
    window.refresh()
    assert not window.empty_view.isHidden()


def test_words(make_window):
    view = make_window(Project.new()).empty_view
    assert view.title.text() == "Drop STL files here"
    assert view.subtitle.text() == "or start with one of these"


def test_buttons(make_window, monkeypatch):
    from meshmaster.app import MainWindow
    calls = []
    monkeypatch.setattr(MainWindow, "_import_stl_dialog", lambda self: calls.append("import"))
    monkeypatch.setattr(MainWindow, "_open_project_dialog", lambda self: calls.append("open"))
    window = make_window(Project.new())
    window.empty_view.import_button.click()
    window.empty_view.open_button.click()
    assert calls == ["import", "open"]
    window.empty_view.shape_button.click()
    assert window.active_tool() == "add_shape"
    assert window.agent_dock.isHidden()
    window.empty_view.prompt_button.click()
    assert not window.agent_dock.isHidden()
    assert window.empty_view.prompt_button.text() == "Enter a prompt"


def test_hidden_with_only_a_plane(make_window):
    window = make_window(Project.new())
    window.project.add_plane("z", 0.0)
    window.refresh()
    assert window.empty_view.isHidden()


def test_the_buttons_can_receive_real_mouse_clicks(make_window):
    """Qt keeps mouse events from a widget's children too when the widget is transparent for them, so no
    ancestor of a button may be, or the buttons look right and do nothing when clicked."""
    from PySide6.QtCore import Qt
    window = make_window(Project.new())
    view = window.empty_view
    for button in (view.import_button, view.shape_button, view.open_button):
        widget = button
        while widget is not None and widget is not window.viewport:
            assert not widget.testAttribute(Qt.WA_TransparentForMouseEvents), widget
            widget = widget.parentWidget()


def test_the_invitation_leaves_the_rest_of_the_view_to_the_mouse(make_window):
    window = make_window(Project.new())
    window.resize(1000, 700)
    window.show()
    window.refresh()
    view, area = window.empty_view, window.viewport.rect()

    assert view.height() < area.height()
    assert not view.geometry().contains(area.topLeft())
    assert not view.geometry().contains(area.bottomRight())
