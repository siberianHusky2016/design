"""Verify the new cap outlines and two independent lobe positions per angle."""

import csv
import json
from concurrent.futures import ProcessPoolExecutor
from itertools import product

import numpy as np
from shapely.geometry import LineString

from .. import assembly as a
from .. import model as m
from ..rings import head, head_checks
from . import cam, trim


def solids(i):
    t = i / m.SWEEP
    bridge = a.Item("01_bridge", cam.bridge(), m.WHITE)
    moving = cam.head_parts(t)
    for offsets in [(0.0, 0.0), *product((-head.PLAY, head.PLAY), repeat=2)]:
        assert not a.overlaps([bridge, *cam.head_parts(t, offsets)])
    for parked in (0.0, 1.0):
        chosen = [
            p if (p.side, p.sign) == (1, 1) else q
            for p, q in zip(moving, cam.head_parts(parked), strict=True)
        ]
        assert not a.overlaps([bridge, *chosen])
    return 7


def run():
    out = cam.OUT
    out.mkdir(exist_ok=True, parents=True)
    rows = []
    for t in np.linspace(0.0, 1.0, 185):
        row = head_checks.inspect_motion(t)
        ring = LineString(head.ring_path(t, 1, 1)[:, :2]).buffer(head.RING_D / 2)
        assert trim.shield().covers(ring)
        row["cover_margin_mm"] = ring.distance(trim.shield().exterior)
        assert row["cover_margin_mm"] > 0.4 and row["effective_arm_mm"] > 0
        rows.append(row)
    with ProcessPoolExecutor(4) as pool:
        cases = sum(pool.map(solids, range(47)))
    assert cases == 329
    (out / "head-checks.json").write_text(
        json.dumps(
            {
                "scope": "Study 06 triangular caps and isolated head. No physical test of retention or fatigue.",
                "solid_cases": cases,
                "synchronous_cases": 235,
                "single_lobe_cases": 94,
                "planar_poses": len(rows),
                "ranges": {
                    k: [min(r[k] for r in rows), max(r[k] for r in rows)]
                    for k in rows[0]
                },
                "cap_extents_mm": {
                    key: np.ptp(np.array(p.solid.bounding_box()).reshape(2, 3), axis=0)
                    .round(3)
                    .tolist()
                    for key, p in trim.caps().items()
                },
            },
            indent=2,
        )
        + "\n"
    )
    with (out / "ring-motion.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Triangular caps:", cases, "cases passed")


if __name__ == "__main__":
    run()
