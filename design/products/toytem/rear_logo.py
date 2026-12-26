"""Compatibility entry point for the two archived V5.0 finish trials.

Keep the original sleeve and nut cap in the V5.0 experiment.
Keep the old project titles and metadata for exact trial-file comparisons.
"""

import argparse
from dataclasses import replace
from pathlib import Path

from cams.Toytem.src.v3 import check_plate as qa
from cams.Toytem.src.v3 import export as a1
from shared.cams.paths import TOYTEM

from . import printing
from .assemblies.cam import Toytem
from .parts.axle import ORIGINAL
from .specs import RED

DESTINATION = TOYTEM / "prints/V5.0-rear-logo"
TRIALS = {
    "trigger": (
        "trigger",
        "Toytem V5.0 Rear logo trigger",
        "02 keeper, 03 with white logo, 16 plain black. Use white PETG in slot 1 and black in 2.",
    ),
    "red": (
        "red-springs",
        "Toytem Red 1.50 V5.0 Rear logo and red springs",
        "First red springs and plain cap, then the frame and rear logo trigger, then the white head. Keep By object.",
    ),
}


def project(kind):
    plate, title, description = TRIALS[kind]
    cam = Toytem(RED, axle_spec=ORIGINAL)
    spec = replace(
        printing.plate_spec(cam, plate), title=title, description=description
    )
    return spec, cam.print_parts()


def build(kind, output=DESTINATION):
    spec, parts = project(kind)
    target = Path(output) / f"{spec.title} A1.3mf"
    a1.write_project(a1.layout(parts, spec=spec), target, spec=spec)
    return target


def check(kind, folder, output=DESTINATION):
    spec, parts = project(kind)
    target = Path(output) / f"{spec.title} A1.3mf"
    zones = a1.layout(parts, spec=spec)
    a1.verify_project(target, a1.color_zones(zones, spec=spec), spec=spec)
    qa.check(Path(folder), parts, spec=spec)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=tuple(TRIALS))
    parser.add_argument("--output", type=Path, default=DESTINATION)
    parser.add_argument("--check", type=Path, metavar="SLICE_DIR")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run with assertions enabled.")
    if args.check:
        check(args.kind, args.check, args.output)
    else:
        print(build(args.kind, args.output))
