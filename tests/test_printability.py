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


def test_separate_models_do_not_touch():
    project = Project.new()
    a = project.add_shape("box")
    b = project.add_shape("box")
    project.select([b])
    project.translate(x=5.0)

    assert project.touches_or_overlaps(a, b) is False


def test_models_sharing_a_face_touch():
    project = Project.new()
    a = project.add_shape("box")
    b = project.add_shape("box")
    project.select([b])
    project.translate(x=1.0)

    assert project.touches_or_overlaps(a, b) is True


def test_overlapping_models_overlap():
    project = Project.new()
    a = project.add_shape("box", size=(2, 2, 2))
    b = project.add_shape("box", size=(2, 2, 2))
    project.select([b])
    project.translate(x=1.0)

    assert project.touches_or_overlaps(a, b) is True
    assert project.overlaps(a, b) is True
