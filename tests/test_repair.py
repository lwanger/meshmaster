import numpy as np
import pytest
from smlibpy import Mesh

from meshmaster.project import Model, Project
from meshmaster.repair import main, repair_overlapping_parts, split_shells
from meshmaster.shells import overlapping_shells


def two_overlapping_boxes_in_one_model(name="Finger", offset=0.5):
    box = Project.new().add_shape("box").mesh
    count = len(box.vertices)
    vertices = np.vstack([box.vertices, box.vertices + [offset, 0, 0]])
    triangles = np.vstack([box.triangles, box.triangles + count])
    return Model(Mesh(vertices, triangles), load_unit="millimeter", name=name)


def test_split_shells_gives_one_mesh_per_separate_part():
    model = two_overlapping_boxes_in_one_model()

    shells = split_shells(model.mesh)

    assert len(shells) == 2
    assert all(len(s.triangles) == 12 for s in shells)


def test_repair_merges_overlapping_parts_into_one_watertight_solid():
    project = Project.new()
    model = two_overlapping_boxes_in_one_model()
    project.models.append(model)

    repaired = repair_overlapping_parts(project)

    assert [r.name for r in repaired] == ["Finger"]
    assert overlapping_shells(model.mesh) == []
    assert project.is_watertight(model)


def test_repair_leaves_a_model_without_overlaps_alone():
    project = Project.new()
    box = project.add_shape("box")
    before = box.mesh

    repaired = repair_overlapping_parts(project)

    assert repaired == []
    assert box.mesh is before


def test_the_command_reads_one_file_and_writes_the_repaired_one(tmp_path, capsys):
    project = Project.new()
    project.models.append(two_overlapping_boxes_in_one_model())
    source = tmp_path / "tangled.meshmaster"
    target = tmp_path / "fixed.meshmaster"
    project.save(source)

    status = main([str(source), str(target)])

    assert status == 0
    assert target.exists()
    fixed = Project.open(target)
    assert overlapping_shells(fixed.models[0].mesh) == []
    assert "Finger: merged 2 parts" in capsys.readouterr().out


def test_the_command_refuses_to_overwrite_its_input(tmp_path):
    project = Project.new()
    project.add_shape("box")
    source = tmp_path / "box.meshmaster"
    project.save(source)

    with pytest.raises(SystemExit):
        main([str(source), str(source)])
