"""Study 08. Registered views of the axle bars in the actual assembled GLBs.

Run python -m design.products.blockdiamond.bars.render after exporting the
open and closed assembly files. The comparison uses the Study 07 open GLB.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from .. import render as studio
from ..direct.render import box, stations
from ..isosceles.render import camera
from ..sculpt.render import panel_strip, rendered, source_record

ROOT = studio.BASE / "bars"
PREVIOUS = studio.BASE / "isosceles" / "open.glb"
VIEWS = ("caps", "motion", "hero", "ends")
LABELS = {
    "caps": ("07    /    Triangular shield", "08    /    Axle bar only"),
    "motion": ("Released", "Full pull"),
    "ends": ("Screw heads", "Hex nuts"),
}


def assembly(path, reference=False):
    parts = studio.read_parts(path)
    cap_extents = []
    for n in (11, 12):
        bar = next(p for p in parts if p.number == n)
        dims = bar.shape.extents
        if not reference:
            assert np.allclose(
                dims, [25.0, 11.80, 5.1 if n == 11 else 6.15], atol=0.003
            ), dims
        cap_extents.append(dims.round(4).tolist())
    rings = [p for p in parts if p.number == 19]
    assert len(rings) == 4 and len({p.color for p in rings}) == 1
    assert len(parts) == 47
    record = source_record(path, parts)
    record.update(
        axle_end_dimensions_mm=cap_extents,
        ring_srgb=rings[0].color,
        stations_mm=stations(parts),
    )
    return parts, record


def pair(args, view):
    """Equal scale and alignment for both columns. All original materials are retained."""
    front = args.source / "open.glb"
    paths = {
        "caps": (args.before, front),
        "motion": (front, args.source / "closed.glb"),
        "ends": (front, front),
    }[view]
    field = 108.0
    top, bottom = 24.5, -31.25
    w = args.width or 1640
    yaws = (0, 180 if view == "ends" else 0)
    scene = []
    records = []
    axes = []
    for path, sign, yaw in zip(paths, (-1, 1), yaws, strict=True):
        items, meta = assembly(path, reference=path == args.before)
        records.append(meta)
        xy = (sign * field / 4, -(top + bottom) / 2)
        axes.append(xy)
        camera(items, studio.rotate(yaw, 1), *xy)
        # The trigger extends past the column crop lower down the stem.
        # Verify that nothing within the rendered frame crosses the divider.
        visible = np.concatenate([p.shape.vertices for p in items])
        visible = visible[visible[:, 1] >= -(top - bottom) / 2]
        assert abs(visible[:, 0] - xy[0]).max() < field / 4
        scene.extend(items)
    assert records[0]["ring_srgb"] == records[1]["ring_srgb"]
    if view == "caps":
        for p, q in zip(scene[:47], scene[47:], strict=True):
            assert p.number == q.number and p.color == q.color
            if p.number not in (11, 12):
                assert np.allclose(
                    p.shape.vertices + [field / 2, 0, 0], q.shape.vertices
                )
    result = {
        "sources": records,
        "width_px": w,
        "height_px": round(w * (top - bottom) / field),
        "field_mm": field,
        "axle_xy_mm": axes,
        "spp": args.spp,
        "rotation_degrees": [[0, 0, yaw] for yaw in yaws],
    }
    if view == "motion":
        start, end = [q["stations_mm"] for q in records]
        result["trigger_stroke_mm"] = round(start["trigger"] - end["trigger"], 4)
        assert abs(start["nose"] - end["nose"]) < 0.001
    return scene, result


def hero(args):
    parts, ref = assembly(args.source / "open.glb")
    angles = [-24, 9, -52]
    rot = (
        studio.rotate(angles[0], 2)
        @ studio.rotate(angles[1], 0)
        @ studio.rotate(angles[2], 1)
    )
    for p in parts:
        p.shape.apply_transform(rot)
    lo, hi = box(parts)
    xy = -(lo + hi)[:2] / 2
    width = args.width or 1140
    field = float(hi[0] - lo[0] + 23.0)
    camera(parts, np.eye(4), *xy)
    return parts, {
        "sources": [ref],
        "width_px": width,
        "height_px": round(width * (hi[1] - lo[1] + 24) / field),
        "spp": args.spp,
        "field_mm": field,
        "axle_xy_mm": [xy.tolist()],
        "rotation_degrees": [angles],
    }


def make(args, view):
    scene, meta = hero(args) if view == "hero" else pair(args, view)
    rgb = rendered(scene, meta, "markings")
    out = args.output / view
    studio.mi.Bitmap(np.ascontiguousarray(rgb)).write(
        str(out.with_suffix(".jpg")), quality=96
    )
    if view != "hero":
        notes = None
        if view == "motion":
            notes = [
                "0.00 mm trigger travel",
                f"{meta['trigger_stroke_mm']:.2f} mm trigger travel",
            ]
        panel_strip(out.with_suffix(".png"), rgb, LABELS[view], notes)
    out.with_suffix(".json").write_text(json.dumps(meta, indent=2) + "\n")
    print("Rendered", view, meta["width_px"], meta["height_px"], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("views", nargs="*", default=list(VIEWS))
    parser.add_argument("--source", type=Path, default=ROOT)
    parser.add_argument("--before", type=Path, default=PREVIOUS)
    parser.add_argument("--output", type=Path, default=ROOT / "art")
    parser.add_argument("--width", type=int)
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("--spp", type=int, default=100)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    studio.dr.set_thread_count(args.threads)
    for view in args.views:
        if view not in VIEWS:
            parser.error(view)
        make(args, view)


if __name__ == "__main__":
    main()
