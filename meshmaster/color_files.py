"""Writing the export files that carry color: 3MF for printing and GLB for looking at. No Qt in here.

Both take `objects`: a list of (name, models), each one thing in the file. In a 3MF the models of an object are its
parts, which a slicer keeps lined up; in a GLB they are kept together under the object's name.

3MF colors are written as color groups (the 3MF materials extension), one group for each color: that is the form
Bambu Studio reads. OrcaSlicer keeps only one color of a group, so a group never holds more."""
import io
import json
import struct
import zipfile
from xml.sax.saxutils import quoteattr

import numpy as np
from smlibpy import Mesh

from meshmaster import colors
from meshmaster.model import UNIT_TO_CM

NO_COLOR = (211, 211, 211)  # light gray, for a model without a color: left out, a slicer uses its first filament

_CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
_MATERIAL = "http://schemas.microsoft.com/3dmanufacturing/material/2015/02"
_XML = '<?xml version="1.0" encoding="UTF-8"?>\n'
_TYPES = (_XML + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
_RELATIONS = (_XML + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
              'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')


def color_of(model):
    """The (red, green, blue) a model is written in."""
    return tuple(model.color) if model.color else NO_COLOR


def _outward(mesh):
    """The mesh with its surface pointing outward (a mirrored one can be inside out)."""
    return mesh if mesh.volume >= 0 else Mesh(mesh.vertices, mesh.triangles[:, [0, 2, 1]])


def _welded(vertices, triangles):
    """The mesh with each distinct corner once and no triangle that has shrunk to a line: 3MF readers take
    triangles as neighbors only when they share corners by number."""
    rounded = np.round(np.asarray(vertices, dtype=float), 6).astype(np.float32) + 0.0  # to a millionth: 1e-17 is 0
    points, index = np.unique(rounded, axis=0, return_inverse=True)
    triangles = index.reshape(-1)[np.asarray(triangles)]
    a, b, c = triangles.T
    return points, triangles[(a != b) & (b != c) & (a != c)]


def write_3mf(path, objects, unit):
    """Write the objects to a 3MF file, in millimeters whatever the project's `unit`."""
    factor = 10.0 * UNIT_TO_CM[unit]
    groups = {}  # color -> the id of its color group
    for _, models in objects:
        for model in models:
            groups.setdefault(color_of(model), len(groups) + 1)
    out = [_XML, f'<model unit="millimeter" xml:lang="en-US" xmlns="{_CORE}" xmlns:m="{_MATERIAL}">\n',
           ' <metadata name="Application">MeshMaster</metadata>\n <resources>\n']
    out += [f'  <m:colorgroup id="{number}"><m:color color="{colors.hex_of(color).upper()}"/></m:colorgroup>\n'
            for color, number in groups.items()]
    number, build = len(groups), []
    for name, models in objects:
        parts = []
        for model in models:
            number += 1
            points, triangles = _welded(_outward(model.mesh).vertices * factor, _outward(model.mesh).triangles)
            title = name if len(models) == 1 else model.name
            out.append(f'  <object id="{number}" type="model" name={quoteattr(title)} '
                       f'pid="{groups[color_of(model)]}" pindex="0"><mesh><vertices>\n')
            out += ['<vertex x="%.9g" y="%.9g" z="%.9g"/>\n' % tuple(p) for p in points.tolist()]
            out.append('</vertices><triangles>\n')
            out += ['<triangle v1="%d" v2="%d" v3="%d"/>\n' % tuple(t) for t in triangles.tolist()]
            out.append('</triangles></mesh></object>\n')
            parts.append(number)
        if len(parts) > 1:
            number += 1
            out.append(f'  <object id="{number}" type="model" name={quoteattr(name)}><components>'
                       + "".join(f'<component objectid="{part}"/>' for part in parts) + '</components></object>\n')
        build.append(number)
    out.append(' </resources>\n <build>\n' + "".join(f'  <item objectid="{n}"/>\n' for n in build)
               + ' </build>\n</model>\n')
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", _TYPES)
        archive.writestr("_rels/.rels", _RELATIONS)
        archive.writestr("3D/3dmodel.model", "".join(out).encode("utf-8"))
    with open(path, "wb") as stream:
        stream.write(data.getvalue())


def _shaded(mesh):
    """Points, normals and triangles for drawing: smooth over curves, with corners split at sharp edges, as in the
    3D view."""
    import pyvista as pv  # here: slow to import, and only a GLB needs it

    faces = np.hstack([np.full((len(mesh.triangles), 1), 3), mesh.triangles]).ravel()
    drawn = pv.PolyData(np.asarray(mesh.vertices, dtype=float), faces).compute_normals(
        cell_normals=False, feature_angle=30, split_vertices=True)
    normals = np.asarray(drawn.point_data["Normals"], dtype=np.float32)
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = np.where(lengths > 0, normals / np.where(lengths > 0, lengths, 1), np.float32([0, 0, 1]))
    return np.asarray(drawn.points), normals.astype(np.float32), drawn.faces.reshape(-1, 4)[:, 1:]


def _linear(channel):
    """A 0 to 255 color channel as glTF holds it (linear light, 0 to 1)."""
    c = channel / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def write_glb(path, objects, unit):
    """Write the objects to a GLB (binary glTF) file, with their colors and opacity, at their real size."""
    buffer, views, accessors, meshes, materials, nodes, looks = bytearray(), [], [], [], [], [], {}

    def accessor(array, kind, component, target, **limits):
        views.append({"buffer": 0, "byteOffset": len(buffer), "byteLength": array.nbytes, "target": target})
        buffer.extend(array.tobytes())  # every item is 4 bytes, so the next view stays aligned
        accessors.append({"bufferView": len(views) - 1, "componentType": component, "count": len(array),
                          "type": kind, **limits})
        return len(accessors) - 1

    def material(model):
        look = (color_of(model), model.opacity)
        if look not in looks:
            entry = {"pbrMetallicRoughness": {"baseColorFactor": [*map(_linear, look[0]), float(look[1])],
                                              "metallicFactor": 0.0, "roughnessFactor": 0.6}}
            if look[1] < 1:
                entry["alphaMode"] = "BLEND"
            materials.append(entry)
            looks[look] = len(materials) - 1
        return looks[look]

    def node(model, name):
        points, normals, triangles = _shaded(_outward(model.mesh))
        middle = (points.min(axis=0) + points.max(axis=0)) / 2  # points are kept around it, as they have only 7 digits
        points = (points - middle).astype(np.float32)
        meshes.append({"name": name, "primitives": [{
            "attributes": {
                "POSITION": accessor(points, "VEC3", 5126, 34962, min=points.min(axis=0).tolist(),
                                     max=points.max(axis=0).tolist()),
                "NORMAL": accessor(normals, "VEC3", 5126, 34962)},
            "indices": accessor(triangles.astype(np.uint32).ravel(), "SCALAR", 5125, 34963),
            "material": material(model)}]})
        nodes.append({"name": name, "mesh": len(meshes) - 1, "translation": middle.tolist()})
        return len(nodes) - 1

    top = []
    for name, models in objects:
        if len(models) == 1:
            top.append(node(models[0], name))
        else:
            children = [node(model, model.name) for model in models]
            nodes.append({"name": name, "children": children})
            top.append(len(nodes) - 1)
    # glTF is in meters with Y up; MeshMaster has Z up.
    meters, half = UNIT_TO_CM[unit] / 100, 0.5 ** 0.5
    nodes.append({"name": "MeshMaster", "children": top, "rotation": [-half, 0, 0, half], "scale": [meters] * 3})
    document = {"asset": {"version": "2.0", "generator": "MeshMaster"}, "scene": 0,
                "scenes": [{"nodes": [len(nodes) - 1]}], "nodes": nodes, "meshes": meshes, "materials": materials,
                "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(buffer)}]}
    text = json.dumps(document, separators=(",", ":")).encode("utf-8")
    text += b" " * (-len(text) % 4)
    with open(path, "wb") as stream:
        stream.write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(buffer)))
        stream.write(struct.pack("<I4s", len(text), b"JSON") + text)
        stream.write(struct.pack("<I4s", len(buffer), b"BIN\0") + buffer)
