"""3MF and GLB exports, which carry names and colors, and the Export box's choices for them."""
import json
import struct
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import pytest

from meshmaster import settings
from meshmaster.file_actions import ExportDialog
from meshmaster.project import Project
from meshmaster.settings import Settings

CORE = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
MATERIAL = "{http://schemas.microsoft.com/3dmanufacturing/material/2015/02}"


def project_with(*names, unit="millimeter", size=(10.0, 20.0, 30.0)):
    project = Project.new()
    project.set_unit(unit)
    for name in names:
        project.add_shape("box", name=name, size=size)
    project.select(project.models)
    return project


class Read3mf:
    """What a 3MF file says: the objects on the bed, and every object by name."""

    def __init__(self, path):
        with zipfile.ZipFile(path) as archive:
            assert {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"} <= set(archive.namelist())
            self.root = ET.fromstring(archive.read("3D/3dmodel.model"))
        self.unit = self.root.get("unit")
        self.colors = {g.get("id"): [c.get("color") for c in g.findall(MATERIAL + "color")]
                       for g in self.root.iter(MATERIAL + "colorgroup")}
        self.by_id = {o.get("id"): o for o in self.root.iter(CORE + "object")}
        self.bed = [self.by_id[i.get("objectid")] for i in self.root.iter(CORE + "item")]

    def parts(self, thing):
        return [self.by_id[c.get("objectid")] for c in thing.iter(CORE + "component")]

    def layout(self):
        """{name on the bed: [names of its parts]}"""
        return {o.get("name"): [p.get("name") for p in self.parts(o)] for o in self.bed}

    def color(self, name):
        thing = next(o for o in self.by_id.values() if o.get("name") == name)
        return self.colors[thing.get("pid")][int(thing.get("pindex"))]

    def mesh(self, thing):
        points = np.array([[float(v.get(a)) for a in "xyz"] for v in thing.iter(CORE + "vertex")])
        triangles = np.array([[int(t.get(a)) for a in ("v1", "v2", "v3")] for t in thing.iter(CORE + "triangle")])
        return points, triangles


def read_glb(path):
    data = path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", data)
    assert (magic, version, length) == (b"glTF", 2, len(data))
    size, kind = struct.unpack_from("<I4s", data, 12)
    assert kind == b"JSON" and size % 4 == 0
    return json.loads(data[20:20 + size])


# ---- 3MF ----------------------------------------------------------------------------------------------

def test_a_3mf_keeps_names_and_colors_and_joins_loose_models_as_one_object(tmp_path):
    project = project_with("Body", "Collar")
    project.set_appearance("Body", color="black")
    project.set_appearance("Collar", color="red")
    project.export_3mf(tmp_path / "Louie.3mf")

    file = Read3mf(tmp_path / "Louie.3mf")
    assert file.layout() == {"Louie": ["Body", "Collar"]}
    assert (file.color("Body"), file.color("Collar")) == ("#141414", "#DC322F")


def test_each_color_is_written_once_in_a_color_group_of_its_own(tmp_path):
    project = project_with("A", "B", "C")
    project.set_appearance(["A", "C"], color="red")
    project.export_3mf(tmp_path / "x.3mf")

    assert sorted(Read3mf(tmp_path / "x.3mf").colors.values()) == [["#D3D3D3"], ["#DC322F"]]


def test_a_model_without_a_color_is_light_gray(tmp_path):
    project_with("Plain").export_3mf(tmp_path / "x.3mf")
    assert Read3mf(tmp_path / "x.3mf").color("Plain") == "#D3D3D3"


def test_each_group_is_an_object_and_the_loose_models_one_more(tmp_path):
    project = project_with("a1", "a2", "b1", "b2", "c", "d")
    project.group(["a1", "a2"], name="Ann")
    project.group(["b1", "b2"], name="Bob")
    project.select(project.models)
    project.export_3mf(tmp_path / "x.3mf")
    assert Read3mf(tmp_path / "x.3mf").layout() == {"Ann": ["a1", "a2"], "Bob": ["b1", "b2"], "c and 1 more": ["c", "d"]}

    project.export_3mf(tmp_path / "y.3mf", together=False)
    assert Read3mf(tmp_path / "y.3mf").layout() == {n: [] for n in ("a1", "a2", "b1", "b2", "c", "d")}


def test_only_the_selected_models_of_a_group_are_written(tmp_path):
    project = project_with("a1", "a2", "a3")
    project.group(["a1", "a2", "a3"], name="Ann")
    project.export_3mf(tmp_path / "x.3mf", on=["a1", "a3"])
    assert Read3mf(tmp_path / "x.3mf").layout() == {"Ann": ["a1", "a3"]}


@pytest.mark.parametrize("unit,factor", [("millimeter", 1), ("centimeter", 10), ("inch", 25.4)])
def test_a_3mf_is_in_millimeters_whatever_the_project_unit(tmp_path, unit, factor):
    project_with("Box", unit=unit, size=(1.0, 2.0, 3.0)).export_3mf(tmp_path / "x.3mf")
    file = Read3mf(tmp_path / "x.3mf")
    points, _ = file.mesh(file.bed[0])
    assert file.unit == "millimeter"
    assert np.ptp(points, axis=0) == pytest.approx([factor, 2 * factor, 3 * factor], rel=1e-6)


@pytest.mark.parametrize("shape", ["box", "sphere", "torus", "cone"])
def test_a_3mf_mesh_is_closed_and_faces_outward_even_when_mirrored(tmp_path, shape):
    project = Project.new()
    model = project.add_shape(shape)
    volume = model.volume
    project.scale(x=-1, on=model)
    project.export_3mf(tmp_path / "x.3mf", on=model)

    file = Read3mf(tmp_path / "x.3mf")
    points, triangles = file.mesh(file.bed[0])
    assert len(np.unique(points, axis=0)) == len(points)
    edges = np.vstack([triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [2, 0]]])
    assert {tuple(e) for e in edges} == {(b, a) for a, b in edges} and len(np.unique(edges, axis=0)) == len(edges)
    a, b, c = (points[triangles[:, i]] for i in range(3))
    assert np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6 == pytest.approx(abs(volume) * 1000, rel=1e-3)


def test_names_with_special_characters_survive(tmp_path):
    name = 'Nose <big> & "red" é'
    project = project_with("x")
    project.rename("x", name)
    project.export_3mf(tmp_path / "x.3mf")
    assert Read3mf(tmp_path / "x.3mf").bed[0].get("name") == name


@pytest.mark.parametrize("call", ["export_3mf", "export_glb"])
def test_nothing_selected_is_refused_and_writes_nothing(tmp_path, call):
    project = project_with("Box")
    project.select([])
    with pytest.raises(ValueError, match="nothing selected"):
        getattr(project, call)(tmp_path / "x")
    assert not (tmp_path / "x").exists()


# ---- GLB ----------------------------------------------------------------------------------------------

def test_a_glb_keeps_names_groups_colors_and_opacity(tmp_path):
    project = project_with("Body", "Glass", "Stand")
    project.set_appearance("Body", color=(255, 0, 0))
    project.set_appearance("Glass", color="white", opacity=0.25)
    project.group(["Body", "Glass"], name="Figure")
    project.select(project.models)
    project.export_glb(tmp_path / "x.glb")

    doc = read_glb(tmp_path / "x.glb")
    nodes = {n["name"]: n for n in doc["nodes"]}
    assert [doc["nodes"][i]["name"] for i in nodes["Figure"]["children"]] == ["Body", "Glass"]

    def look(name):
        return doc["materials"][doc["meshes"][nodes[name]["mesh"]]["primitives"][0]["material"]]

    assert look("Body")["pbrMetallicRoughness"]["baseColorFactor"] == pytest.approx([1, 0, 0, 1])
    assert "alphaMode" not in look("Body")
    assert look("Glass")["pbrMetallicRoughness"]["baseColorFactor"][3] == pytest.approx(0.25)
    assert look("Glass")["alphaMode"] == "BLEND"


def test_a_glb_opens_upright_at_its_real_size(tmp_path):
    import pyvista as pv

    project_with("Box", unit="inch", size=(1.0, 2.0, 3.0)).export_glb(tmp_path / "x.glb")
    b = pv.read(tmp_path / "x.glb").bounds  # meters, Y up
    assert (b[1] - b[0], b[3] - b[2], b[5] - b[4]) == pytest.approx((0.0254, 0.0762, 0.0508), rel=1e-5)


# ---- A file for each ----------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", ["3mf", "glb"])
def test_a_file_for_each_can_be_3mf_or_glb(tmp_path, kind):
    project = project_with("a1", "a2", "c")
    project.group(["a1", "a2"], name="Ann")
    project.select(project.models)
    paths = project.export_selection_separately(tmp_path, file_type=kind)
    assert [p.name for p in paths] == [f"Ann.{kind}", f"c.{kind}"] and all(p.exists() for p in paths)
    if kind == "3mf":
        assert Read3mf(paths[0]).layout() == {"Ann": ["a1", "a2"]}


def test_an_unknown_kind_of_file_is_refused(tmp_path):
    with pytest.raises(ValueError, match="file_type"):
        project_with("a").export_selection_separately(tmp_path, file_type="obj")


# ---- Scripts and the command line ---------------------------------------------------------------------

def test_scripts_can_write_both_but_only_in_their_folder(tmp_path):
    project = project_with("a")
    project.script_folder = tmp_path
    project.run_source("project.select_all()\nproject.export_3mf('a.3mf')\nproject.export_glb('a.glb')")
    assert (tmp_path / "a.3mf").exists() and (tmp_path / "a.glb").exists()
    for call in ("export_3mf", "export_glb"):
        with pytest.raises(Exception, match="outside"):
            project.run_source(f"project.{call}('../b')")


@pytest.mark.parametrize("ending", [".3mf", ".glb"])
def test_save_writes_all_models_by_the_ending(tmp_path, ending):
    from meshmaster import batch
    from meshmaster.__main__ import parse_args

    path = tmp_path / ("all" + ending)
    assert parse_args(["--save", str(path)]).save == [str(path)]
    project = project_with("a", "b")
    project.select([])
    batch.save(project, str(path))
    assert path.exists()


# ---- The Export box -----------------------------------------------------------------------------------

@pytest.fixture
def box_for(make_window, tmp_path):
    def make(project, **changes):
        settings.set_current(Settings(last_export_folder=str(tmp_path), **changes))
        return ExportDialog(make_window(project))

    return make


def choose(box, value):
    box.format_combo.setCurrentIndex(box.format_combo.findData(value))


def test_the_box_starts_on_stl_and_then_on_the_last_choice(box_for):
    assert box_for(project_with("a")).file_type == "stl"
    box = box_for(project_with("a"))
    choose(box, "3mf")
    box.accept()
    assert settings.get().export_format == "3mf"
    assert ExportDialog(box.window_).file_type == "3mf"


def test_the_format_changes_the_options_and_the_ending(box_for, tmp_path):
    box = box_for(project_with("Ann v1.5"))
    for value, together, unit in (("3mf", True, False), ("glb", False, False), ("binary", False, True)):
        choose(box, value)
        assert box.file_edit.text() == str(tmp_path / f"Ann v1.5.{box.file_type}")
        assert box.together_check.isVisibleTo(box) is together
        assert box.unit_combo.isVisibleTo(box) is unit


def test_stl_says_it_drops_colors_only_when_there_are_some(box_for):
    project = project_with("a", "b", "c")
    box = box_for(project)
    assert not box.colors_label.isVisibleTo(box)
    project.set_appearance("a", color="red")
    project.set_appearance("b", color="blue")
    box = box_for(project)
    assert box.colors_label.isVisibleTo(box)
    assert box.colors_label.text() == "STL has no color. Choose 3MF to keep the 2 colors."


def test_the_3mf_preview_lists_the_colors_and_the_size(box_for):
    project = project_with("a", "b", "c", unit="centimeter", size=(1.0, 2.0, 3.0))
    project.set_appearance("a", color="red")
    project.set_appearance("b", color="#123456")
    box = box_for(project)
    choose(box, "3mf")
    text = box.colors_label.text().replace("&nbsp;", " ")
    assert text.startswith("3 colors:") and "red" in text and "#123456" in text and "light gray (no color set)" in text
    assert box.reading_label.text() == "a and 2 more.3mf opens at 10 × 20 × 30 mm. A 3MF file says its own unit."


def test_the_box_writes_what_was_chosen(box_for, tmp_path):
    box = box_for(project_with("a", "b"))
    choose(box, "3mf")
    box.together_check.setChecked(False)
    box.accept()
    assert len(Read3mf(tmp_path / "a and 1 more.3mf").bed) == 2

    box = box_for(project_with("a", "b"))
    choose(box, "glb")
    box.each_file_radio.setChecked(True)
    assert box.file_names() == ["a.glb", "b.glb"]
    box.accept()
    assert (tmp_path / "a.glb").exists() and (tmp_path / "b.glb").exists()
