"""Compatibility entry point for the original Gold V2.3 scripts.

The implementation lives in the MildCountry family. This module only binds
the Gold configuration and the original paths for the archived study.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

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
