import time

import numpy as np
import pytest

from meshmaster.booleans import BooleanWorker, combine
from meshmaster.project import LARGE_BOOLEAN_TRIANGLES, Project


def two_apart_boxes():
    project = Project.new()
    first = project.add_shape("box")
    second = project.add_shape("box")
    project.select([second])
    project.translate(x=10)
    project.select([first, second])
    return project


def test_the_plan_for_a_union_lists_every_selected_model_and_counts_triangles():
    project = two_apart_boxes()

    plan = project.plan_boolean("union")

    assert len(plan.base) == 2
    assert plan.cutters == []
    assert plan.triangles == 24


def test_a_plan_is_small_and_not_large():
    project = two_apart_boxes()

    assert project.plan_boolean("union").is_large is False


def test_a_plan_is_large_above_the_triangle_threshold():
    project = two_apart_boxes()
    plan = project.plan_boolean("union")
    plan.triangles = LARGE_BOOLEAN_TRIANGLES + 1

    assert plan.is_large is True


def test_finishing_a_plan_gives_the_same_result_as_boolean():
    project = two_apart_boxes()
    plan = project.plan_boolean("union")
    combined = combine("union", plan.base, plan.cutters)

    result = project.finish_boolean(plan, combined.vertices, combined.triangles)

    assert result in project.models
    assert len(project.models) == 1
    assert len(result.mesh.triangles) == 24
    assert project.selection == [result]


def test_combine_difference_subtracts_each_cutter_from_the_base():
    project = Project.new()
    big = project.add_shape("box")
    project.scale(factor=3)
    small = project.add_shape("box")
    project.select([small])
    project.translate(x=0.0)
    project.select([big, small])
    plan = project.plan_boolean("difference", base=big)

    result = combine("difference", plan.base, plan.cutters)

    assert len(result.triangles) > 0


def test_a_worker_finishes_with_the_kernel_result():
    project = two_apart_boxes()
    plan = project.plan_boolean("union")
    worker = BooleanWorker(plan)
    worker.start()

    deadline = time.time() + 60
    outcome = None
    while outcome is None and time.time() < deadline:
        outcome = worker.poll()
        time.sleep(0.05)

    assert outcome[0] == "ok"
    assert len(outcome[2]) == 24


def test_cancelling_a_worker_stops_it_and_reports_nothing():
    project = Project.new()
    teapot = project.add_shape("teapot")
    sphere = project.add_shape("sphere")
    project.select([teapot, sphere])
    worker = BooleanWorker(project.plan_boolean("union"))
    worker.start()

    worker.cancel()

    assert worker.cancelled is True
    assert worker.poll() is None
    assert worker.running() is False


def test_an_error_inside_the_worker_comes_back_as_an_error_message():
    from types import SimpleNamespace

    project = two_apart_boxes()
    plan = project.plan_boolean("union")
    broken = SimpleNamespace(operation="not a boolean", base=plan.base, cutters=[])
    worker = BooleanWorker(broken)
    worker.start()

    deadline = time.time() + 60
    outcome = None
    while outcome is None and time.time() < deadline:
        outcome = worker.poll()
        time.sleep(0.05)

    assert outcome[0] == "error"
    assert "unknown boolean" in outcome[1]


def test_a_worker_process_that_dies_is_reported_as_an_error_not_raised():
    project = Project.new()
    teapot = project.add_shape("teapot")
    sphere = project.add_shape("sphere")
    project.select([teapot, sphere])
    worker = BooleanWorker(project.plan_boolean("union"))
    worker.start()
    worker._process.kill()

    deadline = time.time() + 60
    outcome = None
    while outcome is None and time.time() < deadline:
        outcome = worker.poll()
        time.sleep(0.05)

    assert outcome[0] == "error"
    assert "stopped unexpectedly" in outcome[1]
    assert worker.poll() == outcome
