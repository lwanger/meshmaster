from meshmaster.project import Project


def test_new_project_is_empty_at_version_1():
    project = Project.new()

    assert project.version == 1
    assert project.models == []
