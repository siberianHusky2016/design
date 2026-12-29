"""Dimension checks and motion sweep for three souvenir cams in millimeters."""

import json
from concurrent.futures import ProcessPoolExecutor
from itertools import product

import numpy as np
import trimesh as tm
from shapely import affinity
from shapely.geometry import LineString, Point

from design.components.hardware import wire

from .. import assembly as a
from .. import model as m
from ..direct.checks import wire_hits
from ..fit.checks import taut
from ..fit.families import mild
from . import cam as c
from . import stack


def length(line):
    return np.linalg.norm(np.diff(line, axis=0), axis=1).sum()


def upper_clearance(path):
    """Exact closest distance between the two polyline legs of one upper loop."""
    # Each segment pair gives a convex quadratic over a unit square.
    # Inspect its four edges and any interior stationary point.
    p, q = path[:19], path[47:69]
    u = np.diff(p, axis=0)[:, None, :]
    v = np.diff(q, axis=0)[None, :, :]
    w = p[:-1, None, :] - q[None, :-1, :]

    def dot(u, v):
        return np.sum(u * v, axis=-1)

    aa, ab, bb, ac, bc = dot(u, u), dot(u, v), dot(v, v), dot(u, w), dot(v, w)

    def gap(x, y):
        return np.linalg.norm(
            w + np.asarray(x)[..., None] * u - np.asarray(y)[..., None] * v, axis=-1
        )

    det = aa * bb - ab**2
    det = np.where(det > 1e-14, det, np.nan)
    x = (ab * bc - bb * ac) / det
    y = (aa * bc - ab * ac) / det
    closest = np.where(
        (x >= 0) & (x <= 1) & (y >= 0) & (y <= 1), gap(x, y), np.inf
    ).min()
    for k in (0.0, 1.0):
        closest = min(
            closest,
            gap(k, np.clip((bc + k * ab) / bb, 0, 1)).min(),
            gap(np.clip((k * ab - ac) / aa, 0, 1), k).min(),
        )
    return float(closest)


def pose(pair):
    spec, i = pair
    t = i / 46.0
    gaps = []
    errors = []
    for play in [(0.0, 0.0), *product([-stack.PLAY, stack.PLAY], repeat=2)]:
        items, paths = c.build(spec, t, play)
        bad = a.overlaps(items)
        assert not bad, (spec.key, i, play, bad)
        chords = {k: taut(v) for k, v in paths.items()}
        for choice in (paths, chords):
            wire_hits(items, choice)
        if play == (0.0, 0.0):
            long = (
                c.head_parts(spec, t, play, True) + items[len(c.head_parts(spec, t)) :]
            )
            assert not a.overlaps(long)
            for choice in (paths, chords):
                wire_hits(long, choice)
        by_name = {p.label: p for p in items}
        assert (
            by_name["03_fairlead"].motion == by_name["04_guide_pin"].motion == "fixed"
        )
        sleeve = by_name["13_sleeve"].geom.bounding_box()
        assert abs(sleeve[4] + c.stem.TOP) < 1e-5
        assert abs(sleeve[1] + c.stem.BAR + c.travel(spec, t)) < 1e-5
        for (side, sign), path in paths.items():
            ref = c.lead(spec, 0, side, sign, play[(sign + 1) // 2])[0]
            errors.append(abs(length(path) - length(ref)))
            if side == 1:
                gaps.append(upper_clearance(path))
            for station in (c.stem.TOP, c.stem.BAR + c.travel(spec, t)):
                q = [sign * c.stem.LANE_X, -station, side * c.stem.LANE_Z]
                assert np.min(np.linalg.norm(path - q, axis=1)) < 1e-7
    assert max(errors) < 1e-6, (spec.key, i, max(errors))
    assert min(gaps) > wire.WIRE - 1e-7, (spec.key, i, min(gaps))
    for stop in (0.0, 1.0):
        single = [
            p if p.side == p.sign == 1 else q
            for p, q in zip(
                c.head_parts(spec, t), c.head_parts(spec, stop), strict=True
            )
        ]
        assert not a.overlaps([a.Item("bridge", c.bridge(), m.WHITE), *single])
    return min(gaps), max(errors)


def dims(spec):
    measures = []
    for t in np.linspace(0, 1, 741):
        shape = affinity.rotate(c.outline(spec), -spec.sweep * t, origin=(-c.H, 0))
        path = LineString(c.ring_path(spec, t, 1, 1)[:, :2])
        saddle = LineString(
            [c.eye(spec, t) + d * wire.ARCH * c.axis(spec, t) for d in c.SIDES]
        )
        measures.append(
            [
                2 * shape.bounds[2],
                c.travel(spec, t),
                100 * (c.path_length(spec, t) / c.NATURAL - 1),
                path.distance(saddle) - 0.5 - wire.WIRE / 2,
                path.distance(Point(-c.H, 0)) - 0.5 - stack.FLANGE_R,
            ]
        )
    widths, travel, stretch, loop, flange = np.array(measures).T
    assert abs(widths[0] - spec.span) < 0.01
    # Tread serrations can move the tangent by a few microns.
    ripple = max(widths - np.minimum.accumulate(widths))
    assert (
        ripple < 0.005 and np.all(np.diff(travel) > 0) and np.all(np.diff(stretch) > 0)
    )
    assert min(loop) > 0 and min(flange) > 0 and min(stretch) > 0
    for p in c.display_parts(spec, [], 0.0):
        for part in c.build(spec, 0.0)[0]:
            assert (p.geom ^ part.geom).volume() < 1e-5, (p.label, part.label)
    for side in c.SIDES:
        splice = c.splice(spec, 0, side)
        assert (c.stem.trigger() ^ splice).volume() < 1e-5
        assert (c.stem.trigger() ^ splice.translate((0, 0.02, 0))).volume() > 1e-5
    chord = [length(taut(c.upper(spec, t, 1, 1)[0])) for t in (0, 1)]
    body = tm.load_scene(c.OUT / spec.key / "open.glb").extents * 1000
    assert abs(body[0] - spec.span) < 0.01
    assert np.isclose(body[2], 48.0, atol=0.01)
    return {
        "open_lobes_mm": round(widths[0], 3),
        "pulled_lobes_mm": round(widths[-1], 3),
        "pulled_head_including_bars_mm": round(
            max(widths[-1], stack.PITCH + 2 * stack.BAR_R), 3
        ),
        "open_height_mm": round(body[1], 3),
        "max_tread_ripple_mm": round(ripple, 5),
        "travel_mm": round(travel[-1], 4),
        "straight_lead_travel_mm": round(chord[0] - chord[1], 4),
        "sleeve_at_full_pull_mm": round(c.stem.GUARD + travel[-1], 4),
        "sweep_deg": spec.sweep,
        "ring_stretch_percent": np.round(stretch[[0, -1]], 2).tolist(),
        "ring_to_wire_saddle_mm": round(min(loop), 3),
        "ring_to_pivot_flange_mm": round(min(flange), 3),
    }


def run():
    report = {
        "scope": "Prescribed CAD poses only. Does not test printed tolerances, friction, elasticity, crimping, retention, wear or fatigue.",
        "short": stack.checks(False),
        "long": stack.checks(True),
        "sizes": {},
    }
    with ProcessPoolExecutor(10) as pool:
        jobs = {
            s: [pool.submit(pose, (s, i)) for i in range(47)] for s in c.SIZES.values()
        }
        for s, futures in jobs.items():
            row = dims(s)
            print(s.key, row, flush=True)
            bounds = np.array([f.result() for f in futures])
            row.update(
                positions=235,
                alternate_screw_positions=47,
                extra_single_lobe_checks=94,
                approaches=["formed", "straight"],
                play_mm=stack.PLAY,
                min_paired_wire_centers_mm=round(float(bounds[:, 0].min()), 6),
                max_wire_length_drift_mm=float(bounds[:, 1].max()),
            )
            report["sizes"][s.key] = row
            print(s.key, "complete", flush=True)
    small = min(mild(i) for i in (1, 2, 3))
    large = max(r["open_lobes_mm"] for r in report["sizes"].values())
    assert large < small
    report.update(
        smallest_MildCountry_opening_mm=round(small, 3),
        family_gap_mm=round(small - large, 3),
    )
    (c.OUT / "checks.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    run()
