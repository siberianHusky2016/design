"""Exercise the assembled B4 with actual wire diameters and lobe end play."""

import json
from concurrent.futures import ProcessPoolExecutor
from itertools import product

import numpy as np

from design.components.hardware import screw, wire
from design.core.validation import overlaps_box, sweep_wire
from design.products.mildcountry.finger_fit import CENTER, clearance, seat

from .. import assembly as a
from .. import model as m
from ..rings import head
from . import cam as c
from . import cover, grip


def wire_hits(items, paths):
    swept = {}
    for key, path in paths.items():
        solid = sweep_wire(path, wire.WIRE)
        assert solid.status() == m.md.Error.NoError and solid.volume() > 0
        for p in items:
            if p.label == "16_upper" and (p.side, p.sign) == key:
                continue
            if p.label == "16_splice" and p.side == key[0]:
                continue
            if overlaps_box(solid, p.geom):
                overlap = solid ^ p.geom
                assert (
                    overlap.status() == m.md.Error.NoError and overlap.volume() < 1.0e-5
                ), (key, p.label, overlap.volume())
        for pair, other in swept.items():
            if overlaps_box(solid, other):
                overlap = solid ^ other
                assert overlap.status() == m.md.Error.NoError
                if not overlap.is_empty():
                    # The conservative 12-sided sweeps are 0.6315 mm across
                    # corners. At the paired tails resolve close calls with
                    # the exact circular wires on their parallel planes.
                    assert key[0] == pair[0]
                    a0, a1 = path, paths[pair]
                    end_z = a0[-1, 2]
                    assert abs(end_z - a1[-1, 2]) > wire.WIRE
                    y0 = overlap.bounding_box()[4]
                    for route in (a0, a1):
                        # Only segments with a point within one wire radius
                        # of this volume can contribute to it.
                        possible = np.minimum(route[1:, 1], route[:-1, 1]) <= y0 + 0.32
                        assert np.allclose(route[1:, 2][possible], route[-1, 2])
                        assert np.allclose(route[:-1, 2][possible], route[-1, 2])
        swept[key] = solid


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
            for path in paths.values()
        )
    return min(lengths), max(lengths)


def grips():
    solid = c.designs()["05_trigger"].solid.rotate((0, 90, 0))
    results = {}
    for center in [27.5, 28.5]:
        seats = [seat(solid, 1, d, center) for d in [20, 22]]
        gaps = []
        for t in np.linspace(0, 1, 47):
            routes, tubes = {}, {}
            for side in m.SIDES:
                for sign in m.SIDES:
                    path, (pos, u) = c.lead(t, side, sign)
                    offset = np.array([0, 0, side * (CENTER - center)])
                    routes[side, sign] = path + offset
                    tubes[side, sign] = [
                        wire.axes_matrix([0, 0, 0], [0, 0, 0], u, pos + offset)
                    ]
                tubes[side, 0] = [
                    wire.axes_matrix(
                        [0, 0, 0],
                        [0, 0, 0],
                        [1, 0, 0],
                        [0, -c.SPLICE - c.travel(t), side * c.SPLICE_Z + offset[2]],
                    )
                ]
            gaps.append(clearance(seats, -c.travel(t), routes, tubes))
        for s, d in zip(seats, np.min(gaps, axis=0), strict=True):
            results[f"{s.diameter} mm at {center} mm"] = round(float(d), 3)
    assert min(results.values()) > 0.2, results
    return results


def run():
    c.OUT.mkdir(parents=True, exist_ok=True)
    bodies = c.designs()
    bar = bodies["05_trigger"].solid
    # The envelope touches the seat. Advancing it 0.02 toward the head must
    # produce interference even with the entire guard and guide omitted.
    for side in m.SIDES:
        sleeve = c.splice(0, side)
        assert (sleeve ^ bar).volume() < 1e-5
        assert (sleeve.translate((0, 0.02, 0)) ^ bar).volume() > 1e-5
    samples = 0
    for name, distance in [("03_fairlead", 100), ("05_trigger", 100), ("02_thumb", 22)]:
        for dy in np.arange(distance + 1):
            assert (
                bodies[name].solid.translate((0, -dy, 0)) ^ bodies["01_bridge"].solid
            ).volume() < 1e-5, (name, dy)
            samples += 1
    for dx in np.arange(16):
        pin = bodies["04_dowel"].solid.translate([dx, 0, 0])
        for name in ["01_bridge", "02_thumb"]:
            assert (pin ^ bodies[name].solid).volume() < 1e-5, (name, dx)
            samples += 1
    fit = grips()
    travel = np.array([c.travel(t) for t in np.linspace(0, 1, 185)])
    assert np.min(np.diff(travel)) > 0.0
    lens = []
    for sign in m.SIDES:
        anchors = []
        for t in np.linspace(0, 1, 185):
            path, _ = c.lead(t, 1, sign)
            # Each lead passes across the matching grip pocket, including
            # its free end. Its contact point travels exactly with the grip.
            assert abs(path[-1, 1] + c.SPLICE + c.travel(t)) < 1e-8
            anchors.append(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())
        lens.append(float(np.ptp(anchors)))
    assert max(lens) < 0.15, lens
    assert abs(c.GUARD - cover.INSTALLED) < 1e-6 and cover.GUIDE == c.BARREL
    over = screw.SCREW_LENGTH - 2 * m.HEAD_SEAT - screw.NUT_H
    assert abs(over - 0.8) < 1e-6
    print("Checks before full sweep passed", fit, flush=True)
    with ProcessPoolExecutor(5) as pool:
        spans = np.array(list(pool.map(position, range(47))))
    results = {
        "scope": "Prescribed motion with round crimp envelopes. No physical test of friction, seating, play in the rail, bonds, ring force, wear or crimp retention.",
        "positions": len(spans) * 5,
        "wire_paths_per_position": 4,
        "assembly_slide_and_pin_samples": samples,
        "inner_outer_play_mm": head.PLAY,
        "angle_deg": m.SWEEP,
        "trigger_travel_mm": round(travel[-1], 4),
        "nominal_lead_length_variation_mm": round(max(lens), 4),
        "lead_lengths_with_play_mm": [
            round(float(spans.min()), 4),
            round(float(spans.max()), 4),
        ],
        "bare_trigger_contact_probe_mm": 0.02,
        "finger_projection_gap_mm": fit,
        "screw_projection_mm": round(over, 3),
        "cover_free_length_mm": cover.FREE,
        "cover_installed_length_mm": c.GUARD,
        "cover_preset_mm": round(cover.FREE - c.GUARD, 3),
        "shoulder_to_lower_crimp_axial_gap_at_full_pull_mm": round(
            grip.STOP - c.SPLICE - travel[-1] - wire.ENVELOPE[0] / 2, 3
        ),
    }
    (c.OUT / "checks.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    run()
