"""Opt-in Blue 01 cleanup trial. The installed frame and the release stay unchanged."""

from argparse import ArgumentParser
from dataclasses import replace
from pathlib import Path

import shapely as sh

from . import check_plate, export, printing
from .assemblies.cam import Toytem
from .specs import BLUE

OUTPUT = Path("build/toytem-blue-trials/Toytem Blue 01 Stem cleanup trial A1.3mf")
SUPPORT_GAP = 0.28


def breakaway_brims(posed, width):
    """Avoid a continuous bond under the wider second layer on the three feet."""
    second = [sh.Polygon(ring) for ring in posed.slice(0.30).to_polygons()]
    assert len(second) == 3
    for foot, original in export.kit_brims(posed, width):
        (upper,) = [shape for shape in second if shape.intersects(foot)]
        # Keep the outer footprint. Leave small lands at roughly 11 mm
        # intervals so the brim can still hold down the overhanging edges.
        rim = upper.exterior
        count = round(rim.length / 11)
        pads = sh.union_all(
            [
                rim.interpolate((i + 0.5) / count, normalized=True).buffer(0.65)
                for i in range(count)
            ]
        )
        clearance = (upper.buffer(0.12) - pads) | upper.buffer(-0.14)
        brim = original - clearance
        assert brim.is_valid and brim.geom_type == "Polygon"
        assert len(brim.interiors) == 1
        assert (
            0 < brim.intersection(upper).area < original.intersection(upper).area * 0.2
        )
        yield foot, brim


def trial_spec(cam):
    kit = printing.plate_spec(cam)
    return replace(
        kit,
        title=f"{cam.title} - Stem cleanup trial",
        numbers=frozenset({1}),
        positions=((1, 128, 128),),
        mixed_name="01 - Frame with breakaway brims",
        description=(
            "Frame 01 only. Black PETG in slot 2 and blue PETG in slot 3. "
            "Keep the painted supports and the three one-layer brims."
        ),
        frame_brims=breakaway_brims,
        print_overrides=kit.print_overrides
        + (
            ("elefant_foot_compensation", "0"),
            ("support_top_z_distance", str(SUPPORT_GAP)),
        ),
    )


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=OUTPUT)
    parser.add_argument(
        "--check-slice", type=Path, help="Bambu Studio output directory"
    )
    args = parser.parse_args()
    cam = Toytem(BLUE)
    spec = trial_spec(cam)
    parts = cam.print_parts()
    zones = export.layout(parts, spec=spec)
    if args.check_slice:
        export.verify(args.project, None, zones, spec=spec)
        check_plate.check(args.check_slice, parts, spec=spec)
    else:
        export.write_project(zones, args.project, spec=spec)
        print(args.project)


if __name__ == "__main__":
    main()
