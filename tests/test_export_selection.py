import numpy as np
import pytest

from meshmaster.project import Project
from tests.test_load_export import write_binary_cube, extent


def two_model_project(tmp_path):
    project = Project.new()
    a = tmp_path / "a.stl"
    b = tmp_path / "b.stl"
    write_binary_cube(a, 1.0)
    write_binary_cube(b, 3.0)
    first = project.load_stl(a, unit="centimeter")
    second = project.load_stl(b, unit="centimeter")
    return project, first, second


def test_export_writes_only_the_selected_models(tmp_path):
    project, first, second = two_model_project(tmp_path)
    project.select([second])
    out = tmp_path / "selected.stl"

    project.export_stl(out)

    reloaded = Project.new().load_stl(out, unit="centimeter")
    assert np.allclose(extent(reloaded.triangles), 3.0, atol=1e-4)
    assert len(reloaded.triangles) == 12


def test_export_one_file_per_selected_model(tmp_path):
    project, first, second = two_model_project(tmp_path)
    project.select_all()
    folder = tmp_path / "parts"
    folder.mkdir()

    paths = project.export_selection_separately(folder)

    assert len(paths) == 2
    sizes = sorted(round(extent(Project.new().load_stl(p, unit="centimeter").triangles)[0], 3) for p in paths)
    assert sizes == [1.0, 3.0]


def test_export_with_nothing_selected_is_an_error(tmp_path):
    project, first, second = two_model_project(tmp_path)

    with pytest.raises(ValueError):
        project.export_stl(tmp_path / "none.stl")
