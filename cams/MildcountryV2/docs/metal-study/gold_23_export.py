"""Rebuild the four reference print files only when they match the V2.3 baseline."""

from pathlib import Path
from tempfile import TemporaryDirectory

import gold_23 as g

# isort: split
from design.__main__ import verify_gold
from design.products.mildcountry import printing


def export():
    with TemporaryDirectory() as tmp:
        paths = printing.export(g.CAM, Path(tmp))
        verify_gold(Path(tmp))
        for path in paths:
            dest = g.HERE / path.name
            if not dest.exists() or dest.read_bytes() != path.read_bytes():
                dest.write_bytes(path.read_bytes())


if __name__ == "__main__":
    export()
