"""Facts for the status bar. Pure functions over the Project, so they are tested without the window."""

BINARY_STL_HEADER_BYTES = 84
BINARY_STL_BYTES_PER_TRIANGLE = 50


def summarize(project, warn_mb=25.0):
    selected = list(project.selection)
    triangles = sum(len(m.mesh.triangles) for m in selected)
    est_mb = None
    if selected:
        est_mb = round((BINARY_STL_HEADER_BYTES + BINARY_STL_BYTES_PER_TRIANGLE * triangles) / 1e6, 2)
    return {
        "unit": project.unit,
        "selected": len(selected),
        "polygons": project.project_polygon_count(),
        "est_mb": est_mb,
        "over_warning": est_mb is not None and est_mb > warn_mb,
    }


def format_status(summary):
    parts = [
        f"Unit: {summary['unit']}",
        f"Selected: {summary['selected']}",
        f"Polygons: {summary['polygons']:,}",
    ]
    if summary["est_mb"] is not None:
        parts.append(f"Est. file size: {summary['est_mb']:.2f} MB")
    return "   ".join(parts)


def watertight_report(project, models):
    """One line per model saying whether its surface is closed. Run on demand only: it is slow on large models."""
    lines = []
    for model in models:
        if project.is_watertight(model):
            lines.append(f"{model.name}: watertight")
        else:
            lines.append(f"{model.name}: NOT watertight (has open or non-manifold edges)")
    return "\n".join(lines)
