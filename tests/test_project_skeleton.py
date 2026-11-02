from meshmaster.project import Project


def test_new_project_is_empty_at_version_1():
    project = Project.new()

    assert project.version == 1
    assert project.models == []


def test_each_save_increases_version_by_one(tmp_path):
    project = Project.new()
    path = tmp_path / "skeleton.meshproj"

    project.save(path)
    assert project.version == 2

    project.save(path)
    assert project.version == 3
