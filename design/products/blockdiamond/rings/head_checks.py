"""B4 isolated-head tests. Nominal dimensions in mm. No material force law.

Use the full assembly checks for cables, stem fairleads and finger spacing.
This sweep checks one ring lane at a time and includes mixed lobe positions.
"""

import csv
import json
from concurrent.futures import ProcessPoolExecutor
from itertools import pairwise, product
from math import radians

import numpy as np
from shapely.geometry import LineString, Point

from design.components.hardware import screw, wire
from design.core.geometry import mesh_of

from .. import assembly as a
from .. import model as m
from . import head as h

OUT = a.OUT / "rings" / "qa" / "head"


def inspect_motion(t):
    length = h.path_length(t)
    # Positive change of path length per radian means a taut belt returns
    # the lobe toward the open stop. It does not predict the actual torque.
    dt = 1e-5
    leverage = (h.path_length(t + dt) - h.path_length(t - dt)) / (
        2 * dt * radians(m.SWEEP)
    )
    xy = h.ring_path(t, 1, 1)[:, :2]
    ring = LineString(xy)
    old_axis = Point(-m.HALF, 0)
    fixed_axis = Point(m.HALF, 0)
    tab = Point(h.stud(t))
    band = ring.buffer(h.RING_D / 2)
    # The ring should touch both working seats but clear the unused pivot.
    assert abs(ring.distance(fixed_axis) - (h.GROOVE_D + h.RING_D) / 2) < 0.001
    assert abs(ring.distance(tab) - (h.STUD_D + h.RING_D) / 2) < 0.001
    assert abs(length - ring.length) < 0.003
    # Check the silhouette under the cap, including its recessed fasteners.
    cover = m.bar([(-m.HALF, 0), (m.HALF, 0)], 5.9) | h.shield()
    # The loop at the crown projects to a line segment in XY. Its nearest
    # point is at least the 2D separation away irrespective of axial play.
    eye = m.cable_eye(t)
    axis = m.polar(1, m.START - t * m.SWEEP)
    arch = LineString([eye - wire.ARCH * axis, eye + wire.ARCH * axis])
    lower_bound = arch.distance(ring) - (wire.WIRE + h.RING_D) / 2 - 0.002
    return {
        "angle_deg": t * m.SWEEP,
        "centerline_mm": length,
        "upper_arch_to_ring_xy_bound_mm": lower_bound,
        "extension_pct": 100 * (length / h.CENTER_LENGTH - 1),
        "effective_arm_mm": leverage,
        "unused_pivot_gap_mm": old_axis.distance(band) - 3.5,
        "cover_margin_mm": band.distance(cover.exterior)
        if cover.contains(band)
        else -1.0,
        "stud_to_axle_gap_mm": tab.distance(fixed_axis) - (h.LIP_D + 7) / 2,
    }


def solids(i):
    t = i / 46
    state = h.build(t)
    bridge = a.Item("bridge", m.center_bridge(), m.WHITE)
    poses = 0
    for offsets in [(0.0, 0.0), *product((-h.PLAY, h.PLAY), repeat=2)]:
        items = h.build(t, offsets)
        errors = a.overlaps([*items, bridge])
        assert not errors, (i, offsets, errors)
        poses += 1
    # Simulate a single stiff lobe or one held cable while its neighbors move.
    for fixed in (0.0, 1.0):
        stalled = h.build(fixed)
        chosen = [
            p if p.side == 1 and p.sign == 1 else q
            for p, q in zip(state, stalled, strict=True)
        ]
        errors = a.overlaps([*chosen, bridge])
        assert not errors, (i, fixed, errors)
        poses += 1
    return poses


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {}
    for key, part in h.designs().items():
        mesh = mesh_of(part.solid)
        assert mesh.is_watertight and mesh.is_winding_consistent and mesh.is_volume
        report[key] = {"qty": part.qty, "dims": mesh.extents.round(3).tolist()}
    for t in [0.0, 0.5, 1.0]:
        for side, sign in product(m.SIDES, repeat=2):
            assert mesh_of(h.ring(t, side, sign)).is_volume
    rows = [inspect_motion(float(t)) for t in np.linspace(0.0, 1.0, 185)]
    assert all(b["extension_pct"] > a0["extension_pct"] for a0, b in pairwise(rows))
    assert min(r["extension_pct"] for r in rows) > 3.0
    assert min(r["effective_arm_mm"] for r in rows) > 0.0
    assert min(r["unused_pivot_gap_mm"] for r in rows) > 1.0
    assert min(r["stud_to_axle_gap_mm"] for r in rows) > 1.0
    assert min(r["cover_margin_mm"] for r in rows) > 0.40
    assert min(r["upper_arch_to_ring_xy_bound_mm"] for r in rows) > 1.64
    overhang = m.CROWN_DEPTH + wire.ARCH + wire.WIRE / 2 - h.THICK
    free_cap = h.CAP - h.LAYERS[1][0] - h.THICK - h.PLAY - overhang
    free_bridge = h.LAYERS[-1][0] - h.PLAY - overhang - h.BRIDGE
    assert min(free_cap, free_bridge) > 1.59
    with ProcessPoolExecutor(4) as pool:
        cases = sum(pool.map(solids, range(47)))
    assert cases == 47 * 7
    # The nominal cap cover hides the stud and ring on the outer lobe.
    inner_tip = h.LAYERS[-1][0] - h.PLAY - h.STUD_H - h.BRIDGE
    outer_tip = h.CAP - h.LAYERS[1][0] - h.THICK - h.PLAY - h.STUD_H
    assert min(inner_tip, outer_tip) > 0.19
    # Use a meridional section of the printed lip, including both travel limits.
    lip = LineString(
        [(h.STUD_D / 2, 1.80), (h.LIP_D / 2, 2.30), (h.LIP_D / 2, h.STUD_H)]
    )
    root = LineString([(2.20, 0), (h.STUD_D / 2, 0.30)])
    post_seat = Point((h.STUD_D + h.RING_D) / 2, h.SEAT + h.PLAY)
    near_root = Point(post_seat.x, h.SEAT - h.PLAY)
    lip_gap = post_seat.distance(lip) - h.RING_D / 2
    root_gap = near_root.distance(root) - h.RING_D / 2
    assert lip_gap > 0.15 and root_gap > 0.30
    axle_seat = Point((h.GROOVE_D + h.RING_D) / 2, 0)
    slope = LineString([(h.GROOVE_D / 2, 0.36), (3.50, 1.0)])
    ramp_gap = axle_seat.distance(slope) - h.RING_D / 2
    assert ramp_gap > 0.08
    projection = screw.SCREW_LENGTH - 2 * m.HEAD_SEAT - screw.NUT_H
    assert abs(projection - 0.8) < 1.0e-5
    with (OUT / "ring-motion.csv").open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows([{k: round(v, 6) for k, v in row.items()} for row in rows])
    data = {
        "counts": report,
        "head_prints": sum(p.qty for p in h.designs().values()),
        "solid_cases": cases,
        "synchronous_cases": 47 * 5,
        "single_lobe_cases": 47 * 2,
        "degrees_per_solid_step": 1.0,
        "planar_poses": len(rows),
        "neutral_length_mm": h.CENTER_LENGTH,
        "ranges": {
            k: [min(r[k] for r in rows), max(r[k] for r in rows)] for k in rows[0]
        },
        "inner_stud_to_bridge_min_mm": inner_tip,
        "outer_stud_to_cap_min_mm": outer_tip,
        "upper_arch_upper_bound_past_lobe_mm": overhang,
        "upper_arch_to_cap_min_mm": free_cap,
        "upper_arch_to_bridge_min_mm": free_bridge,
        "ring_section_to_lip_min_mm": lip_gap,
        "ring_section_to_root_min_mm": root_gap,
        "ring_section_to_groove_ramp_mm": ramp_gap,
        "screw_past_nut_mm": projection,
        "radial_wall_at_groove_mm": (h.GROOVE_D - m.BORE) / 2,
        "limits": "Ideal tangent paths, nominal 1 mm section and rigid axes. No rubber force or retention, fatigue, sag or tolerance prediction. Wire paths require separate checks.",
    }
    (OUT / "head-checks.json").write_text(json.dumps(data, indent=2) + "\n")
    print(json.dumps(data, indent=2))
    return data


if __name__ == "__main__":
    run()
