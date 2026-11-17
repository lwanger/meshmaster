"""Saving a project keeps the exact solid of each model that has one, so a split face stays split and a fillet
stays round after the project is closed and opened again."""
import json
import zipfile

import smlibpy

from meshmaster import solids
from meshmaster.project import Project


def saved_and_opened(project, tmp_path):
    path = tmp_path / "p.meshmaster"
    project.save(path)
    return path, Project.open(path)


def test_a_split_face_stays_split_after_save_and_open(tmp_path):
    project = Project.new()
    box = project.add_shape("box")
    split = solids.from_part(solids.solid_of(box.mesh).part.imprint(smlibpy.Line((0, -0.5, 1), (0, 0.5, 1))))
    box.mesh = split.mesh
    assert len(split.faces()) == 7
    _, opened = saved_and_opened(project, tmp_path)
    model = opened.models[0]
    solid = solids.known(model.mesh)
    assert solid is not None and len(solid.faces()) == 7
    assert (model.mesh.triangles == box.mesh.triangles).all() and (model.mesh.vertices == box.mesh.vertices).all()
    assert len(solids.solid_of(model.mesh).faces()) == 7


def test_a_fillet_stays_exact_after_save_and_open(tmp_path):
    project = Project.new()
    box = project.add_shape("box")
    part = solids.solid_of(box.mesh).part
    rounded = solids.from_part(part.fillet([part.edges()[0]], 0.2))
    box.mesh = rounded.mesh
    before = rounded.faces()
    _, opened = saved_and_opened(project, tmp_path)
    solid = solids.known(opened.models[0].mesh)
    assert len(solid.faces()) == len(before)
    assert any(not f.is_planar for f in solid.faces())


def test_a_project_without_solids_is_as_before(tmp_path):
    project = Project.new()
    project.add_shape("box")
    path, opened = saved_and_opened(project, tmp_path)
    with zipfile.ZipFile(path) as archive:
        assert [n for n in archive.namelist() if n.endswith(".brep")] == []
        assert "solid" not in json.loads(archive.read("project.json"))["models"][0]
    assert solids.known(opened.models[0].mesh) is None


def test_the_solid_is_written_next_to_its_model(tmp_path):
    project = Project.new()
    box = project.add_shape("box")
    project.add_shape("sphere")
    box.mesh = solids.from_part(solids.solid_of(box.mesh).part).mesh
    path, _ = saved_and_opened(project, tmp_path)
    with zipfile.ZipFile(path) as archive:
        entries = json.loads(archive.read("project.json"))["models"]
        assert entries[0]["solid"] == "models/1.brep" and "solid" not in entries[1]
        assert "models/1.brep" in archive.namelist() and "models/2.brep" not in archive.namelist()


def test_the_same_project_with_solids_saves_the_same_bytes(tmp_path):
    project = Project.new()
    box = project.add_shape("box")
    box.mesh = solids.from_part(solids.solid_of(box.mesh).part).mesh
    project.save(tmp_path / "a.meshmaster")
    project.save(tmp_path / "b.meshmaster")
    assert (tmp_path / "a.meshmaster").read_bytes() == (tmp_path / "b.meshmaster").read_bytes()
