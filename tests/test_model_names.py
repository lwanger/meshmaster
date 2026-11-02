import struct

from meshmaster.project import Project


def write_binary_cube(path, size):
    tris = [
        [(0, 0, 0), (size, 0, 0), (size, size, 0)],
        [(0, 0, 0), (size, size, 0), (0, size, 0)],
    ]
    with open(path, "wb") as f:
        f.write(b"\0" * 80)
        f.write(struct.pack("<I", len(tris)))
        for tri in tris:
            f.write(struct.pack("<3f", 0, 0, 1))
            for v in tri:
                f.write(struct.pack("<3f", *v))
            f.write(b"\0\0")


def test_a_new_shape_is_named_after_its_kind_and_number():
    project = Project.new()

    first = project.add_shape("box")
    second = project.add_shape("box")
    sphere = project.add_shape("sphere")

    assert first.name == "Box 1"
    assert second.name == "Box 2"
    assert sphere.name == "Sphere 1"


def test_a_loaded_model_is_named_after_its_file(tmp_path):
    path = tmp_path / "part.stl"
    write_binary_cube(path, 2)
    project = Project.new()

    model = project.load_stl(path, "centimeter")

    assert model.name == "part"


def test_names_survive_save_and_reopen(tmp_path):
    project = Project.new()
    project.add_shape("box")
    project.add_shape("teapot")
    path = tmp_path / "project.mmproj"
    project.save(path)

    reopened = Project.open(path)

    assert [m.name for m in reopened.models] == ["Box 1", "Teapot 1"]


def test_a_model_without_a_stored_name_gets_a_default_name(tmp_path):
    project = Project.new()
    project.add_shape("box")
    path = tmp_path / "project.mmproj"
    project.save(path)

    reopened = Project.open(path)

    assert reopened.models[0].name
