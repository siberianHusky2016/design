"""Compatibility entry point for the archived Gold V2.3 scripts.

Restore the original CAD package from the local release commit only for
these historical commands. The active V2.4 builder never loads this module.
"""

import io
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REVISION = "78c32d9fb2a8217d02c05e9b93e99b31d59ddc7a"


def _reference_source():
    # The original package resolves its artwork, renderer and hashes relative
    # to the checkout. Use an isolated copy, leaving the user's tree untouched.
    if "design" in sys.modules:
        raise RuntimeError("Run the V2.3 study scripts in a separate Python process.")
    archive = subprocess.check_output(
        [
            "git",
            "archive",
            "--format=zip",
            REVISION,
            "design",
            "shared/artwork.scad",
            "cams/MildcountryV2/src/model.py",
            "shared/cams/contours.py",
            "shared/cams/docs/assembly.html",
            "releases/mildcountry/v2.3/SHA256SUMS",
        ],
        cwd=ROOT,
    )
    reference = TemporaryDirectory(prefix="mildcountry-v23-")
    with ZipFile(io.BytesIO(archive)) as source:
        source.extractall(reference.name)
    sys.path[:0] = [reference.name, str(ROOT)]
    return reference


_reference = _reference_source()

from design.core.geometry import mesh  # noqa: F401
from design.products.mildcountry import printing
from design.products.mildcountry.assemblies.cam import MildCountry
from design.products.mildcountry.parts import head
from design.products.mildcountry.specs import SIZES

GOLD = SIZES[2]
CAM = MildCountry(GOLD)
TITLE, COLORS = CAM.title, CAM.colors
NOMINAL = head.NOMINAL
_files = printing.projects(CAM, HERE)
PROJECT, BY_COLOR = _files["single"], _files["by_color"]
UPGRADE, ARCHIVE = _files["upgrade"], _files["stls"]
VIEW = HERE / "gold-2-v23.html"
GUIDE = HERE / "gold-2-v23-guide.html"

build, hardware, materials = CAM.build, CAM.hardware, CAM.materials
lines, paths, transforms = CAM.lines, CAM.paths, CAM.transforms
stack = head.stack
