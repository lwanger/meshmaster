import struct

import numpy as np

from meshmaster.project import Project


def write_binary_cube(path, size):
    v = np.array([[0, 0, 0], [size, 0, 0], [size, size, 0], [0, size, 0],
                  [0, 0, size], [size, 0, size], [size, size, size], [0, size, size]], dtype="<f4")
    faces = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
             (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    with open(path, "wb") as fh:
        fh.write(b"\0" * 80)
        fh.write(struct.pack("<I", len(faces)))
        for a, b, c in faces:
            fh.write(struct.pack("<3f", 0, 0, 0))
            for idx in (a, b, c):
                fh.write(struct.pack("<3f", *v[idx]))
            fh.write(b"\0\0")


def extent(triangles):
    pts = triangles.reshape(-1, 3)
    return pts.max(axis=0) - pts.min(axis=0)


def test_inch_stl_is_converted_to_project_centimeters(tmp_path):
    stl = tmp_path / "cube_in.stl"
    write_binary_cube(stl, 1.0)

    project = Project.new()
    model = project.load_stl(stl, unit="inch")

    assert np.allclose(extent(model.triangles), 2.54, atol=1e-4)


def test_export_writes_binary_stl_of_the_project(tmp_path):
    stl = tmp_path / "cube_cm.stl"
    write_binary_cube(stl, 2.0)
    project = Project.new()
    project.load_stl(stl, unit="centimeter")
    out = tmp_path / "out.stl"

    project.select_all()
    project.export_stl(out)

    data = out.read_bytes()
    assert len(data) == 84 + 50 * 12
    assert int.from_bytes(data[80:84], "little") == 12


def test_export_round_trip_keeps_geometry(tmp_path):
    stl = tmp_path / "cube_cm.stl"
    write_binary_cube(stl, 2.0)
    project = Project.new()
    project.load_stl(stl, unit="centimeter")
    out = tmp_path / "out.stl"
    project.select_all()
    project.export_stl(out)

    reloaded = Project.new()
    model = reloaded.load_stl(out, unit="centimeter")

    assert np.allclose(extent(model.triangles), 2.0, atol=1e-4)


def test_text_export_option(tmp_path):
    stl = tmp_path / "cube_cm.stl"
    write_binary_cube(stl, 2.0)
    project = Project.new()
    project.load_stl(stl, unit="centimeter")
    out = tmp_path / "out_text.stl"

    project.select_all()
    project.export_stl(out, binary=False)

    assert out.read_bytes().startswith(b"solid")
