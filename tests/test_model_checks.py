from meshmaster.project import Project


def test_a_box_is_watertight():
    project = Project.new()
    box = project.add_shape("box")

    assert project.is_watertight(box) is True


def test_polygon_counts_per_model_and_for_the_project():
    project = Project.new()
    project.add_shape("box")
    project.add_shape("sphere", diameter=1)

    assert project.polygon_count(project.models[0]) == 12
    assert project.polygon_count(project.models[1]) > 12
    assert project.project_polygon_count() == sum(project.polygon_count(m) for m in project.models)
