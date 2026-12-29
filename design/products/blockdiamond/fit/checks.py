"""Check the pinned guide and complete flexible B4 with actual wire diameters and lobe end play."""

import json
from concurrent.futures import ProcessPoolExecutor
from itertools import product

import numpy as np
from shapely.geometry import Point

from design.components.hardware import screw, wire
from design.products.mildcountry.finger_fit import CENTER, clearance, seat

from .. import assembly as a
from .. import model as m
from ..direct.checks import wire_hits
from ..rings import head
from . import cam as c
from . import cover, grip


def taut(route):
    first = int(np.argmin(abs(route[:, 1] + c.ENTRY)))
    assert abs(route[first, 1] + c.ENTRY) < 1.0e-6
    # 65–66 is the second pass of the upper crimp.
    return np.vstack([route[:67], route[first:]])


def straightening(t):
    u = c.upper(t, 1, 1)[0]
    return c.reach(t) - float(np.linalg.norm(np.diff(taut(u), axis=0), axis=1).sum())


def position(i):
    t = i / m.SWEEP
    lengths = []
    for play in [(0.0, 0.0), *product((-head.PLAY, head.PLAY), repeat=2)]:
        items, paths = c.build(t, play)
        bad = a.overlaps(items)
        assert not bad, (i, play, bad)
        wire_hits(items, paths)
        # The visible bend is not mechanically constrained. Check the
        # straight chord from the crimp exit to the same inlet as well.
        chords = {key: taut(line) for key, line in paths.items()}
        wire_hits(items, chords)

        lookup = {p.label: p for p in items}
        guide = lookup["03_fairlead"]
        assert guide.motion == "fixed" and lookup["04_guide_pin"].motion == "fixed"
        assert abs(guide.geom.bounding_box()[4] + c.ENTRY) < 1e-6
        bridge = lookup["13_sleeve"].geom.bounding_box()
        assert (
            abs(bridge[4] + c.TOP) < 1e-5
            and abs(bridge[1] + c.BAR + c.travel(t)) < 1e-5
        )
        for (side, sign), line in paths.items():
            # Is the moving trigger paid by the shorter upper run? Check
            # actual 3D arc lengths for all five lobe-play combinations.
            fixed_length = np.linalg.norm(
                np.diff(c.lead(0, side, sign, play[(sign + 1) // 2])[0], axis=0), axis=1
            ).sum()
            assert (
                abs(np.linalg.norm(np.diff(line, axis=0), axis=1).sum() - fixed_length)
                < 1.0e-6
            )
            for station in [c.TOP, c.BAR + c.travel(t)]:
                assert (
                    np.min(
                        np.linalg.norm(
                            line - [sign * c.LANE_X, -station, side * c.LANE_Z], axis=1
                        )
                    )
                    < 1e-7
                )
        lengths.extend(
            np.linalg.norm(np.diff(path, axis=0), axis=1).sum()
            for path in paths.values()
        )
    for stop in (0.0, 1.0):
        single = [
            p if p.side == 1 and p.sign == 1 else q
            for p, q in zip(c.head_parts(t), c.head_parts(stop), strict=True)
        ]
        assert not a.overlaps([a.Item("bridge", c.bridge(), m.WHITE), *single])
    return min(lengths), max(lengths)


def grips():
    solid = c.designs()["05_trigger"].solid.rotate((0, 90, 0))
    results = {}
    for center in [18.5, 19.5]:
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
    # The pin enters from the back. Its axis is clear of the four conduits.
    for dx in np.arange(21):
        pin = c.upper_pin().translate((-dx, 0, 0))
        for name in ["01_bridge", "03_fairlead"]:
            assert (pin ^ bodies[name].solid).volume() < 1e-5, (name, dx)
            samples += 1
    # The through-pin stops the guide in both axial directions. Move the
    # seated pin first, then the loose guide, through the combined allowance.
    play = (c.DOWEL_BORE - 2.2) / 2
    for direction in (-1, 1):
        joint = c.upper_pin().translate((0, play * direction, 0))
        assert (joint ^ c.bridge()).volume() < 1.0e-5
        assert (
            c.upper_pin().translate((0, (play + 0.03) * direction, 0)) ^ c.bridge()
        ).volume() > 1.0e-5
        shifted = c.guide().translate((0, (2 * play + 0.03) * direction, 0))
        assert (joint ^ shifted).volume() > 1.0e-5
    # Retain the seven existing head part types, including both bars.
    from hashlib import sha256

    unchanged = []
    for path in (c.OUT / "stl").glob("*.stl"):
        if path.name[:2] == "13":
            continue
        ref = c.OUT.parent / "square/stl" / path.name
        if (
            ref.exists()
            and sha256(path.read_bytes()).digest() == sha256(ref.read_bytes()).digest()
        ):
            unchanged.append(path.name[:2])
    assert sorted(unchanged) == [f"{i:02d}" for i in range(6, 13)], unchanged
    for p in c.display_parts([], 0.0):
        for part in c.build(0.0)[0]:
            assert (p.geom ^ part.geom).volume() < 1.0e-5, (p.label, part.label)
    for station in [0.01, 0.50, 1.19]:
        section = cover.sleeve().slice(station)
        old = cover.sleeve().slice(cover.FREE - station)
        assert (section - old).area() + (old - section).area() < 1e-4
    cuff_clear = min(
        cover.aperture().boundary.distance(Point(x * c.LANE_X, y * c.LANE_Z))
        - wire.WIRE / 2
        for x in m.SIDES
        for y in m.SIDES
    )
    assert cuff_clear > 0.3
    chord_loss = [straightening(t) for t in np.linspace(0, 1, 47)]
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
    assert max(lens) < 1.0e-7, lens
    assert abs(c.GUARD - cover.INSTALLED) < 1e-6 and cover.FREE == cover.INSTALLED
    lobe_gap = min(
        c.ENTRY + p.geom.bounding_box()[1]
        for t in np.linspace(0, 1, 47)
        for p in head.build(t)
        if p.motion == "fan"
    )
    assert lobe_gap - 2 * play > 1.0
    # Measure the tangent changes in the guide independently of the helix.
    p = c.fan_curve()
    ab, bc, ac = p[1:-1] - p[:-2], p[2:] - p[1:-1], p[2:] - p[:-2]
    radius = np.prod([np.linalg.norm(v, axis=1) for v in [ab, bc, ac]], axis=0) / (
        2 * np.linalg.norm(np.cross(ab, bc), axis=1)
    )
    tangent = np.diff(p, axis=0)
    tilt = np.degrees(
        np.arctan2(np.linalg.norm(tangent[:, [0, 2]], axis=1), -tangent[:, 1])
    )
    over = screw.SCREW_LENGTH - 2 * m.HEAD_SEAT - screw.NUT_H
    assert abs(over - 0.8) < 1e-6
    print("Checks before full sweep passed", fit, flush=True)
    with ProcessPoolExecutor(5) as pool:
        spans = np.array(list(pool.map(position, range(47))))
    results = {
        "scope": "Prescribed motion with round crimp envelopes. No physical test of friction, seating, play in the rail, bonds, ring force, wear or crimp retention.",
        "positions": len(spans) * 5,
        "wire_paths_per_position": 4,
        "extra_straight_approach_cases": len(spans) * 5,
        "approach_shortening_open_and_pulled_mm": [
            round(chord_loss[i], 4) for i in [0, -1]
        ],
        "straight_approach_stroke_mm": round(
            c.travel(1) - chord_loss[0] + chord_loss[-1], 4
        ),
        "additional_single_lobe_cases": 94,
        "head_parts_unchanged_from_09": sorted(unchanged),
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
        "cover_pulled_mm": round(c.GUARD + travel[-1], 4),
        "head_to_guide_minimum_axial_gap_mm": round(lobe_gap, 4),
        "guide_design_station_mm": c.ENTRY,
        "cross_pin_station_mm": c.ANCHOR,
        "combined_centered_pin_slack_per_direction_mm": round(2 * play, 4),
        "max_guide_centerline_tilt_deg": round(float(tilt.max()), 3),
        "min_sampled_guide_centerline_bend_radius_mm": round(float(radius.min()), 3),
        "helix_to_wire_nominal_radial_gap_mm": round(cuff_clear, 4),
        "shoulder_to_lower_crimp_axial_gap_at_full_pull_mm": round(
            grip.STOP - c.SPLICE - travel[-1] - wire.ENVELOPE[0] / 2, 3
        ),
    }
    (c.OUT / "checks.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    run()
