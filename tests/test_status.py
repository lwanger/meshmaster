from meshmaster.project import Project
from meshmaster.status import format_status, summarize


def test_the_summary_for_nothing_selected_has_no_size_or_watertight_value():
    project = Project.new()
    project.add_shape("box")
    project.select([])

    summary = summarize(project)

    assert summary["selected"] == 0
    assert summary["polygons"] == 12
    assert summary["watertight"] is None
    assert summary["est_mb"] is None


def test_the_estimated_size_of_the_teapot_matches_its_binary_stl_size():
    project = Project.new()
    teapot = project.add_shape("teapot")
    project.select([teapot])

    summary = summarize(project)

    # 84-byte header plus 50 bytes per triangle is the size of the binary STL the export writes.
    assert summary["est_mb"] == round((84 + 50 * 17382) / 1e6, 2)
    assert summary["est_mb"] == 0.87


def test_a_selected_box_is_watertight():
    project = Project.new()
    box = project.add_shape("box")
    project.select([box])

    assert summarize(project)["watertight"] is True


def test_the_warning_flag_follows_the_size_threshold():
    project = Project.new()
    teapot = project.add_shape("teapot")
    project.select([teapot])

    assert summarize(project, warn_mb=25)["over_warning"] is False
    assert summarize(project, warn_mb=0.5)["over_warning"] is True


def test_the_status_line_reads_as_one_sentence_of_facts():
    project = Project.new()
    box = project.add_shape("box")
    project.select([box])

    text = format_status(summarize(project))

    assert "Unit: centimeter" in text
    assert "Selected: 1" in text
    assert "Polygons: 12" in text
    assert "Watertight: yes" in text
    assert "Est. file size:" in text
