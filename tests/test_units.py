import numpy as np
import pytest

from meshmaster.project import Project
from tests.test_load_export import write_binary_cube, extent


def test_project_unit_can_be_set_to_centimeter_millimeter_or_inch():
    project = Project.new()

    project.set_unit("millimeter")
    assert project.unit == "millimeter"

    project.set_unit("inch")
    assert project.unit == "inch"

    with pytest.raises(ValueError):
        project.set_unit("furlong")


def test_changing_project_unit_rescales_models_and_keeps_physical_size(tmp_path):
    stl = tmp_path / "cube.stl"
    write_binary_cube(stl, 2.0)
    project = Project.new()
    model = project.load_stl(stl, unit="centimeter")

    project.set_unit("millimeter")

    assert np.allclose(extent(model.triangles), 20.0, atol=1e-4)


def test_model_load_unit_can_be_changed_after_import(tmp_path):
    stl = tmp_path / "cube.stl"
    write_binary_cube(stl, 1.0)
    project = Project.new()
    model = project.load_stl(stl, unit="inch")
    assert np.allclose(extent(model.triangles), 2.54, atol=1e-4)

    project.set_load_unit(model, "centimeter")

    assert model.load_unit == "centimeter"
    assert np.allclose(extent(model.triangles), 1.0, atol=1e-4)


def test_model_load_unit_is_kept_when_the_project_is_reopened(tmp_path):
    stl = tmp_path / "cube.stl"
    write_binary_cube(stl, 1.0)
    project = Project.new()
    project.load_stl(stl, unit="inch")
    path = tmp_path / "p.meshproj"
    project.save(path)

    reopened = Project.open(path)

    assert reopened.models[0].load_unit == "inch"
