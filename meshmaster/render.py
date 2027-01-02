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
    texture.SetEdgeClamp(True)  # its edges do not blend with the opposite ones, so pictures side by side show no seam
    texture.SetMipmap(True)  # a large photo drawn small stays smooth
    return surface, texture


def camera_data(view):
    """A SavedView as the plain data render() takes for its camera."""
    data = {"position": [float(v) for v in view.position], "look_at": [float(v) for v in view.focal_point],
            "up": [float(v) for v in view.view_up], "view_angle": float(view.view_angle)}
    if view.parallel:
        data["parallel_scale"] = float(view.parallel_scale)
    return data


def _three_numbers(value):
    try:
        numbers = np.asarray(value, dtype=float)
    except (TypeError, ValueError):
        return False
    return numbers.shape == (3,) and bool(np.isfinite(numbers).all())


def check_camera(camera):
    """Raise ValueError unless camera is what render() takes."""
    known = ("position", "look_at", "up", "view_angle", "parallel_scale")
    if not isinstance(camera, dict):
        raise ValueError("camera must be a dict with position, look_at and up")
    unknown = [str(key) for key in camera if key not in known]
    if unknown:
        raise ValueError(f"camera has no {', '.join(unknown)}; it takes {', '.join(known)}")
    for name in known[:3]:
        if not _three_numbers(camera.get(name)):
            raise ValueError(f"camera needs {name}: three numbers (x, y, z)")
    look = np.subtract(camera["look_at"], camera["position"]).astype(float)
    up = np.asarray(camera["up"], dtype=float)
    if np.linalg.norm(np.cross(look, up)) <= 1e-9 * np.linalg.norm(look) * np.linalg.norm(up):
        raise ValueError("camera: position and look_at must differ, and up must not point along the line between them")
    for name, largest, words in (("view_angle", 180, "between 0 and 180 degrees"),
                                 ("parallel_scale", float("inf"), "above 0")):
        value = camera.get(name, 30)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value < largest:
            raise ValueError(f"camera: {name} must be a number {words}")


def _place_camera(plotter, camera, perspective):
    plotter.camera_position = [tuple(camera["position"]), tuple(camera["look_at"]), tuple(camera["up"])]
    angle = float(camera.get("view_angle", 30.0))
    plotter.camera.view_angle = angle
    if "parallel_scale" in camera or not perspective:
        away = float(np.linalg.norm(np.subtract(camera["position"], camera["look_at"])))
        plotter.enable_parallel_projection()
        plotter.camera.parallel_scale = float(camera.get("parallel_scale", away * np.tan(np.radians(angle) / 2)))
    plotter.renderer.ResetCameraClippingRange()


def _draw(plotter, models, view, photo_planes=(), perspective=True, camera=None):
    """Put the models and photos in the plotter (or its active sub-picture), seen from view, or by camera."""
    import pyvista as pv

    plotter.set_background("white")
    for index, model in enumerate(models):
        faces = np.hstack([np.full((len(model.mesh.triangles), 1), 3), np.asarray(model.mesh.triangles)])
        surface = pv.PolyData(np.asarray(model.mesh.vertices, dtype=float), faces.ravel())
        color = model.color if model.color is not None else COLORS[index % len(COLORS)]  # its own, if it has one
        plotter.add_mesh(surface, color=[c / 255 for c in color], opacity=model.opacity, smooth_shading=False,
                         show_edges=False, style="wireframe" if model.wireframe else "surface")
    if camera is not None:
        for plane in photo_planes:
            surface, texture = photo_surface(plane)
            plotter.add_mesh(surface, texture=texture, opacity=plane.photo.opacity, lighting=False)
        _place_camera(plotter, camera, perspective)
        return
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


def render(models, path, view="iso", size=(800, 600), photo_planes=(), perspective=True, camera=None):
    """Write a PNG of the models seen from `view` to `path`, each in the color set on it or else one per model
    in turn, and of the photos on photo_planes. view "sheet" draws four views (iso, front, top, right) in one
    picture. camera (see camera_data) draws from exactly there instead of from a view."""
    import pyvista as pv

    if camera is not None:
        check_camera(camera)
        view = "camera"
    elif view != "sheet" and view not in VIEWS:
        raise ValueError(f"view must be one of {', '.join(VIEWS)} or sheet, not {view!r}")
    if not models and not photo_planes:
        raise ValueError("there is nothing to draw: the project has no shown models")
    sheet = view == "sheet"
    plotter = pv.Plotter(off_screen=True, window_size=list(size), shape=(2, 2) if sheet else (1, 1))
    try:
        for index, name in enumerate(SHEET_VIEWS if sheet else (view,)):
            if sheet:
                plotter.subplot(index // 2, index % 2)
            _draw(plotter, models, name, photo_planes, perspective, camera)
        plotter.screenshot(str(path))
    finally:
        plotter.close()


ORBIT_PIXELS = 300_000_000  # the most a turning picture may hold, over all its frames
ORBIT_STEPS = 720  # the most different pictures in one
AXES = {"x": 0, "y": 1, "z": 2}


class Stopped(Exception):
    """The person pressed Cancel while a turning picture was being drawn."""


def _number(value, whole=False):
    return not isinstance(value, bool) and isinstance(value, int if whole else (int, float)) and np.isfinite(value)


def orbit_plan(degrees=360.0, seconds=5.0, fps=12, back_and_forth=False, loop=True, centered=False):
    """(angles, order, durations): the turns in degrees to draw, which of them each frame shows, and for how many
    milliseconds. `seconds` is the time for a full 360, so half a turn takes half as long. With centered, the turns
    go from half of degrees before the start to half of it after."""
    if not _number(degrees) or not 1 <= degrees <= 3600:
        raise ValueError("degrees must be from 1 to 3600 (ten times around)")
    if not _number(seconds) or not .2 <= seconds <= 120:
        raise ValueError("seconds, the time for one full rotation, must be from 0.2 to 120")
    if not _number(fps) or not 1 <= fps <= 50:
        raise ValueError("fps must be from 1 to 50 frames a second")
    sweep = seconds * degrees / 360
    steps = max(2, round(sweep * fps))
    comes_round = degrees % 360 == 0 and not back_and_forth  # it ends where it began
    if comes_round:
        once = max(2, round(seconds * fps))  # each time around shows the same pictures
        angles = [360 * k / once for k in range(once)]
        order = list(range(once)) * round(degrees / 360) + ([] if loop else [0])
        steps = len(order) - (0 if loop else 1)
    else:
        angles = [degrees * k / steps for k in range(steps + 1)]
        order = list(range(steps + 1))
        if back_and_forth:
            order += list(range(steps - 1, 0 if loop else -1, -1))
    if len(angles) > ORBIT_STEPS:
        raise ValueError(f"that needs {len(angles)} different pictures, and {ORBIT_STEPS} is the most: "
                         "use fewer degrees, fewer seconds or fewer frames a second")
    if centered:
        angles = [angle - degrees / 2 for angle in angles]
    each = sweep / steps
    ends = [round(100 * each * k) * 10 for k in range(len(order) + 1)]  # a GIF counts in 1/100 s
    return angles, order, [max(20, b - a) for a, b in zip(ends, ends[1:])]


def _fitted(points, view, size):
    """A camera in the direction of view from which everything in points stays in the picture however it turns."""
    points = np.vstack(points)
    center = (points.max(axis=0) + points.min(axis=0)) / 2
    radius = max(float(np.linalg.norm(points - center, axis=1).max()), 1e-9)
    half = np.radians(15.0)  # half of the view angle, which is measured up and down
    half = min(half, np.arctan(np.tan(half) * size[0] / size[1]))  # a narrow picture sees less from side to side
    direction, up = VIEWS[view]
    away = np.asarray(direction) / np.linalg.norm(direction) * radius / np.sin(half) * 1.02
    return {"position": (center + away).tolist(), "look_at": center.tolist(), "up": list(up)}


def _turned(camera, axis, degrees):
    """The camera moved around the line along axis through the place it looks at."""
    c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    i, j = (AXES[axis] + 1) % 3, (AXES[axis] + 2) % 3
    turn = np.eye(3)
    turn[i, i], turn[i, j], turn[j, i], turn[j, j] = c, -s, s, c
    middle = np.asarray(camera["look_at"], dtype=float)
    return {**camera, "position": tuple(middle + turn @ (np.asarray(camera["position"], dtype=float) - middle)),
            "up": tuple(turn @ np.asarray(camera["up"], dtype=float))}


class Turntable:
    """Draws the models from a camera carried around them, one picture at a time: for a turning picture, and for the
    preview of one. Close it when done."""

    def __init__(self, models, size, photo_planes=()):
        import pyvista as pv

        if not models and not photo_planes:
            raise ValueError("there is nothing to draw: the project has no shown models")
        self._points = ([np.asarray(m.mesh.vertices, dtype=float) for m in models]
                        or [plane.extent_points for plane in photo_planes])  # photos around the models do not count
        self.size = tuple(size)
        self.plotter = pv.Plotter(off_screen=True, window_size=[2 * n for n in size])  # drawn double, then halved: smooth edges
        _draw(self.plotter, models, None, photo_planes, camera=self.start("iso"))

    def start(self, view):
        """The camera that sees all the models from view, however they turn."""
        return _fitted(self._points, view, self.size)

    def resize(self, size):
        self.size = tuple(size)
        self.plotter.window_size = [2 * n for n in size]

    def _shot(self, color):
        from PIL import Image

        self.plotter.set_background([c / 255 for c in color])
        self.plotter.render()  # without this every picture shows the first view
        return Image.fromarray(self.plotter.screenshot(return_img=True)).resize(self.size, Image.Resampling.LANCZOS)

    def picture(self, camera, axis, angle, clockwise, background):
        """(the picture, where it shows only background) with the models turned by angle in degrees."""
        # The camera goes one way, so the models are seen to turn the other way.
        _place_camera(self.plotter, _turned(camera, axis, angle if clockwise else -angle), True)
        plain = (255, 255, 255) if background is None else tuple(background)
        drawn = self._shot(plain)
        if background is not None:
            return drawn, (np.asarray(drawn) == plain).all(axis=2)
        # How much of the background comes through is how much a pixel changes from white to black behind it.
        through = np.asarray(drawn).astype(int).sum(axis=2) - np.asarray(self._shot((0, 0, 0))).astype(int).sum(axis=2)
        return drawn, through > .75 * 765

    def close(self):
        self.plotter.close()


def _even_colors(image):
    """A picture with the colors of image, in which a color that fills much of it counts for less than it did, so that a
    large sky does not take nearly all the colors of a GIF."""
    from PIL import Image

    values, counts = np.unique(np.asarray(image).reshape(-1, 3), axis=0, return_counts=True)
    groups, which = np.unique(values // 8, axis=0, return_inverse=True)  # colors that look alike count together
    together = np.bincount(which.ravel(), weights=counts)[which.ravel()]
    share = counts / np.sqrt(together)
    repeats = np.maximum(1, np.round(share * min(1.0, 400_000 / share.sum()))).astype(int)
    return Image.fromarray(np.repeat(values, repeats, axis=0)[None].astype(np.uint8))


def render_orbit(models, path, axis="z", degrees=360.0, seconds=5.0, fps=12, clockwise=True, back_and_forth=False,
                 loop=True, size=(600, 450), background=(255, 255, 255), view="iso", camera=None, photo_planes=(),
                 centered=False, progress=None):
    """Write an animated GIF in which the models turn. `background` is (red, green, blue), or None for a
    see-through one. camera (see camera_data) is where it starts, or else `view`, with everything in the picture;
    with centered that is the middle of the turn instead. progress(done, total) is called before each picture; when
    it returns False, Stopped is raised and nothing is written."""
    from PIL import Image

    if not str(path).lower().endswith(".gif"):
        raise ValueError("a turning picture is a GIF, so its name must end in .gif")
    if axis not in AXES:
        raise ValueError(f'axis must be "x", "y" or "z", not {axis!r}')
    if len(size) != 2 or any(not _number(n, whole=True) or n < 1 for n in size):
        raise ValueError("size must be (width, height) in whole pixels")
    angles, order, durations = orbit_plan(degrees, seconds, fps, back_and_forth, loop, centered)
    if len(order) * size[0] * size[1] > ORBIT_PIXELS:
        raise ValueError("that turning picture is too large: use a smaller size, or fewer seconds or frames a second")
    if camera is not None:
        check_camera(camera)
    elif view not in VIEWS:
        raise ValueError(f"view must be one of {', '.join(VIEWS)}, not {view!r}")
    small = tuple(size)
    plain = (255, 255, 255) if background is None else tuple(background)
    samples = range(0, len(angles), max(1, len(angles) // 8))
    total = len(samples) + len(angles)
    table = Turntable(models, small, photo_planes)
    try:
        camera = camera or table.start(view)

        def picture(index, done):
            if progress is not None and progress(done, total) is False:
                raise Stopped
            return table.picture(camera, axis, angles[index], clockwise, background)

        # One set of colors for all the frames, taken from a few of them, so that no color flickers.
        sheet = Image.new("RGB", (small[0], small[1] * len(samples)), plain)
        for k, index in enumerate(samples):
            sheet.paste(picture(index, k)[0], (0, k * small[1]))
        palette = _even_colors(sheet).quantize(255, dither=Image.Dither.NONE)
        found = (palette.getpalette() + [0] * 765)[:765]
        palette.putpalette(found + found[:3])  # the last number is kept for the background

        def with_palette(drawn, empty):
            numbers = np.array(drawn.quantize(palette=palette, dither=Image.Dither.NONE))
            numbers[numbers == 255] = 0
            numbers[empty] = 255
            result = Image.fromarray(numbers)
            result.putpalette(found + list(plain))
            return result

        drawn = [with_palette(*picture(index, len(samples) + index)) for index in range(len(angles))]
    finally:
        table.close()
    extra = {"loop": 0} if loop else {}  # without the word it plays once
    if background is None:
        extra |= {"transparency": 255, "disposal": 2}  # each frame is cleared before the next
    frames = [drawn[index] for index in order]
    frames[0].save(str(path), save_all=True, append_images=frames[1:], optimize=False, duration=durations, **extra)


SAMPLE = 300  # pixels along the longer side of a sample


def orbit_sample_bytes(models, size, **start):
    """What one frame takes in a small turning picture of the same shape as size, to judge a large one by."""
    import tempfile
    from pathlib import Path

    small = tuple(max(1, round(n * SAMPLE / max(size))) for n in size)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "sample.gif"
        render_orbit(models, path, seconds=1, fps=6, size=small, **start)
        return path.stat().st_size / 6


def estimate_orbit_bytes(sample, size, pictures):
    """About how large a turning picture will be, from orbit_sample_bytes."""
    return sample * pictures * (max(size) / SAMPLE) ** 1.6  # twice as wide is less than four times the bytes
