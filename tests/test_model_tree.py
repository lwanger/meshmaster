import pytest
from PySide6.QtWidgets import QApplication

from meshmaster.app import MainWindow
from meshmaster.project import Project


@pytest.fixture
def window():
    QApplication.instance() or QApplication([])
    project = Project.new()
    a = project.add_shape("box")
    b = project.add_shape("box")
    c = project.add_shape("sphere")
    project.select([a, b])
    project.group()
    project.select([])
    win = MainWindow(project)
    yield win
    win.close()


def row_index(window, label):
    return window.model_rows().index(label)


def test_a_group_starts_expanded_with_its_members_listed(window):
    names = window.model_rows()

    assert names[0].startswith("Group")
    assert names[1:3] == [m.name for m in window.project.groups[0].members]


def test_collapsing_a_group_hides_its_members_in_the_list(window):
    group = window.project.groups[0]
    window._rows[row_index(window, group.name)].fold.click()

    names = window.model_rows()

    assert names == [group.name, "Sphere 1"]


def test_expanding_a_collapsed_group_lists_its_members_again(window):
    group = window.project.groups[0]
    window._rows[row_index(window, group.name)].fold.click()
    window._rows[row_index(window, group.name)].fold.click()

    assert len(window.model_rows()) == 4


def test_collapsing_leaves_selection_and_visibility_of_members_alone(window):
    group = window.project.groups[0]
    selected = list(window.project.selection)
    window._rows[row_index(window, group.name)].fold.click()

    assert window.project.selection == selected
    assert all(not m.hidden for m in group.members)


def test_the_collapsed_state_survives_a_refresh(window):
    group = window.project.groups[0]
    window._rows[row_index(window, group.name)].fold.click()

    window.refresh()

    assert len(window.model_rows()) == 2
