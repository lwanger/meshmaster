from meshmaster.__main__ import demo_project


def test_the_demo_project_has_a_box_a_sphere_and_a_teapot():
    project = demo_project()

    assert [m.name for m in project.models] == ["Box 1", "Sphere 1", "Teapot 1"]
