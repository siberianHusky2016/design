"""Motion, bearing assembly and A1 extrusion checks for the wide Blue .3 head.

Run these commands from the repository root with the CAD environment active.

    python -m design.products.blockdiamond.compact.revision.head_checks
    python -m design.products.blockdiamond.compact.revision.printing --slicer "$SLICER"
    python -m design.products.blockdiamond.compact.revision.head_checks --slices
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product

import numpy as np
import shapely as sh
from shapely import affinity
from shapely.geometry import LineString, box

from design.components.hardware import screw, wire
from design.core.geometry import circle, mesh_of

from ... import assembly as a
from ... import model as m
from ... import plates as base
from ...bars.plates import nut_shape
from ...direct.checks import wire_hits
from ...fit.checks import taut
from ...rings.plates import Paths
from .. import cam as c
from .. import stack
from ..checks import length, upper_clearance
from . import body, protector
from . import head as h

OUT = a.OUT / "study12"
SAMPLES = 47
PLAYS = [(0.0, 0.0), *product((-h.PLAY, h.PLAY), repeat=2)]


def pose(i):
    """Use the actual moving interfaces and include both upper wire approaches."""
    t = i / (SAMPLES - 1)
    gaps, errors = [], []
    frame = a.Item("01_frame", body.frame(), m.WHITE)
    trigger = a.Item(
        "05_trigger", protector.trigger().translate((0, -h.travel(t), 0)), m.BLACK
    )
    for play in PLAYS:
        items, paths = h.build(t, play)
        items += [frame, trigger]
        bad = a.overlaps(items)
        assert not bad, (i, play, bad)
        wire_hits(items, paths)
        wire_hits(items, {key: taut(path) for key, path in paths.items()})
        for (side, sign), path in paths.items():
            rest, _ = h.lead(0.0, side, sign, play[(sign + 1) // 2])
            errors.append(abs(length(path) - length(rest)))
            gaps.append(upper_clearance(path))
    assert min(gaps) >= wire.WIRE - 1e-7
    assert max(errors) < 1e-6
    return min(gaps), max(errors)


def insertion():
    """Slide each unwired lobe over both journal ends before fitting any rings."""
    stock = h.designs()
    for key, part in stock.items():
        mesh = mesh_of(part.solid)
        mesh.merge_vertices()
        assert mesh.is_volume and mesh.is_watertight and mesh.body_count == 1, key
    parts, _ = h.build(0)
    lobes = [i for i in parts if i.motion == "fan"]
    shafts = [i for i in parts if i.label == "08_axle"]
    count = 0
    for lobe in lobes:
        for offset in np.linspace(h.LENGTH / 2, -h.PLAY, 41):
            slide = lobe.geom.translate((0, 0, lobe.side * lobe.sign * offset))
            for axle in shafts:
                if axle.side == lobe.side:
                    assert (slide ^ axle.geom).volume() < 1e-6
            count += 1
    # At the shoulder limit there must be actual contact. The boss must keep
    # the stud clear of the bridge/cap at the opposite limit.
    frame = body.frame()
    for lobe in lobes:
        shift = lobe.side * lobe.sign * (h.PLAY + 0.02)
        inner = lobe.geom.translate((0, 0, -shift))
        outer = lobe.geom.translate((0, 0, shift))
        assert any((inner ^ axle.geom).volume() > 0.001 for axle in shafts)
        end = (
            frame
            if lobe.sign < 0
            else next(
                p.geom
                for p in parts
                if p.label.endswith("_cap") and p.side == lobe.side
            )
        )
        assert (outer ^ end).volume() > 0.001
    assert h.END - h.PLAY - c.STUD_H > 0
    assert h.BORE > screw.THREAD and stack.BORE > screw.THREAD
    assert h.FLOOR >= 1.49 and stack.HEAD_DEPTH > screw.HEAD_HEIGHT
    assert stack.NUT_DEPTH > stack.TIP + screw.NUT_H
    assert np.isclose(
        screw.SCREW_LENGTH, 2 * (h.CAP + h.FLOOR) + screw.NUT_H + stack.TIP
    )
    bolts = [i.geom for i in parts if i.label == "14_axle_screw"]
    for bolt in bolts:
        assert np.isclose(
            bolt.bounding_box()[2], -stack.head_seat(True) - screw.NUT_H - stack.TIP
        )
    return count


def local_ring(t):
    line = LineString(c.ring_path(h.BLUE, t, 1, 1)[:, :2])
    return affinity.rotate(
        affinity.translate(line, xoff=c.H), h.BLUE.sweep * t, origin=(0, 0)
    )


def dimensions():
    rows = []
    outline = circle(h.BOSS_D) & box(-5, -5, h.BOSS_FLAT, 5)
    for t in np.linspace(0.0, 1.0, 741):
        tread = affinity.rotate(c.outline(h.BLUE), -h.BLUE.sweep * t, origin=(-c.H, 0))
        ring = local_ring(t)
        rows.append(
            [
                2 * tread.bounds[2],
                h.travel(t),
                100 * (c.path_length(h.BLUE, t) / c.NATURAL - 1),
                ring.distance(outline) - c.RING_D / 2,
            ]
        )
    span, travel, stretch, margin = np.array(rows).T
    assert np.all(np.diff(travel) > 0) and np.all(np.diff(stretch) > 0)
    assert np.isclose(span[0], h.BLUE.span, atol=0.01) and np.min(margin) > (
        h.PIVOT_D / 2 - stack.AXLE_R
    )
    assert np.max(span - np.minimum.accumulate(span)) < 0.005
    chord = [length(taut(h.upper(t, 1, 1)[0])) for t in (0.0, 1.0)]
    return {
        "lobe_span_mm": np.round(span[[0, -1]], 3).tolist(),
        "lobe_thickness_mm": h.THICK,
        "axial_width_mm": round(
            2 * stack.head_seat(True) + stack.HEAD_DEPTH + stack.NUT_DEPTH, 3
        ),
        "clamp_mm": round(2 * (h.CAP + h.FLOOR), 3),
        "screw_past_nut_mm": stack.TIP,
        "trigger_pull_mm": round(travel[-1], 4),
        "straight_lead_pull_mm": round(chord[0] - chord[1], 4),
        "ring_stretch_percent": np.round(stretch[[0, -1]], 2).tolist(),
        "min_nominal_ring_to_pivot_boss_mm": round(min(margin), 4),
        "cable_marks_mm": {
            key: h.marks(s).round(3).tolist()
            for key, s in [("inner", -1), ("outer", 1)]
        },
    }


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(5) as pool:
        sweep = list(pool.map(pose, range(SAMPLES)))
    report = {
        **dimensions(),
        "assembly_samples": insertion(),
        "poses": len(sweep) * len(PLAYS),
        "axial_play_each_way_mm": h.PLAY,
        "approaches": ["formed", "straight"],
        "minimum_wire_center_distance_upper_loop_mm": round(
            min(x for x, _ in sweep), 6
        ),
        "maximum_wire_length_drift_mm": max(y for _, y in sweep),
        "scope": "Prescribed motion of the head, frame, trigger, cables and six crimp envelopes. No print errors, friction, elastic force, retention or fatigue simulated.",
    }
    (OUT / "head-checks.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


def inspect_boss(p, pivot, hand, ring_lines):
    """Probe deposited material across the relieved land and around its bore."""
    local = p.q[:, :2] - pivot
    mask = p.model & (p.z > h.THICK + 0.001) & (np.linalg.norm(local, axis=1) < 4.3)
    beads = p.q[mask]
    z = beads[:, 5]
    lines = (beads[:, :4].reshape(-1, 2, 2) - pivot) * [hand, 1]
    surfaces = sh.buffer(sh.linestrings(lines), beads[:, 4] / 2, quad_segs=12)
    widths, layers = [], []
    for level in np.unique(z):
        material = sh.union_all(surfaces[z == level])
        for y in (-0.6, 0, 0.6):
            chord = material & LineString([(3.0, y), (4.1, y)])
            assert chord.geom_type == "LineString" and chord.length > 0.32, (
                level,
                chord,
            )
            widths.append(chord.length)
        layers.append(material)
    assert len(layers) >= 20
    projected = sh.union_all(layers)
    margin = min(sh.distance(projected, ring_lines)) - c.RING_D / 2
    assert margin > h.PIVOT_D / 2 - stack.AXLE_R, margin
    return min(widths), margin


def check_land(p, center, z):
    """Require a common circle of bearing material on the mating faces."""
    theta = np.deg2rad(np.arange(0, 360, 5))
    points = sh.points(np.c_[np.cos(theta), np.sin(theta)] * 3.31 + center)
    zone = p.layer(z) & (np.linalg.norm(p.q[:, :2] - center, axis=1) < 4.4)
    distance = sh.distance(points[:, None], p.lines[zone]) - p.q[zone, 4] / 2
    worst = np.max(np.min(distance, axis=1))
    assert worst < 0, (center, z, worst)


def inspect_lobe(p, obj, hand, ring_lines):
    center = np.asarray(h.lobe().bounding_box()).reshape(2, 3).mean(axis=0)[:2]

    def at(xy):
        return obj["center"] + (xy - center) * [hand, 1]

    pivot = at([-c.H, 0])
    check_land(p, pivot, 0.2)
    slot = LineString(
        [
            pivot + m.polar(stack.PITCH, angle) * [hand, 1]
            for angle in np.linspace(0, h.BLUE.sweep, 169)
        ]
    )
    # The first 0.30 mm contains the relief over the root of the shoulder.
    ports = [
        p.radius(*at(c.eye(h.BLUE, 0) + s * wire.PAIR * c.axis(h.BLUE, 0))) * 2
        for s in m.SIDES
    ]
    assert min(ports) > wire.WIRE
    stud = p.radial_envelope(*at(c.stud(h.BLUE, 0)), p.z > h.THICK + 0.001, 2.5)
    neck = [r for z, r in stud.items() if 0.35 < z - h.THICK < 1.35]
    assert len(neck) >= 9 and max(stud.values()) - max(neck) > 0.40
    wall, clearance = inspect_boss(p, pivot, hand, ring_lines)
    return {
        "pivot_radius": p.radius(*pivot),
        "pivot_mouth_radius": p.radius(*pivot, p.model & (p.z <= 0.3001)),
        "slot_radius": p.clearance(slot),
        "mouth_radius": p.clearance(slot, p.model & (p.z <= 0.3001)),
        "wire_port_diameter": min(ports),
        "flat_wall_min": wall,
        "ring_to_flat": clearance,
    }


def inspect_shaft(p, obj):
    x, y = obj["center"]
    radii = p.radial_envelope(x, y, p.model, 3.8)
    z, r = np.array(sorted(radii.items())).T
    assert np.isclose(z[-1], h.LENGTH)
    middle = z - 0.05 - h.LENGTH / 2
    collar = abs(middle) < 1.45
    assert min(r[collar]) > 3.33 and max(r[~collar]) < 3.2
    for lip in (min(z[collar]), max(z[collar])):
        check_land(p, [x, y], lip)
    # Keep the first overhanging perimeter at least partly on the previous layer.
    rise = np.max(np.diff(r))
    assert rise < 0.30, rise
    journal = abs(middle) > 1.65
    seat = abs(abs(middle) - (h.LENGTH / 2 - h.GROOVE)) < 0.4
    assert seat.sum() >= 14 and abs(r[seat] - stack.GROOVE_D / 2).max() < 0.05
    # Check each sleeve really has a first-layer brim and both grooves print.
    assert np.any(
        ~p.model & ~p.support & (p.distances(x, y) < 3.5) & np.isclose(p.z, 0.2)
    )
    return {
        "journal_radius": max(r[journal]),
        "rise": rise,
        "mouth_root_radius": max(r[~collar]),
        "screw_bore": p.radius(x, y) * 2,
        "groove_min": 2 * min(r[seat]),
        "groove_max": 2 * max(r[seat]),
    }


def inspect_caps(p, obj, nut):
    cx, cy = obj["center"]
    result = []
    for sign in m.SIDES:
        x = cx + sign * c.H
        dist = p.distances(x, cy)
        seat = p.z[p.model & (dist < 3.2)].max()
        assert np.isclose(seat, h.FLOOR)
        upper = p.model & (p.z > seat + 0.001) & (dist < 5.2)
        if nut:
            margin = p.clearance(nut_shape(x, cy, screw.NUT_AF), upper)
            assert p.z[upper].max() - seat > screw.NUT_H + stack.TIP
        else:
            margin = min(dist[upper]) - screw.HEAD_DIAMETER / 2
            assert p.z[upper].max() - seat > screw.HEAD_HEIGHT
        assert margin > 0
        result.append((2 * p.radius(x, cy), margin))
    return result


def plate_paths(name):
    d = OUT / "slices" / name
    job = json.loads((d / "job.json").read_text())
    gcode = d / "plate_1.gcode"
    assert sha256(gcode.read_bytes()).hexdigest() == job["gcode_sha256"]
    assert (
        sha256((OUT / "plates" / job["file"]).read_bytes()).hexdigest() == job["sha256"]
    )
    assert np.isclose(job["layer_mm"], 0.1)
    paths = Paths(list(base.paths(gcode)))
    for obj in job["objects"]:
        assert (
            sha256((OUT / "stl" / obj["stl"]).read_bytes()).hexdigest()
            == obj["source_sha256"]
        )
        yield int(obj["stl"][:2]), obj, paths


def sliced():
    """Run after printing --slicer. Use real line widths on all three plates."""
    ring_lines = np.asarray([local_ring(t) for t in np.linspace(0, 1, 741)])
    lobes = [
        inspect_lobe(p, obj, 1 if n == 6 else -1, ring_lines)
        for n, obj, p in plate_paths("lobes")
    ]
    shafts, passages = [], []
    for n, obj, p in plate_paths("frame"):
        if n == 8:
            shafts.append(inspect_shaft(p, obj))
        if n == 1:
            x, y = obj["center"]
            delta = np.asarray(body.frame().bounding_box()).reshape(2, 3).mean(axis=0)
            passages.extend(
                2 * p.radius(x + s * c.H - delta[0], y - delta[1]) for s in m.SIDES
            )
    caps = {
        n: inspect_caps(p, obj, n == 12)
        for n, obj, p in plate_paths("grip")
        if n in (11, 12)
    }
    assert len(shafts) == len(lobes) == 4 and len(passages) == len(caps) == 2
    bores = [
        *passages,
        *(r["screw_bore"] for r in shafts),
        *(b for cap in caps.values() for b, _ in cap),
    ]
    assert min(bores) > screw.THREAD
    journal = max(row["journal_radius"] for row in shafts)
    root = max(row["mouth_root_radius"] for row in shafts)

    def least(key):
        return min(row[key] for row in lobes)

    result = {
        "max_journal_diameter_mm": 2 * journal,
        "min_pivot_radial_gap_mm": least("pivot_radius") - journal,
        "min_pivot_to_root_radial_gap_mm": least("pivot_mouth_radius") - root,
        "max_axle_radial_layer_step_mm": max(row["rise"] for row in shafts),
        "min_slot_radial_gap_mm": least("slot_radius") - journal,
        "min_slot_mouth_radial_gap_mm": least("mouth_radius") - root,
        "min_wire_port_diameter_mm": least("wire_port_diameter"),
        "min_flat_wall_thickness_mm": least("flat_wall_min"),
        "min_ring_to_flat_gap_mm": least("ring_to_flat"),
        "min_screw_bore_mm": min(bores),
        "min_screw_head_radial_gap_mm": min(g for _, g in caps[11]),
        "min_nut_gap_mm": min(g for _, g in caps[12]),
        "min_groove_diameter_mm": min(row["groove_min"] for row in shafts),
        "max_groove_diameter_mm": max(row["groove_max"] for row in shafts),
    }
    assert min(result.values()) > 0, result
    report = {k: round(float(v), 4) for k, v in result.items()}
    report.update(
        scope="Projected bead widths after removing supports and brims. Includes both stops and the full swept slot. No shrinkage, backlash or physical fit test.",
        copies={
            "lobes": 4,
            "wire_ports": 8,
            "half_axles": 4,
            "axial_bores": 10,
            "caps": 2,
        },
    )
    (OUT / "head-paths.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--slices",
        action="store_true",
        help="Probe the exported G-code instead of running the CAD motion sweep.",
    )
    sliced() if parser.parse_args().slices else run()
