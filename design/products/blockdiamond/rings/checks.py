"""Verify 03 as a moving assembly, including the five complete wire paths."""

import json
from concurrent.futures import ProcessPoolExecutor
from itertools import product

import numpy as np

from design.components.hardware import screw, wire
from design.core.validation import overlaps_box, sweep_wire
from design.products.mildcountry.finger_fit import seat

from .. import assembly as a
from .. import model as m
from .. import spring
from . import cam as c
from . import head


def sweep(path, key):
    # The central splice starts along X. Make its initial tangent transverse to
    # the shared transport seed, then put the swept wire back in world space.
    if key == (0, 0):
        return sweep_wire(path @ c.ROT, wire.WIRE).rotate((0, 0, -90))
    return sweep_wire(path, wire.WIRE)


def wire_hits(items, paths):
    swept = {}
    for key, route in paths.items():
        solid = sweep(route, key)
        for p in items:
            if p.label.startswith("16_") and (p.side, p.sign) == key:
                continue
            if overlaps_box(solid, p.geom):
                overlap = solid ^ p.geom
                assert (
                    overlap.status() == m.md.Error.NoError and overlap.volume() < 1.0e-5
                ), (key, p.label, overlap.volume())
        for other in swept.values():
            if overlaps_box(other, solid):
                assert (other ^ solid).volume() < 1e-5
        swept[key] = solid
    return swept


def position(i):
    t = i / m.SWEEP
    lengths = []
    for play in [(0.0, 0.0), *product((-head.PLAY, head.PLAY), repeat=2)]:
        items, paths = c.build(t, play)
        bad = a.overlaps(items)
        assert not bad, (i, play, bad)
        wire_hits(items, paths)
        lengths.extend(
            np.linalg.norm(np.diff(path, axis=0), axis=1).sum()
            for key, path in paths.items()
            if key != (0, 0)
        )
    return min(lengths), max(lengths)


def gauge(diameter, centre):
    # Finger positions follow the printed wing, not a bounding rectangle.
    grip = c.designs()["05_trigger"].solid.rotate((0, 90, 0))
    s = seat(grip, 1, diameter, centre)
    gaps = []
    for t in np.linspace(0, 1, 47):
        paths = []
        for sign in [-1, 1]:
            line, ends = c.head_lead(t, 1, sign)
            paths.extend([(line, wire.WIRE / 2)])
            for pos, axis in ends:
                paths.append((pos + np.array([[-1.3], [1.3]]) * axis, 1.2))
        paths.append((c.loop()[0] - [0, c.travel(t), 0], wire.WIRE / 2))
        paths.append((np.array([[0, -c.BASE - 0.60 - c.travel(t), 5.35]] * 2), 1.2))
        for path, radius in paths:
            a0 = path[:-1, [2, 1]]
            d = path[1:, [2, 1]] - a0
            diff = np.array([centre, s.height - c.travel(t)]) - a0
            u = np.clip((diff * d).sum(1) / np.maximum((d * d).sum(1), 1e-15), 0, 1)
            gaps.append(
                float(
                    np.min(np.linalg.norm(diff - u[:, None] * d, axis=1))
                    - radius
                    - diameter / 2
                )
            )
    return round(min(gaps), 3)


def run():
    c.OUT.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        spans = np.array(list(pool.map(position, range(47))))
    nominal = [c.head_lead(t, 1, 1)[0] for t in np.linspace(0, 1, 185)]
    nominal_lengths = [
        np.sum(np.linalg.norm(np.diff(q, axis=0), axis=1)) for q in nominal
    ]
    assert np.ptp(nominal_lengths) < 0.15
    lengths = [c.travel(t) for t in np.linspace(0, 1, 185)]
    assert np.min(np.diff(lengths)) > 0
    # A pull on the hidden loop must bear on the groove and lower splice seat.
    bodies = c.designs()
    path, tube = c.loop()
    w = sweep(path, (0, 0))
    for geom, name, dy in [(w, "03_collar", -0.03), (tube, "05_trigger", 0.03)]:
        target = bodies[name].solid
        assert (geom ^ target).volume() < 1.0e-5
        assert (geom.translate([0, dy, 0]) ^ target).volume() > 1e-5
    # During assembly, these parts load over the free rail before the thumb is fitted.
    for name in ["03_collar", "05_trigger"]:
        for dy in np.linspace(0, 100, 51):
            assert (
                bodies[name].solid.translate((0, -dy, 0)) ^ bodies["01_bridge"].solid
            ).volume() < 1.0e-5
    for dy in np.linspace(0, 22, 23):
        assert (
            bodies["02_thumb"].solid.translate((0, -dy, 0)) ^ bodies["01_bridge"].solid
        ).volume() < 1.0e-5
    fit = {f"{d} mm at {c0} mm": gauge(d, c0) for d in [20, 22] for c0 in (27.5, 28.5)}
    assert min(fit.values()) > 0.2
    over = screw.SCREW_LENGTH - 2 * m.HEAD_SEAT - screw.NUT_H
    assert abs(over - 0.8) < 1.0e-6
    radial = spring.ID / 2 - c.LANE - wire.WIRE / 2
    clearance = c.LANE - wire.WIRE / 2 - 2.5
    assert radial > 0.4 and clearance > 1.0
    # Check the incoming long loop against both open mouths before crimping.
    marks, trim = wire.marks(nominal[0], 120.0)
    total = float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())
    results = {
        "scope": "Nominal geometry, common trigger, fixed axes. No measured forces, creep, wear, cable slip, adhesion or retention tests.",
        "positions": len(spans) * 5,
        "wire_paths_per_position": 5,
        "assembly_slide_samples": 125,
        "inner_outer_play_mm": head.PLAY,
        "angle_deg": m.SWEEP,
        "trigger_travel_mm": round(c.travel(1), 4),
        "head_lead_marks_120_mm": marks.round(3).tolist(),
        "lead_length_mm": round(trim, 4),
        "lead_length_delta_nominal_mm": round(float(np.ptp(nominal_lengths)), 4),
        "lead_lengths_with_play_mm": [
            round(float(spans.min()), 4),
            round(float(spans.max()), 4),
        ],
        "trigger_loop_length_mm": round(total, 4),
        "trigger_marks_180_mm": [
            round((180 - total) / 2 + 2, 3),
            round((180 + total) / 2 - 2, 3),
        ],
        "finger_projection_gap_mm": fit,
        "screw_projection_mm": round(over, 3),
        "cover_free_length_mm": spring.FREE,
        "cover_installed_length_mm": c.COVER,
        "cover_preset_mm": round(spring.FREE - c.COVER, 3),
        "nominal_wire_to_sleeve_radial_gap_mm": round(radial, 3),
        "nominal_wire_to_rail_gap_mm": round(clearance, 3),
    }
    (c.OUT / "checks.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    run()
