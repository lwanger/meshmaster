import numpy as np

from meshmaster.project import Project
from tests.test_load_export import write_binary_cube, extent


def project_with_cube(tmp_path, size=2.0):
    stl = tmp_path / "cube.stl"
    write_binary_cube(stl, size)
    project = Project.new()
    project.load_stl(stl, unit="centimeter")
    return project


def test_default_save_keeps_geometry_of_every_version(tmp_path):
    project = project_with_cube(tmp_path)
    path = tmp_path / "p.meshproj"

    project.save(path)
    project.save(path, keep_previous_geometry=True)
    reopened = Project.open(path)

    assert all(entry["geometry_kept"] for entry in reopened.history)
    assert reopened.version_geometry(2) is not None
    assert reopened.version_geometry(3) is not None


def test_unchecked_save_drops_earlier_geometry_but_keeps_notes(tmp_path):
    project = project_with_cube(tmp_path)
    path = tmp_path / "p.meshproj"
    project.save(path, note="first")
    project.save(path, note="second", keep_previous_geometry=False)
    reopened = Project.open(path)

    assert reopened.history[0]["note"] == "first"
    assert reopened.history[0]["geometry_kept"] is False
    assert reopened.version_geometry(2) is None
    assert reopened.version_geometry(3) is not None
    assert reopened.history[-1]["geometry_kept"] is True


def test_projected_size_matches_the_file_a_save_writes(tmp_path):
    project = project_with_cube(tmp_path)
    path = tmp_path / "p.meshproj"

    estimate = project.projected_save_size(keep_previous_geometry=True)
    project.save(path)

    assert path.stat().st_size == estimate


def test_reopen_restores_models_and_unit(tmp_path):
    project = project_with_cube(tmp_path, size=2.0)
    path = tmp_path / "p.meshproj"
    project.save(path)

    reopened = Project.open(path)

    assert reopened.unit == "centimeter"
    assert len(reopened.models) == 1
    assert np.allclose(extent(reopened.models[0].triangles), 2.0, atol=1e-4)
