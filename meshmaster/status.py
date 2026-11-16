"""Facts for the status bar. Pure functions over the Project, so they are tested without the window."""

from meshmaster import settings, theme

BINARY_STL_HEADER_BYTES = 84
BINARY_STL_BYTES_PER_TRIANGLE = 50
TEXT_STL_BYTES_PER_TRIANGLE = 250  # about; a text STL writes a normal and three vertices as decimal numbers


def estimate_stl_bytes(triangles, binary=True):
    """About how many bytes an STL file of this many triangles takes."""
    per_triangle = BINARY_STL_BYTES_PER_TRIANGLE if binary else TEXT_STL_BYTES_PER_TRIANGLE
    return BINARY_STL_HEADER_BYTES + per_triangle * triangles


def summarize(project, warn_mb=25.0):
    selected = list(project.selection)
    triangles = sum(len(m.mesh.triangles) for m in selected)
    est_mb = None
    if selected:
        est_mb = round(estimate_stl_bytes(triangles) / 1e6, 2)
    return {
        "unit": project.unit,
        "models": len(selected),
        "triangles": triangles,
        "faces": len(project.face_selection),
        "corners": len(project.vertex_selection),
        "planes": len(project.plane_selection),
        "est_mb": est_mb,
        "over_warning": est_mb is not None and est_mb > warn_mb,
    }


UNIT_SHORT = {"millimeter": "mm", "centimeter": "cm", "inch": "in"}
UNIT_NAMES = {"millimeter": "Millimeters", "centimeter": "Centimeters", "inch": "Inches"}  # for menus and boxes
MEASURE_WIDTH_SAMPLE = "Angle 180.0°   Minimum 999.99 cm   Maximum 999.99 cm   Center to center 999.99 cm"


def measure_status(measurement, unit):
    """The readings for the status line, each in its color, labeled and in the project unit."""
    if measurement is None:
        return ""
    angle_decimals, length_decimals = settings.get().angle_decimals, settings.get().length_decimals
    readings = [("Angle", f"{measurement.angle:.{angle_decimals}f}°", theme.current.measure_angle)]
    readings += [(d.label, f"{d.value:.{length_decimals}f} {unit}", d.color) for d in measurement.distances]
    return "&nbsp;&nbsp;&nbsp;".join(
        f'<span style="color:{color}; font-weight:600;">{label} {text}</span>'
        for label, text, color in readings)


def _count(number, word):
    return f"{number} {word}" if number == 1 else f"{number} {word}s"


def format_status(summary):
    """The selection summary for the right of the status line, e.g. "2 models · 1,036 triangles · 0.05 MB as STL"."""
    parts = []
    if summary["models"]:
        parts += [_count(summary["models"], "model"), f"{summary['triangles']:,} triangles",
                  f"{summary['est_mb']:.2f} MB as STL"]
    for key, word in (("faces", "face"), ("corners", "corner"), ("planes", "plane")):
        if summary[key]:
            parts.append(_count(summary[key], word))
    return " · ".join(parts) if parts else "Nothing selected"


def watertight_report(project, models):
    """One line per model saying whether its surface is closed. Run on demand only: it is slow on large models."""
    lines = []
    for model in models:
        if project.is_watertight(model):
            lines.append(f"{model.name}: watertight")
        else:
            lines.append(f"{model.name}: NOT watertight (has open or non-manifold edges)")
    return "\n".join(lines)
