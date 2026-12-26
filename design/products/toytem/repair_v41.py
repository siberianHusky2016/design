"""Optional front cover for the printed two-screw Toytem Red V4.1.

Run python -m design.products.toytem.repair_v41 to rebuild the single-part
project. Pass an offline A1 slice directory to check it instead. White PETG
is slot one and black is slot two. The original friction posts are unchanged.
"""

import argparse
import sys
from functools import lru_cache
from pathlib import Path

from cams.Toytem.src.v3 import check_plate as qa
from cams.Toytem.src.v3 import export as a1
from shared.cams.contours import rounded_plate
from shared.cams.paths import TOYTEM

from .assemblies.cam import Toytem
from .interfaces import COVER_SKIN
from .parts import trigger
from .parts.keyed_trigger import LOGO_DEPTH, logo_inlay
from .parts.trigger import cover_print
from .specs import RED

TITLE = "Toytem Red V4.1 - Clean logo cover"
PROJECT = TOYTEM / "prints/Red-V4.1" / f"{TITLE} - A1.3mf"


@lru_cache(None)
def cover(front=True):
    """Fill just the outward bevel. Preserve the pick notch, seat and posts."""
    if not front:
        raise ValueError("This replacement fits the screw side only.")
    original = trigger.cover(True)
    # Overlap the old 0.36 mm round but stop short of the notch at 0.65 mm.
    face = rounded_plate(trigger.badge_profile(), COVER_SKIN / 2, 0, 0.08)
    result = original + trigger._cover_pose(face, True)
    added = result - original
    assert cover_print(added, True).bounding_box()[5] < 0.37
    assert (original - result).volume() < 1e-5
    assert (added ^ trigger.wing(True)).volume() < 1e-5
    return result


def cover_base(depth=LOGO_DEPTH):
    return cover() - logo_inlay(depth)


def project():
    spec = a1.PlateSpec(
        title=TITLE,
        grip=sys.modules[__name__],
        print_overrides=(
            ("initial_layer_speed", "20"),
            ("initial_layer_infill_speed", "20"),
            ("outer_wall_speed", "35"),
            ("inner_wall_speed", "50"),
            ("top_surface_speed", "35"),
            ("brim_width", "0"),
        ),
    )
    parts = Toytem.reference(RED).print_parts()
    parts[15] = ("Trigger logo cover", "black", cover_print(cover(), True), False)
    return spec, parts


def build(path=PROJECT):
    spec, parts = project()
    zones = a1.upgrade(a1.layout(parts, spec=spec))
    a1.write_project(zones, path, spec=spec)
    return path


def check(folder, path=PROJECT):
    spec, parts = project()
    zones = a1.upgrade(a1.layout(parts, spec=spec))
    a1.verify_project(path, a1.color_zones(zones, spec=spec), spec=spec)
    qa.check(folder, parts, spec=spec)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slice_dir", nargs="?", type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run with assertions enabled.")
    if args.slice_dir:
        check(args.slice_dir)
    else:
        print(build())
