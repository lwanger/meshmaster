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

    target = tmp_path / "out.py"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), ""))
    window.export_script("make base")
    assert "project.translate" in target.read_text()


def test_the_menu_follows_a_new_project(window, make_window):
    window.new_project()
    window.refresh_script_menus()
    assert names(window.run_script_menu) == []


# ---- writing a script in the window

@pytest.fixture
def typing(monkeypatch):
    """Answer the script dialog: what the person types as the name and the code, and whether they press Save."""
    from PySide6.QtWidgets import QDialog

    from meshmaster.script_dialog import ScriptDialog

    answer = {"name": "", "source": "", "accept": True, "seen": None}

    def exec_(self):
        answer["seen"] = (self.name_edit.text(), self.source_edit.toPlainText())
        self.name_edit.setText(answer["name"])
        self.source_edit.setPlainText(answer["source"])
        return QDialog.Accepted if answer["accept"] else QDialog.Rejected

    monkeypatch.setattr(ScriptDialog, "exec", exec_)
    return answer


def test_new_script_keeps_what_was_typed(window, typing):
    typing.update(name="add a sphere", source="project.add_shape('sphere')\n")
    window.new_script_action.trigger()
    assert window.project.scripts["add a sphere"] == "project.add_shape('sphere')\n"
    window.refresh_script_menus()
    assert "add a sphere" in names(window.run_script_menu)


def test_new_script_starts_with_a_hint_about_project(window, typing):
    typing["accept"] = False
    window.new_script_action.trigger()
    name, source = typing["seen"]
    assert name == "" and "project" in source and source.lstrip().startswith("#")


def test_cancel_keeps_nothing(window, typing):
    typing.update(name="x", source="pass\n", accept=False)
    window.new_script_action.trigger()
    assert "x" not in window.project.scripts


def test_a_script_needs_a_name(window, typing, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda parent, title, text: shown.append(text))
    typing.update(name="  ", source="pass\n")
    window.new_script_action.trigger()
    assert shown and "name" in shown[0]


def test_editing_shows_the_script_and_saving_replaces_it(window, typing):
    typing.update(name="make base", source="project.add_shape('cone')\n")
    window.edit_script("make base")
    assert typing["seen"] == ("make base", SCRIPT)
    assert window.project.scripts == {"make base": "project.add_shape('cone')\n"}


def test_editing_under_a_new_name_renames_it(window, typing):
    typing.update(name="base", source=SCRIPT)
    window.edit_script("make base")
    assert list(window.project.scripts) == ["base"]


def test_a_script_can_be_deleted_from_the_menu(window, monkeypatch):
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    window.refresh_script_menus()
    assert names(window.delete_script_menu) == ["make base"]
    window.delete_script_menu.actions()[0].trigger()
    assert window.project.scripts == {}
