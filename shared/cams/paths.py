"""Locations shared by the two Python cam kits, independent of the working directory."""

from pathlib import Path

SHARED = Path(__file__).resolve().parent
ROOT = SHARED.parents[1]
TOYTEM = ROOT / "cams/Toytem"
NEEDLE = ROOT / "cams/Needle"


def prints(product):
    return {
        "Toytem": TOYTEM / "prints/original",
        "Needle": NEEDLE / "prints",
        "Fit check": SHARED / "prints",
    }[product]
