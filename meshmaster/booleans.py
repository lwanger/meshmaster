"""Runs the kernel's booleans. It has no Qt and no Project, so a worker process can import it cheaply.

The kernel cannot be interrupted, so the worker runs in its own process. Canceling terminates that process.
Two things use one: the window's Boolean tool (BooleanWorker), and Booleans in scripts (combine_stoppable), which
must end when the script's time is up or the person presses Stop.
"""
import contextlib
import multiprocessing
import os
import sys
import types
from functools import reduce

import numpy as np
from smlibpy import KernelError, Mesh, ModelingError

from .boolean_check import apart, kept

_ANGLE = 10.0  # degrees between neighboring triangles on a curved face when an exact solid is meshed

CLEAN_FAILURE = ("These models could not be combined cleanly, often because their surfaces almost touch. "
                 "Move them slightly apart and try again.")


EXACT_FACES = 5000  # the most flat faces a mesh may have to be tried as an exact solid


def combine(operation, base, cutters):
    """Combine Meshes. Union and intersection fold over base and cutters; difference joins the base
    meshes and then subtracts each cutter. Raises ValueError when the kernel refuses.

    The triangle boolean sometimes refuses what is a clean job (a small solid through a big flat face); then the
    meshes are tried again as exact solids."""
    if operation not in ("union", "intersection", "difference"):
        raise ValueError(f"unknown boolean: {operation}")
    try:
        return _on_meshes(operation, base, cutters)
    except (ModelingError, KernelError) as error:
        try:
            return _on_solids(operation, base, cutters)
        except (ModelingError, KernelError, ValueError) as again:
            raise ValueError(CLEAN_FAILURE) from again


def _on_meshes(operation, base, cutters):
    if operation == "union":
        return reduce(lambda a, b: _pair("union", a, b), [*base, *cutters])
    if operation == "intersection":
        return reduce(lambda a, b: _pair("intersection", a, b), [*base, *cutters])
    result = reduce(lambda a, b: _pair("union", a, b), base)
    for other in cutters:
        result = _pair("difference", result, other)
    return result


_KERNEL = {"union": lambda a, b: a + b, "difference": lambda a, b: a - b, "intersection": lambda a, b: a & b}


def _pair(operation, a, b):
    """One Boolean of two meshes, checked: where surfaces almost touch, the kernel can leave out a whole part and
    call it done. A union or an intersection is then tried the other way round, which often works, and models that
    share nothing need no kernel at all. Raises ModelingError when no answer holds up."""
    refusal = None
    for first, second in ((a, b),) if operation == "difference" else ((a, b), (b, a)):
        try:
            result = _KERNEL[operation](first, second)
        except (ModelingError, KernelError) as error:
            refusal = refusal or error
            continue
        if kept(operation, first, second, result):
            return result
    if operation != "intersection" and apart(a, b):
        return _together(a, b) if operation == "union" else a
    raise refusal or ModelingError(f"mesh {operation}: the kernel's mesh Boolean left out a part")


def _together(a, b):
    """Two meshes that share nothing, as one."""
    first = np.asarray(a.vertices)
    return Mesh(np.vstack([first, np.asarray(b.vertices)]),
                np.vstack([np.asarray(a.triangles), np.asarray(b.triangles) + len(first)]))


def _on_solids(operation, base, cutters):
    """The same boolean on exact solids made from the meshes, meshed again for the answer."""
    def solid(mesh):
        return mesh.to_part(max_faces=EXACT_FACES)
    if operation == "union":
        parts = [solid(m) for m in [*base, *cutters]]
        result = reduce(lambda a, b: a.fuse(b), parts)
    elif operation == "intersection":
        parts = [solid(m) for m in [*base, *cutters]]
        result = reduce(lambda a, b: a.intersect(b), parts)
    else:
        result = reduce(lambda a, b: a.fuse(b), [solid(m) for m in base])
        for other in cutters:
            result = result.cut(solid(other))
    return result.mesh(angle=_ANGLE)


def _arrays(meshes):
    return [(np.asarray(m.vertices), np.asarray(m.triangles)) for m in meshes]


def _answer(operation, base_arrays, cutter_arrays):
    """What a worker process sends back: ("ok", vertices, triangles) or ("error", message)."""
    try:
        base = [Mesh(v, t) for v, t in base_arrays]
        cutters = [Mesh(v, t) for v, t in cutter_arrays]
        result = combine(operation, base, cutters)
        return "ok", np.asarray(result.vertices), np.asarray(result.triangles)
    except ValueError as error:
        return "error", str(error)
    except Exception as error:  # anything unexpected should still come back as a message
        return "error", f"The boolean failed: {error}"


def _work(connection, operation, base_arrays, cutter_arrays):
    try:
        connection.send(_answer(operation, base_arrays, cutter_arrays))
    finally:
        connection.close()


# ---- Booleans in scripts --------------------------------------------------------------------

HELPER_IDLE_SECONDS = 600  # the helper process ends itself when it has had nothing to do for this long
_CHECK_EVERY = 0.02  # seconds between looks at the time limit and the Stop button

_helper = None  # (process, connection) of the process that does scripts' Booleans, once one has been needed


def _serve(connection):
    """The helper process: do each Boolean that is sent, until told to go or left alone."""
    with contextlib.suppress(OSError):
        os.dup2(2, 1)  # nothing here may write into the output of the program that started it (the MCP server's)
    with contextlib.suppress(EOFError, OSError):
        while connection.poll(HELPER_IDLE_SECONDS):
            connection.send(_answer(*connection.recv()))


def _start_helper():
    """Start the helper. It is kept for the next Boolean, since loading the kernel takes about a second."""
    context = multiprocessing.get_context("spawn")
    connection, child = context.Pipe()
    process = context.Process(target=_serve, args=(child,), daemon=True, name="meshmaster boolean")
    # A spawned process first loads the program that started it again. The helper needs only this module, and a
    # person's own .py file must not run a second time, so it is shown an empty program.
    main = sys.modules["__main__"]
    sys.modules["__main__"] = types.ModuleType("__main__")
    try:
        process.start()
    finally:
        sys.modules["__main__"] = main
    child.close()
    return process, connection


def stop_helper():
    """End the helper process, whatever it is doing. The next Boolean in a script starts another."""
    global _helper
    if _helper is None:
        return
    process, connection = _helper
    _helper = None
    connection.close()
    process.terminate()
    process.join(timeout=5)


def combine_stoppable(operation, base, cutters, check):
    """Like combine, but in the helper process, calling `check` again and again while it works. When `check` raises,
    the work is ended at once and the error goes on up."""
    global _helper
    if _helper is not None and not _helper[0].is_alive():
        stop_helper()  # it was idle for long and went away
    if _helper is None:
        _helper = _start_helper()
    process, connection = _helper
    done = False
    try:
        connection.send((operation, _arrays(base), _arrays(cutters)))
        while not connection.poll(_CHECK_EVERY):
            check()
        outcome = connection.recv()
        done = True
    except (EOFError, OSError) as error:  # the process is gone: the kernel itself failed
        process.join(timeout=2)
        raise ValueError("The boolean stopped unexpectedly (worker exit code "
                         f"{process.exitcode}).") from error
    finally:
        if not done:
            stop_helper()
    if outcome[0] == "error":
        raise ValueError(outcome[1])
    return Mesh(outcome[1], outcome[2])


class BooleanWorker:
    """One boolean running in a separate process. Poll it from the window's timer; cancel it at any time."""

    def __init__(self, plan):
        self._plan = plan
        self._process = None
        self._connection = None
        self.canceled = False
        self._outcome = None

    def start(self):
        context = multiprocessing.get_context("spawn")
        parent, child = context.Pipe(duplex=False)
        self._process = context.Process(target=_work, daemon=True, args=(
            child, self._plan.operation, _arrays(self._plan.base), _arrays(self._plan.cutters)))
        self._connection = parent
        self._process.start()
        child.close()

    def poll(self):
        """None while the boolean is still running; otherwise ("ok", vertices, triangles) or ("error", message).
        Returns None forever after a cancel."""
        if self.canceled:
            return None
        if self._outcome is not None:
            return self._outcome
        try:
            if self._connection is not None and self._connection.poll():
                self._outcome = self._connection.recv()
            elif self._process is not None and not self._process.is_alive():
                self._outcome = self._stopped()
        except (EOFError, OSError):  # the worker went away without sending a result
            self._outcome = self._stopped()
        if self._outcome is not None:
            self._finish()
        return self._outcome

    def _stopped(self):
        code = None
        if self._process is not None:
            self._process.join(timeout=2)
            code = self._process.exitcode
        return ("error", f"The boolean stopped unexpectedly (worker exit code {code}).")

    def running(self):
        return self._process is not None and self._process.is_alive() and not self.canceled

    def cancel(self):
        self.canceled = True
        if self._process is not None and self._process.is_alive():
            self._process.terminate()
        self._finish()

    def _finish(self):
        if self._process is not None:
            self._process.join(timeout=5)
        if self._connection is not None:
            self._connection.close()
            self._connection = None
