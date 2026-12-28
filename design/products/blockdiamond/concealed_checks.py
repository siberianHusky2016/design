"""Confirm the concealed nominal cable paths, roller contact and spring travel."""

import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from design.core.validation import overlaps_box

from . import assembly as exposed
from . import concealed as b
from . import heel, spring
from . import model as m


def check(i):
    t = i / 46
    parts, lines = b.assembly(t)
    errors = exposed.overlaps(parts)
    assert not errors, (i, errors)
    spans = []
    ropes = []
    for key, pts in lines.items():
        spans.append(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum())
        strand = b.tube(pts, b.wire.WIRE / 2)
        assert strand.status() == b.md.Error.NoError
        for p in parts:
            if p.motion == "tube" and (p.side, p.sign) == key:
                continue
            if overlaps_box(strand, p.geom):
                inter = strand ^ p.geom
                assert inter.status() == b.md.Error.NoError and inter.volume() < 1e-5, (
                    i,
                    key,
                    p.label,
                    inter.volume(),
                )
        for other in ropes:
            if overlaps_box(other, strand):
                assert (other ^ strand).volume() < 1e-5
        ropes.append(strand)
    return [b.pull(t), heel.stroke(t), *spans]


def main():
    b.OUT.mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(4) as pool:
        poses = np.array(list(pool.map(check, range(47))))
    assert (np.diff(poses[:, :2], axis=0) > 0).all()
    assert abs(poses[-1, 1] - spring.STROKE) < 0.001
    assert np.ptp(poses[:, 2:], axis=0).max() < 0.1
    # Bore in a smooth tube between the fixed ends, swept to a moving pilot.
    contact = heel.verify()
    results = {
        "scope": "Nominal geometry only. Component splits, axle retention, line stops, friction, torsion and print tolerances need bench work.",
        "poses": len(poses),
        "cables_per_pose": 4,
        "cable_diameter_mm": b.wire.WIRE,
        "bore_diameter_mm": b.BORE,
        "bore_radial_clearance_mm": (b.BORE - b.wire.WIRE) / 2,
        "liner_outside_diameter_mm": 8.8,
        "helix_bore_mm": spring.ID,
        "minimum_end_clearance_mm": b.LOW - b.LINER_END - heel.stroke(1),
        "trigger_shroud_overlap_at_full_pull_mm": b.FLOOR
        - (b.PULL - b.SLIDE_LENGTH + b.pull(1)),
        "proposed_spacer_length_mm": b.LOW - 32.6,
        "trigger_stroke_mm": b.pull(1),
        "change_from_initial_length_mm": b.PULL - m.GRIP + 2,
        "max_wire_centerline_change_mm": float(np.ptp(poses[:, 2:], axis=0).max()),
        "max_centerline_length_mm": float(poses[:, 2:].max()),
        "roller": contact,
    }
    assert (
        results["minimum_end_clearance_mm"] > 0.5
        and results["trigger_shroud_overlap_at_full_pull_mm"] > 0.5
    )
    (b.OUT / "checks.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
