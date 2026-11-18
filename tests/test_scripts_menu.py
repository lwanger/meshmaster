"""The Scripts menu: run a script stored in the project, import one from a .py file, export one as a standalone file."""
import pytest
from PySide6.QtWidgets import QMessageBox

from meshmaster.project import Project

SCRIPT = 'box = project.add_shape("box", size=(2, 2, 2))\nproject.select([box])\nproject.translate(x=3.0)\n'


@pytest.fixture
def window(make_window):
    project = Project.new()
    project.add_script("make base", SCRIPT)
    return make_window(project)


def names(menu):
    return [a.text() for a in menu.actions()]


def test_the_menu_lists_the_scripts_to_run_and_to_export(window):
    window.refresh_script_menus()
    assert names(window.run_script_menu) == ["make base"]
    assert names(window.export_script_menu) == ["make base"]
    assert window.import_script_action.text().startswith("Import script")


def test_with_no_scripts_the_run_and_export_menus_are_off(make_window):
    window = make_window(Project.new())
    window.refresh_script_menus()
    assert not window.run_script_menu.menuAction().isEnabled()
    assert not window.export_script_menu.menuAction().isEnabled()


def test_choosing_a_script_runs_it_as_one_undo_step(window):
    window.refresh_script_menus()
    window.run_script_menu.actions()[0].trigger()
    assert len(window.project.models) == 1
    window.project.undo()
    assert window.project.models == []


def test_a_script_that_fails_says_why_and_changes_nothing(window, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, text: shown.append(text))
    window.project.add_script("bad", "project.add_shape('box')\nraise ValueError('the sizes are wrong')\n")
    window.run_script("bad")
    assert shown and "the sizes are wrong" in shown[0] and "bad" in shown[0]
    assert window.project.models == []


def test_import_and_export_go_through_the_file_choosers(window, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog

    source = tmp_path / "from_disk.py"
    source.write_text("project.add_shape('sphere')\n")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(source), ""))
    window.import_script_action.trigger()
    assert "from_disk" in window.project.scripts
    assert window.active_tool() == "script" and window.script_panel.current == "from_disk"  # opened to look at and run
    assert "add_shape('sphere')" in window.script_panel.editor.toPlainText()

    target = tmp_path / "out.py"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), ""))
    window.export_script("make base")
    assert "project.translate" in target.read_text()


def test_the_menu_follows_a_new_project(window, make_window):
    window.new_project()
    window.refresh_script_menus()
    assert names(window.run_script_menu) == []


# ---- the menu opens the Script tool

def test_new_script_opens_the_script_tool_with_a_blank_script(window):
    window.new_script_action.trigger()
    assert window.active_tool() == "script"
    assert window.script_panel.current is None and "project" in window.script_panel.editor.toPlainText()


def test_edit_script_opens_it_in_the_script_tool(window):
    window.edit_script("make base")
    assert window.active_tool() == "script"
    assert window.script_panel.current == "make base"
    assert window.script_panel.editor.toPlainText() == SCRIPT


def test_a_script_can_be_deleted_from_the_menu(window, monkeypatch):
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    window.refresh_script_menus()
    assert names(window.delete_script_menu) == ["make base"]
    window.delete_script_menu.actions()[0].trigger()
    assert window.project.scripts == {}
