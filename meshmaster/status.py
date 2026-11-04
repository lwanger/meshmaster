"""Facts for the status bar. Pure functions over the Project, so they are tested without the window."""

BINARY_STL_HEADER_BYTES = 84
BINARY_STL_BYTES_PER_TRIANGLE = 50


def summarize(project, warn_mb=25.0):
    selected = list(project.selection)
    triangles = sum(len(m.mesh.triangles) for m in selected)
    est_mb = None
    watertight = None
    if selected:
        est_mb = round((BINARY_STL_HEADER_BYTES + BINARY_STL_BYTES_PER_TRIANGLE * triangles) / 1e6, 2)
        watertight = all(project.is_watertight(m) for m in selected)
    return {
        "unit": project.unit,
        "selected": len(selected),
        "polygons": project.project_polygon_count(),
        "watertight": watertight,
        "est_mb": est_mb,
        "over_warning": est_mb is not None and est_mb > warn_mb,
    }


def format_status(summary):
    parts = [
        f"Unit: {summary['unit']}",
        f"Selected: {summary['selected']}",
        f"Polygons: {summary['polygons']:,}",
    ]
    if summary["watertight"] is not None:
        parts.append(f"Watertight: {'yes' if summary['watertight'] else 'no'}")
    if summary["est_mb"] is not None:
        parts.append(f"Est. file size: {summary['est_mb']:.2f} MB")
    return "   ".join(parts)
