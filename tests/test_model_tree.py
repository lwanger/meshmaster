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


def test_array_copies_are_named_from_their_source_not_all_model(window):
    project = window.project
    source = project.add_shape("sphere")
    project.select([source])
    before = len(project.models)
    project.array(count=(3, 1, 1), gap=(1.0, 0.0, 0.0))

    # The fixture already has "Sphere 1", so this source is "Sphere 2" and its two copies follow it.
    assert [m.name for m in project.models[before - 1:]] == ["Sphere 2", "Sphere 3", "Sphere 4"]


def test_array_copies_of_a_name_without_a_number_count_on_from_two(window):
    project = window.project
    source = project.add_shape("box")
    source.name = "endcap"
    project.select([source])
    project.array(count=(3, 1, 1), gap=(1.0, 0.0, 0.0))

    names = [m.name for m in project.models if "endcap" in m.name]

    assert names == ["endcap", "endcap 2", "endcap 3"]


def test_models_in_a_group_sit_to_the_right_of_the_group_name(window):
    from PySide6.QtCore import QPoint

    window.show()
    QApplication.processEvents()
    group_row = window._rows[row_index(window, window.project.groups[0].name)]
    member_row = window._rows[row_index(window, window.project.groups[0].members[0].name)]

    group_check = group_row.check.mapTo(group_row, QPoint(0, 0)).x()
    member_check = member_row.check.mapTo(member_row, QPoint(0, 0)).x()

    assert member_check > group_check


def test_the_user_can_widen_the_model_list_by_dragging_the_splitter(window):
    window.resize(1280, 800)
    window.show()
    QApplication.processEvents()

    window.splitter.moveSplitter(420, 1)
    QApplication.processEvents()

    side, view, panel = window.splitter.sizes()
    assert side == 420
    assert view > side
