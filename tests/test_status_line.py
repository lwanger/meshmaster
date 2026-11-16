from PySide6.QtWidgets import QToolButton

from meshmaster.project import Project
from meshmaster.tools import BY_NAME


def make(make_window, boxes=1):
    project = Project.new()
    for _ in range(boxes):
        project.add_shape("box")
    project.select([])
    return make_window(project)


def test_the_left_of_the_status_line_is_the_hint_of_the_active_tool(make_window):
    window = make(make_window)
    assert window.status_text() == BY_NAME["select"].hint
    window.choose_tool("move")
    assert window.status_text() == BY_NAME["move"].hint


def test_the_selection_summary_counts_models_triangles_and_size(make_window):
    window = make(make_window, 2)
    assert window._selection_label.text() == "Nothing selected"
    window.project.select(window.project.models)
    window.refresh()
    assert window._selection_label.text() == "2 models · 24 triangles · 0.00 MB as STL"


def test_faces_and_corners_are_counted_when_selected(make_window):
    window = make(make_window)
    box = window.project.models[0]
    window.project.select_face(box, 0)
    window.refresh()
    assert window._selection_label.text() == "1 face"
    window.project.select_vertex(box, 0)
    window.project.select_vertex(box, 1, add=True)
    window.refresh()
    assert "2 corners" in window._selection_label.text()


def test_no_text_says_polygons(make_window):
    window = make(make_window)
    window.project.select(window.project.models)
    window.refresh()
    assert "olygon" not in window.status_text() + window._selection_label.text()


def test_the_unit_drop_down_shows_and_changes_the_project_unit(make_window):
    window = make(make_window)
    assert isinstance(window.unit_button, QToolButton)
    assert window.unit_button.text() == "Centimeters ▾"
    window.unit_actions["millimeter"].trigger()
    assert window.project.unit == "millimeter"
    assert window.unit_button.text() == "Millimeters ▾"
    assert window.unit_actions["millimeter"].isChecked()
    assert abs(window.project.models[0].mesh.vertices.max() - 10) < 1e-6  # the 1 cm box is now 10 mm tall


def test_the_facts_card_follows_the_selection(make_window):
    window = make(make_window)
    assert window.facts_card.isHidden()
    window.project.select(window.project.models)
    window.refresh()
    assert not window.facts_card.isHidden()
    assert window.facts_card.texts()["Triangles"] == "12"


def test_the_unit_selector_names_each_unit_in_plain_english(make_window):
    from meshmaster.project import Project

    window = make_window(Project.new())
    names = [action.text() for action in window.unit_actions.values()]
    assert sorted(names) == ["Centimeters", "Inches", "Millimeters"]
    window.set_project_unit("inch")
    assert window.unit_button.text() == "Inches ▾"
