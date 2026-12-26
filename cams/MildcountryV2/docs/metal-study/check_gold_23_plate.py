"""Check a Bambu Studio slice of the Gold V2.3 reference kit."""

import json
import sys
from pathlib import Path

import gold_23 as g

# isort: split
from design.products.mildcountry import check_plate, printing


def check(folder, project=None):
    if project is None:
        count = len(json.loads((folder / "result.json").read_text())["sliced_plates"])
        kind, _ = check_plate.JOBS[count]
        project = printing.projects(g.CAM, g.HERE)[kind]
    check_plate.check(g.CAM, folder, project)


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:]))
