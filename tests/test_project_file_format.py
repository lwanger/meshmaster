"""Project file format 2: a zip holding project.json and one file of exact geometry per model."""
import json
import zipfile

import numpy as np
import pytest

from meshmaster.project import FILE_FORMAT, Project, ProjectFileError


def manifest(path):
    with zipfile.ZipFile(path) as archive:
        return json.loads(archive.read("project.json"))


def rewrite(path, change):
    """Rewrite a saved project with `change(data, files)` applied to its manifest and its other files."""
    with zipfile.ZipFile(path) as archive:
        data = json.loads(archive.read("project.json"))
        files = {name: archive.read(name) for name in archive.namelist() if name != "project.json"}
    change(data, files)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("project.json", json.dumps(data))
        for name, content in files.items():
            archive.writestr(name, content)


@pytest.fixture
def saved(tmp_path):
    project = Project.new()
    box = project.add_shape("box")
    sphere = project.add_shape("sphere")
    project.rename(sphere, "Ball")
    project.set_appearance(sphere, wireframe=True)
    project.set_appearance(box, visible=False)
    project.group([box, sphere])
    project.add_plane("z", 0.25)
    project.add_script("hello", "print('hi')\n")
    project.select([sphere])
    path = tmp_path / "scene.meshmaster"
    project.save(path)
    return project, path


def test_a_saved_project_is_a_zip_with_a_manifest_and_one_geometry_file_per_model(saved):
    project, path = saved
    assert zipfile.is_zipfile(path)
    with zipfile.ZipFile(path) as archive:
        names = sorted(archive.namelist())
    data = manifest(path)
    assert data["format"] == FILE_FORMAT == 2
    assert [m["file"] for m in data["models"]] == ["models/1.npz", "models/2.npz"]
    assert names == ["models/1.npz", "models/2.npz", "project.json"]


def test_everything_comes_back_exactly(saved):
    project, path = saved
    reopened = Project.open(path)

    for before, after in zip(project.models, reopened.models):
        assert np.array_equal(before.mesh.vertices, after.mesh.vertices)  # exact, not rounded
        assert np.array_equal(before.mesh.triangles, after.mesh.triangles)
        assert (before.name, before.hidden, before.wireframe, before.load_unit) == \
               (after.name, after.hidden, after.wireframe, after.load_unit)
    assert [m.name for m in reopened.selection] == ["Ball"]
    assert [[m.name for m in g.members] for g in reopened.groups] == [["Box 1", "Ball"]]
    assert reopened.planes[0].offset == pytest.approx(0.25)
    assert reopened.scripts == {"hello": "print('hi')\n"}
    assert reopened.unit == project.unit
    assert not reopened.dirty


def test_saving_the_same_project_twice_writes_the_same_bytes(saved, tmp_path):
    project, path = saved
    again = tmp_path / "again.meshmaster"
    project.save(again)
    assert again.read_bytes() == path.read_bytes()


def test_a_file_from_meshmaster_0_1_is_refused_with_what_to_do(tmp_path):
    path = tmp_path / "old.meshmaster"
    path.write_text(json.dumps({"format": 1, "unit": "centimeter", "current": [], "selection": []}))
    with pytest.raises(ProjectFileError, match="MeshMaster 0.1") as refused:
        Project.open(path)
    assert "export" in str(refused.value) and "STL" in str(refused.value)


def test_a_file_from_a_newer_meshmaster_is_refused(saved):
    project, path = saved
    rewrite(path, lambda data, files: data.update(format=99))
    with pytest.raises(ProjectFileError, match="newer version of MeshMaster"):
        Project.open(path)


def test_a_zip_that_is_not_a_project_is_refused(tmp_path):
    path = tmp_path / "photos.meshmaster"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("holiday.jpg", b"not really")
    with pytest.raises(ProjectFileError, match="not a MeshMaster project"):
        Project.open(path)


def test_a_project_missing_a_model_file_is_refused_as_incomplete(saved):
    project, path = saved
    rewrite(path, lambda data, files: files.pop("models/2.npz"))
    with pytest.raises(ProjectFileError, match="not a complete MeshMaster project"):
        Project.open(path)
