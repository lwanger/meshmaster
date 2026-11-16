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


def test_hidden_with_only_a_plane(make_window):
    window = make_window(Project.new())
    window.project.add_plane("z", 0.0)
    window.refresh()
    assert window.empty_view.isHidden()
