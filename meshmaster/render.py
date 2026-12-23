"""A picture of a project, drawn off screen (no window, no Qt): how an assistant sees what it made."""
import numpy as np

VIEWS = {  # name: (direction the camera looks from, up)
    "iso": ((1.0, -1.0, 0.8), (0, 0, 1)),
    "front": ((0.0, -1.0, 0.0), (0, 0, 1)),
    "back": ((0.0, 1.0, 0.0), (0, 0, 1)),
    "left": ((-1.0, 0.0, 0.0), (0, 0, 1)),
    "right": ((1.0, 0.0, 0.0), (0, 0, 1)),
    "top": ((0.0, 0.0, 1.0), (0, 1, 0)),
    "bottom": ((0.0, 0.0, -1.0), (0, 1, 0)),
}
COLORS = ((143, 163, 184), (217, 146, 59), (106, 165, 106), (184, 104, 168), (201, 192, 74), (79, 168, 179),
          (194, 95, 95), (127, 120, 196))  # red, green, blue, one per model in turn


SHEET_VIEWS = ("iso", "front", "top", "right")  # a contact sheet: these four, two by two


def photo_surface(plane):
    """(polydata, texture) that show the photo on a plane: one rectangle with the picture on it."""
    import pyvista as pv

    surface = pv.PolyData(plane.photo.corners(plane.origin), np.array([4, 0, 1, 2, 3]))
    surface.active_texture_coordinates = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
    texture = pv.Texture(plane.photo.image())
    texture.SetInterpolate(True)
    texture.SetMipmap(True)  # a large photo drawn small stays smooth
    return surface, texture


def _draw(plotter, models, view, photo_planes=(), perspective=True):
    """Put the models and photos in the plotter (or its active sub-picture), seen from view."""
    import pyvista as pv

    plotter.set_background("white")
    for index, model in enumerate(models):
        faces = np.hstack([np.full((len(model.mesh.triangles), 1), 3), np.asarray(model.mesh.triangles)])
        surface = pv.PolyData(np.asarray(model.mesh.vertices, dtype=float), faces.ravel())
        color = model.color if model.color is not None else COLORS[index % len(COLORS)]  # its own, if it has one
        plotter.add_mesh(surface, color=[c / 255 for c in color], opacity=model.opacity, smooth_shading=False,
                         show_edges=False, style="wireframe" if model.wireframe else "surface")
    direction, up = VIEWS[view]
    points = [np.asarray(m.mesh.vertices, dtype=float) for m in models]
    for plane in photo_planes:
        if abs(float(np.dot(plane.normal, direction))) < 1e-3:
            continue  # edge-on: nothing to see, and it would only make the view zoom out
        surface, texture = photo_surface(plane)
        plotter.add_mesh(surface, texture=texture, opacity=plane.photo.opacity, lighting=False)
        points.append(plane.extent_points)
    if not points:
        return
    points = np.vstack(points)
    center = (points.max(axis=0) + points.min(axis=0)) / 2
    radius = max(float(np.linalg.norm(points.max(axis=0) - points.min(axis=0))) / 2, 1e-9)
    unit = np.asarray(direction, dtype=float) / np.linalg.norm(direction)
    plotter.camera_position = [tuple(center + unit * radius * 4), tuple(center), up]
    if not perspective:
        plotter.enable_parallel_projection()
    plotter.reset_camera()


def render(models, path, view="iso", size=(800, 600), photo_planes=(), perspective=True):
    """Write a PNG of the models seen from `view` to `path`, each in the color set on it or else one per model
    in turn, and of the photos on photo_planes. view "sheet" draws four views (iso, front, top, right) in one
    picture."""
    import pyvista as pv

    if view != "sheet" and view not in VIEWS:
        raise ValueError(f"view must be one of {', '.join(VIEWS)} or sheet, not {view!r}")
    if not models and not photo_planes:
        raise ValueError("there is nothing to draw: the project has no shown models")
    sheet = view == "sheet"
    plotter = pv.Plotter(off_screen=True, window_size=list(size), shape=(2, 2) if sheet else (1, 1))
    try:
        for index, name in enumerate(SHEET_VIEWS if sheet else (view,)):
            if sheet:
                plotter.subplot(index // 2, index % 2)
            _draw(plotter, models, name, photo_planes, perspective)
        plotter.screenshot(str(path))
    finally:
        plotter.close()
