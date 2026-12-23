"""Project files: a zip of project.json and one exact geometry file per model.

Reading gives the pieces a Project is built from; writing takes them from a Project. Project.open and
Project.save are the way in; this module only knows the file."""
import io
import json
import re
import zipfile
from pathlib import Path

import numpy as np
import smlibpy
from smlibpy import Mesh

from meshmaster import solids
from meshmaster.model import Group, Model, Plane, SavedView
from meshmaster.photos import Photo

# Written into every project file; a file with a higher number is from a newer MeshMaster.
# 1: one JSON text file (MeshMaster 0.1). 2: a zip of project.json and one geometry file per model.
FILE_FORMAT = 2


class ProjectFileError(ValueError):
    """A project file that cannot be opened. The message is written for the person opening it."""


def read(path, project):
    """Fill the empty `project` from the file at `path`. Raises ProjectFileError with a message for the person
    opening it when the file is not a project MeshMaster can open."""
    name = Path(path).name
    if not zipfile.is_zipfile(path):
        raise ProjectFileError(_why_not_a_project(path, name))
    try:
        with zipfile.ZipFile(path) as archive:
            if "project.json" not in archive.namelist():
                raise ProjectFileError(f"{name} is not a MeshMaster project.")
            data = json.loads(archive.read("project.json"))
            if not isinstance(data, dict):
                raise ProjectFileError(f"{name} is not a MeshMaster project.")
            if data.get("format", 0) > FILE_FORMAT:
                raise ProjectFileError(f"{name} was saved by a newer version of MeshMaster, "
                                       "so this version cannot open it.")
            _fill(project, data, archive, name)
    except (zipfile.BadZipFile, json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ProjectFileError(f"{name} is not a complete MeshMaster project (damaged: {error}).") from error
    return project


def _fill(project, data, archive, name):
    try:
        project.unit = data["unit"]
        project.models = [_model_from(entry, archive) for entry in data["models"]]
        project.groups = [Group(g["name"], [project.models[i] for i in g["members"]])
                          for g in data.get("groups", [])]
        project.transform_groups = data.get("transform_groups", True)
        project.selection = [project.models[i] for i in data["selection"]]
        project.scripts = data.get("scripts", {})
        project.planes = [plane_from_file(p, i) for i, p in enumerate(data.get("planes", []))]
        for plane, entry in zip(project.planes, data.get("planes", [])):
            if entry.get("photo"):  # older files have none
                plane.photo = _photo_from(entry["photo"], archive)
                plane.locked = bool(entry["photo"].get("locked", False))
        project.views = [_view_from(v) for v in data.get("views", [])]
        project.camera = _view_from({"name": "", **data["camera"]}) if "camera" in data else None
    except ProjectFileError:
        raise
    except (KeyError, IndexError, TypeError, ValueError, OSError, zipfile.BadZipFile) as error:
        raise ProjectFileError(f"{name} is not a complete MeshMaster project "
                               f"(missing or damaged: {error}).") from error


def write(path, project):
    """Write the project's models, groups, names, units, selection, scripts and planes. Undo history is not
    saved. The same project saved twice gives the same bytes."""
    selection = [i for i, m in enumerate(project.models) if any(m is x for x in project.selection)]
    index = {id(m): i for i, m in enumerate(project.models)}
    groups = [{"name": g.name, "members": [index[id(m)] for m in g.members if id(m) in index]}
              for g in project.groups]
    files = {f"models/{i + 1}.npz": model for i, model in enumerate(project.models)}
    exact = {f"models/{i + 1}.npz": solids.known(m.mesh) for i, m in enumerate(project.models)}
    photos = {f"photos/{i + 1}{_photo_suffix(p.photo)}": p for i, p in enumerate(project.planes) if p.photo is not None}
    photo_file = {id(plane): file for file, plane in photos.items()}
    data = {"format": FILE_FORMAT, "app": f"MeshMaster {_app_version()}", "unit": project.unit,
            "models": [{"file": file, "name": m.name, "load_unit": m.load_unit, "hidden": m.hidden,
                        "wireframe": m.wireframe,
                        **({"color": list(m.color)} if m.color is not None else {}),
                        **({"opacity": m.opacity} if m.opacity != 1.0 else {}),
                        **({"solid": file[:-4] + ".brep"} if exact[file] is not None else {})}
                       for file, m in files.items()],
            "selection": selection,
            "scripts": project.scripts, "groups": groups, "transform_groups": project.transform_groups,
            "planes": [{"origin": [float(v) for v in p.origin], "normal": [float(v) for v in p.normal],
                        "name": p.base, "renamed": p.renamed, "hidden": p.hidden, "section": p.section,
                        **({"photo": _photo_data(p, photo_file[id(p)])} if p.photo is not None else {})}
                       for p in project.planes],
            "views": [_view_data(v) for v in project.views]}
    if project.camera is not None:  # the view on screen when saved, to open as it was left
        data["camera"] = {k: v for k, v in _view_data(project.camera).items() if k != "name"}
    with zipfile.ZipFile(path, "w") as archive:
        _write_entry(archive, "project.json", json.dumps(data, indent=1))
        for file, model in files.items():
            _write_entry(archive, file, _geometry_bytes(model))
            if exact[file] is not None:  # the exact shape, as OpenCASCADE BREP text (the same text every time)
                _write_entry(archive, file[:-4] + ".brep", smlibpy.to_brep(exact[file].part))
        for file, plane in photos.items():
            _write_entry(archive, file, plane.photo.data)


def _why_not_a_project(path, name):
    """The message for a file that is not a zip: a project from MeshMaster 0.1, or not a project at all."""
    try:
        data = json.loads(Path(path).read_text())
    except (json.JSONDecodeError, UnicodeDecodeError, OSError):
        return f"{name} is not a MeshMaster project."
    if isinstance(data, dict) and "unit" in data:
        return (f"{name} was saved by MeshMaster 0.1, whose project files this version cannot open. "
                "Open it in MeshMaster 0.1 and export the models as STL, then import them here.")
    return f"{name} is not a MeshMaster project."


def _app_version():
    from meshmaster import __version__  # here, not at the top, so this module loads on its own

    return __version__


def _geometry_bytes(model):
    """A model's exact vertices and triangles, as a NumPy archive."""
    buffer = io.BytesIO()
    np.savez(buffer, vertices=np.asarray(model.mesh.vertices), triangles=np.asarray(model.mesh.triangles))
    return buffer.getvalue()


def _model_from(entry, archive):
    data = np.load(io.BytesIO(archive.read(entry["file"])))
    mesh = Mesh(data["vertices"], data["triangles"])
    if entry.get("solid"):  # the exact shape saved with it: the mesh stays as saved, the solid is remembered
        solids.adopt(smlibpy.from_brep(archive.read(entry["solid"])), mesh)
    # color and opacity are left out of the file when the model has the usual look (and older files lack them)
    return Model(mesh, entry["load_unit"], bool(entry["hidden"]), entry["name"], bool(entry["wireframe"]),
                 color=entry.get("color"), opacity=entry.get("opacity", 1.0))


def _write_entry(archive, name, content):
    """Write one file into the zip with a fixed date, so saving the same project twice gives the same bytes."""
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    archive.writestr(info, content)


def plane_from_file(data, index):
    """A plane from the file: a point and a normal, or the older axis and offset."""
    name = data.get("name") or f"Plane {index + 1}"
    hidden = data.get("hidden", False)
    renamed = data.get("renamed")
    if renamed is None:  # saved before automatic names: a name with its label in brackets was automatic
        match = re.fullmatch(r"(Plane \d+)(?: \(.*\))?", name)
        name, renamed = (match.group(1), False) if match else (name, True)
    if "origin" in data:
        plane = Plane.at(data["origin"], data["normal"], name, hidden, renamed)
    else:
        plane = Plane(data["axis"], data["offset"], name, hidden, renamed)
    plane.section = data.get("section", "off") if data.get("section") in ("off", "front", "back") else "off"
    return plane


def _photo_suffix(photo):
    return ".png" if photo.data.startswith(b"\x89PNG") else ".jpg"


def _photo_data(plane, file):
    photo = plane.photo
    return {"file": file, "pixels": list(photo.pixels), "across": [float(v) for v in photo.across],
            "up": [float(v) for v in photo.up], "width": float(photo.width), "opacity": photo.opacity,
            "stretch": photo.stretch, "locked": plane.locked}


def _photo_from(data, archive):
    return Photo(archive.read(data["file"]), tuple(int(v) for v in data["pixels"]),
                 tuple(float(v) for v in data["across"]), tuple(float(v) for v in data["up"]), float(data["width"]),
                 float(data.get("opacity", 1.0)), float(data.get("stretch", 1.0)))


def _view_data(view):
    return {"name": view.name, "position": list(view.position), "focal_point": list(view.focal_point),
            "view_up": list(view.view_up), "parallel": view.parallel, "parallel_scale": view.parallel_scale,
            "view_angle": view.view_angle}


def _view_from(data):
    return SavedView(str(data["name"]), tuple(float(v) for v in data["position"]),
                     tuple(float(v) for v in data["focal_point"]), tuple(float(v) for v in data["view_up"]),
                     bool(data.get("parallel", False)), float(data.get("parallel_scale", 1.0)),
                     float(data.get("view_angle", 30.0)))
