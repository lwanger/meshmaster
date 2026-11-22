"""A picture of a project, drawn off screen (no window, no Qt): how an assistant sees what it made."""
import numpy as np

VIEWS = {  # name: (direction the camera looks from, up)
    "iso": ((1.0, -1.0, 0.8), (0, 0, 1)),
    "front": ((0.0, -1.0, 0.0), (0, 0, 1)),
    "back": ((0.0, 1.0, 0.0), (0, 0, 1)),
    "left": ((-1.0, 0.0, 0.0), (0, 0, 1)),
    "right": ((1.0, 0.0, 0.0), (0, 0, 1)),
    "top": ((0.0, 0.0, 1.0), (0, 1, 0)),
    "bottom": ((0.0, 0.0, -1.0), (0, -1, 0)),
}
COLORS = ((143, 163, 184), (217, 146, 59), (106, 165, 106), (184, 104, 168), (201, 192, 74), (79, 168, 179),
          (194, 95, 95), (127, 120, 196))  # red, green, blue, one per model in turn


def render(models, path, view="iso", size=(800, 600)):
    """Write a PNG of the models (each with its own color, edges outlined) seen from `view` to `path`."""
    import pyvista as pv

    if view not in VIEWS:
        raise ValueError(f"view must be one of {', '.join(VIEWS)}, not {view!r}")
    if not models:
        raise ValueError("there is nothing to draw: the project has no shown models")
    plotter = pv.Plotter(off_screen=True, window_size=list(size))
    try:
        plotter.set_background("white")
        for index, model in enumerate(models):
            faces = np.hstack([np.full((len(model.mesh.triangles), 1), 3), np.asarray(model.mesh.triangles)])
            surface = pv.PolyData(np.asarray(model.mesh.vertices, dtype=float), faces.ravel())
            plotter.add_mesh(surface, color=[c / 255 for c in COLORS[index % len(COLORS)]], smooth_shading=False, show_edges=False,
                             style="wireframe" if model.wireframe else "surface")
        direction, up = VIEWS[view]
        points = np.vstack([np.asarray(m.mesh.vertices, dtype=float) for m in models])
        center = (points.max(axis=0) + points.min(axis=0)) / 2
        radius = max(float(np.linalg.norm(points.max(axis=0) - points.min(axis=0))) / 2, 1e-9)
        unit = np.asarray(direction, dtype=float) / np.linalg.norm(direction)
        plotter.camera_position = [tuple(center + unit * radius * 4), tuple(center), up]
        plotter.reset_camera()
        plotter.screenshot(str(path))
    finally:
        plotter.close()
