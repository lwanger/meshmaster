"""Runs the kernel's booleans. It has no Qt and no Project, so a worker process can import it cheaply.

The kernel cannot be interrupted, so the worker runs in its own process. Canceling terminates that process.
"""
import multiprocessing
from functools import reduce

import numpy as np
from smlibpy import KernelError, Mesh, ModelingError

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
        return reduce(lambda a, b: a + b, [*base, *cutters])
    if operation == "intersection":
        return reduce(lambda a, b: a & b, [*base, *cutters])
    result = reduce(lambda a, b: a + b, base)
    for other in cutters:
        result = result - other
    return result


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


def _work(connection, operation, base_arrays, cutter_arrays):
    try:
        base = [Mesh(v, t) for v, t in base_arrays]
        cutters = [Mesh(v, t) for v, t in cutter_arrays]
        result = combine(operation, base, cutters)
        connection.send(("ok", np.asarray(result.vertices), np.asarray(result.triangles)))
    except ValueError as error:
        connection.send(("error", str(error)))
    except Exception as error:  # anything unexpected should still come back as a message
        connection.send(("error", f"The boolean failed: {error}"))
    finally:
        connection.close()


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
        base = [(np.asarray(m.vertices), np.asarray(m.triangles)) for m in self._plan.base]
        cutters = [(np.asarray(m.vertices), np.asarray(m.triangles)) for m in self._plan.cutters]
        self._process = context.Process(target=_work, args=(child, self._plan.operation, base, cutters),
                                        daemon=True)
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
