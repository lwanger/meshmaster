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
from meshmaster.shells import overlapping_shells, split_shells


@dataclass
class RepairRecord:
    name: str
    parts: int
    triangles: int
    seconds: float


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
