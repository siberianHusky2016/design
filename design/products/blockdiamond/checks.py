"""Assembly checks for B4. The solver prescribes lobe rotation, not friction or wear."""

import csv
import json
from concurrent.futures import ProcessPoolExecutor
from itertools import pairwise, product

import numpy as np
from shapely.geometry import Point

from design.components.hardware import screw, wire
from design.core.geometry import post
from design.core.validation import overlaps_box, sweep_wire
from design.products.mildcountry.finger_fit import seat

from . import model as m
from . import spring
from .assembly import OUT, build, overlaps, routed
from .spring.checks import rate


def kinematics(t):
    pos = m.pin(t)
    ratio = (m.compression(t + 1.0e-5) - m.compression(t - 1.0e-5)) / (
        m.travel(t + 1.0e-5) - m.travel(t - 1.0e-5)
    )
    comp = m.compression(t)
    height = spring.INSTALLED - comp
    axial = (spring.FREE - height) * rate()
    plate = m.af.rotate(m.outline(), -t * m.SWEEP, origin=(-m.HALF, 0))
    axis_gap = min(plate.distance(Point(x, 0)) - m.AXLE_R for x in [-m.HALF, m.HALF])
    overlap = m.TIP_WIDTH / 2 - abs(pos[0] + m.FINGER_X) - m.SLIDE_GAP
    return {
        "angle_deg": t * m.SWEEP,
        "stroke_mm": m.travel(t),
        "span_mm": plate.bounds[2] * 2,
        "sleeve_mm": height,
        "compression_mm": comp,
        "remaining_gap_mm": spring.gap(height),
        "axial_N": axial,
        "ideal_hand_N": axial * ratio,
        "arm_mm": pos[0] + m.HALF,
        "pin_center_margin_after_slide_mm": overlap,
        "axle_gap_mm": axis_gap,
    }


def fingers(diameter, ctr):
    # Signed distance of projected wire and tube capsules to both finger gauges.
    grip = m.designs()["05_trigger"].solid.rotate((0, 90, 0))
    y = seat(grip, 1, diameter, ctr).height
    gap = np.inf
    for t in np.linspace(0, 1, 47):
        for sign in m.SIDES:
            path, tubes = routed(t, 1, sign)
            center = np.array([ctr, y - m.travel(t)])
            a = list(path[:-1])
            b = list(path[1:])
            r = [wire.WIRE / 2] * len(a)
            for pos, axis in tubes:
                offset = axis * wire.ENVELOPE[1] / 2
                a.append(pos - offset)
                b.append(pos + offset)
                r.append(wire.ENVELOPE[0] / 2)
            u = np.array(a)[:, [2, 1]]
            v = np.array(b)[:, [2, 1]] - u
            diff = center - u
            t0 = np.clip((diff * v).sum(1) / np.maximum((v * v).sum(1), 1.0e-10), 0, 1)
            gap = min(
                gap,
                np.min(
                    np.linalg.norm(diff - t0[:, None] * v, axis=1)
                    - np.array(r)
                    - diameter / 2
                ),
            )
    return round(float(gap), 4)


def checkpose(args):
    index, play = args
    t = index / 24
    items, paths = build(t, play)
    bad = overlaps(items)
    if bad:
        raise AssertionError((t, play, bad))
    tubes = []
    for (side, sign), path in paths.items():
        tube = sweep_wire(path, wire.WIRE)
        for item in items:
            if item.motion == "tube" and (item.side, item.sign) == (side, sign):
                continue
            if overlaps_box(tube, item.geom):
                contact = tube ^ item.geom
                assert (
                    contact.status() == m.md.Error.NoError and contact.volume() < 1.0e-5
                ), (index, play, side, sign, item.label, contact.volume())
        for b in tubes:
            if overlaps_box(tube, b):
                assert (tube ^ b).volume() < 1.0e-5
        tubes.append(tube)
    return index, play


def run():
    modes = [(0.0, 0.0), *product((-0.2, 0.2), repeat=2)]
    work = list(product(range(25), modes))
    with ProcessPoolExecutor(4) as pool:
        actual = list(pool.map(checkpose, work))
    assert actual == work
    sample = [kinematics(float(t)) for t in np.linspace(0, 1, 185)]
    assert all(
        a["stroke_mm"] < b["stroke_mm"]
        and a["span_mm"] > b["span_mm"]
        and a["sleeve_mm"] > b["sleeve_mm"]
        for a, b in pairwise(sample)
    )
    assert min(v["arm_mm"] for v in sample) > 4.5
    assert min(v["pin_center_margin_after_slide_mm"] for v in sample) > 0.30
    assert min(v["axle_gap_mm"] for v in sample) > -0.003
    assert min(v["remaining_gap_mm"] for v in sample) > 1.0
    with (OUT / "travel.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=list(sample[0]))
        w.writeheader()
        for row in sample:
            w.writerow({k: round(v, 7) for k, v in row.items()})
    keys = [
        "angle_deg",
        "stroke_mm",
        "span_mm",
        "sleeve_mm",
        "compression_mm",
        "remaining_gap_mm",
        "axial_N",
        "ideal_hand_N",
        "arm_mm",
        "pin_center_margin_after_slide_mm",
        "axle_gap_mm",
    ]
    numbers = {
        k: [
            round(float(min(v[k] for v in sample)), 5),
            round(float(max(v[k] for v in sample)), 5),
        ]
        for k in keys
    }
    fit = {f"{d} mm at {x} mm": fingers(d, x) for d in [20, 22] for x in [27.5, 28.5]}
    assert min(fit.values()) > 0.2
    # The same screw reaches the same distance past each nut.
    excess = screw.SCREW_LENGTH - 2 * m.HEAD_SEAT - screw.NUT_H
    assert abs(excess - 0.8) < 1.0e-6 and abs(m.NUT - m.TOP - 2 * m.HEAD_SEAT) < 1.0e-6
    # A straight access cylinder (the largest item passing through is the screw dome).
    access = post(7.0, m.TOP + 16.0, -m.TOP).rotate((-90, 0, 0))
    for a in build(0)[0]:
        if a.label in ("14_guide_screw", "15_guide_nut"):
            continue
        if overlaps_box(a.geom, access):
            assert (a.geom ^ access).volume() < 1.0e-5, a.label
    # All four pusher tips have the same rest height and mirror each other.
    # Verify all four actually touch a pin under nominal placement, then at both axial limits.
    contacts = []
    for play in [-0.2, 0.2]:
        for t in (0, 0.5, 1):
            body, _ = build(t, play)
            collar = body[2].geom
            for dx in [-m.SLIDE_GAP, 0, m.SLIDE_GAP]:
                translated = collar.translate((dx, 0, 0))
                for item in body:
                    if item.label.startswith(
                        ("08_", "09_", "10_", "01_")
                    ) and overlaps_box(translated, item.geom):
                        assert (translated ^ item.geom).volume() < 1.0e-5, (
                            item.label,
                            dx,
                        )
                hit = [
                    (translated.translate((0, 0.02, 0)) ^ a.geom).volume()
                    for a in body
                    if a.motion == "fan"
                ]
                assert min(hit) > 1.0e-4, hit
                contacts.append(hit)
    leads = {}
    for k, h in [("inner", -1), ("outer", 1)]:
        points = routed(0, 1, h)[0]
        marks, mm = wire.marks(points)
        lengths = [wire.marks(routed(t, 1, h)[0])[1] for t in np.linspace(0, 1, 47)]
        assert min(marks) > 12 and max(marks) < wire.BLANK - 12
        leads[k] = {
            "open_marks_mm": np.round(marks, 2).tolist(),
            "open_crimp_pitch_mm": round(float(marks[2] - marks[1]), 3),
            "open_path_mm": round(float(mm), 3),
            "estimated_path_change_mm": round(float(np.ptp(lengths)), 4),
        }
    record = {
        "poses": len(sample),
        "solid_and_wire_poses": len(actual),
        "inner_outer_offsets_mm": modes,
        "pin_positive_contact_tests": int(np.size(contacts)),
        "screw_extra_mm": round(excess, 3),
        "ranges": numbers,
        "finger_gap_mm": fit,
        "leads": leads,
        "limits": "Fixed axles. Vary the inner/outer axial offsets in mirrored pairs. No friction, filament-specific data, deformation of the posts, slip, or independent manufacturing errors.",
    }
    (OUT / "checks.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    run()
