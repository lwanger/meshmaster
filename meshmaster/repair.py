"""Repair models whose separate parts cross each other, by merging those parts into one solid.

Command line:  meshmaster-repair INPUT.meshmaster OUTPUT.meshmaster
The input file is never changed; the repaired project is written to OUTPUT.
"""
import argparse
import os
import sys
import time
from dataclasses import dataclass

import numpy as np
from smlibpy import Mesh

from meshmaster.project import Project
from meshmaster.shells import overlapping_shells


@dataclass
class RepairRecord:
    name: str
    parts: int
    triangles: int
    seconds: float


def split_shells(mesh):
    """One Mesh per separate part (shell) of the mesh: parts that share no vertex."""
    vertices, triangles = np.asarray(mesh.vertices), np.asarray(mesh.triangles)
    parent = np.arange(len(vertices))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b, c in triangles:
        for u, v in ((a, b), (b, c)):
            ru, rv = find(u), find(v)
            if ru != rv:
                parent[ru] = rv
    roots = np.array([find(i) for i in range(len(vertices))])
    shells = []
    for root in np.unique(roots[triangles[:, 0]]):
        mask = roots[triangles[:, 0]] == root
        used = np.unique(triangles[mask])
        remap = -np.ones(len(vertices), int)
        remap[used] = np.arange(len(used))
        shells.append(Mesh(vertices[used], remap[triangles[mask]]))
    return shells


def repair_overlapping_parts(project):
    """Merge the overlapping parts of every model that has them. Returns a RepairRecord per repaired model."""
    records = []
    for model in project.models:
        if not overlapping_shells(model.mesh):
            continue
        started = time.perf_counter()
        shells = split_shells(model.mesh)
        merged = shells[0]
        for other in shells[1:]:
            merged = merged + other
        model.mesh = merged
        records.append(RepairRecord(model.name, len(shells), len(merged.triangles),
                                    time.perf_counter() - started))
    return records


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="meshmaster-repair",
        description="Merge the overlapping parts of each model in a MeshMaster project into one solid.")
    parser.add_argument("input", help="the project to repair (left unchanged)")
    parser.add_argument("output", help="where to write the repaired project")
    args = parser.parse_args(argv)
    if os.path.abspath(args.input) == os.path.abspath(args.output):
        parser.error("the output must be a different file from the input")

    project = Project.open(args.input)
    records = repair_overlapping_parts(project)
    for model in project.models:
        if not any(r.name == model.name for r in records):
            print(f"{model.name}: no overlapping parts")
    for record in records:
        print(f"{record.name}: merged {record.parts} parts into {record.triangles:,} triangles "
              f"in {record.seconds:.1f} s")
    project.save(args.output)
    print(f"saved {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
