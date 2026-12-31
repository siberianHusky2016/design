"""Motion, bearing assembly and A1 extrusion checks for all Study 12 heads.

Run these commands from the repository root with the CAD environment active.

    python -m design.products.blockdiamond.compact.revision.head_checks
    python -m design.products.blockdiamond.compact.revision.printing --slicer "$SLICER"
    python -m design.products.blockdiamond.compact.revision.head_checks --slices
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from itertools import product
from pathlib import Path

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
from .specs import BLUE, SIZES, STROKE

OUT = a.OUT / "study12"
SAMPLES = 47
PLAYS = [(0.0, 0.0), *product((-h.PLAY, h.PLAY), repeat=2)]


def pose(i, spec=BLUE):
    """Use the actual moving interfaces and include both upper wire approaches."""
    t = i / (SAMPLES - 1)
    gaps, errors = [], []
    frame = a.Item("01_frame", body.frame(), m.WHITE)
    trigger = a.Item(
        "05_trigger", protector.trigger().translate((0, -h.travel(t, spec), 0)), m.BLACK
    )
    for play in PLAYS:
        items, paths = h.build(t, play, spec)
        items += [frame, trigger]
        bad = a.overlaps(items)
        assert not bad, (i, play, bad)
        wire_hits(items, paths)
        wire_hits(items, {key: taut(path) for key, path in paths.items()})
        for (side, sign), path in paths.items():
            rest, _ = h.lead(0.0, side, sign, play[(sign + 1) // 2], spec)
            errors.append(abs(length(path) - length(rest)))
            gaps.append(upper_clearance(path))
    assert min(gaps) >= wire.WIRE - 1e-7
    assert max(errors) < 1e-6
    return min(gaps), max(errors)


def insertion(spec=BLUE):
    """Slide each unwired lobe over both journal ends before fitting any rings."""
    stock = h.designs(spec)
    for key, part in stock.items():
        mesh = mesh_of(part.solid)
        mesh.merge_vertices()
        assert mesh.is_volume and mesh.is_watertight and mesh.body_count == 1, key
    parts, _ = h.build(0, spec=spec)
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


def local_ring(t, spec=BLUE):
    line = LineString(c.ring_path(spec, t, 1, 1)[:, :2])
    return affinity.rotate(
        affinity.translate(line, xoff=c.H), spec.sweep * t, origin=(0, 0)
    )


def dimensions(spec=BLUE):
    rows = []
    outline = circle(h.BOSS_D) & box(-5, -5, h.BOSS_FLAT, 5)
    for t in np.linspace(0.0, 1.0, 741):
        tread = affinity.rotate(h.outline(spec), -spec.sweep * t, origin=(-c.H, 0))
        ring = local_ring(t, spec)
        rows.append(
            [
                # The opposite pair is mirrored. Either the trailing tab
                # or the curved tread can set the full width at a given pose.
                2 * max(-tread.bounds[0], tread.bounds[2]),
                h.travel(t, spec),
                100 * (c.path_length(spec, t) / c.NATURAL - 1),
                ring.distance(outline) - c.RING_D / 2,
            ]
        )
    span, travel, stretch, margin = np.array(rows).T
    assert np.all(np.diff(travel) > 0) and np.all(np.diff(stretch) > 0)
    assert np.isclose(span[0], spec.span, atol=0.01) and np.min(margin) > (
        h.PIVOT_D / 2 - stack.AXLE_R
    )
    assert np.max(span - np.minimum.accumulate(span)) < 0.005
    assert np.isclose(span[-1], spec.closed_span, rtol=0, atol=0.005)
    assert np.isclose(travel[-1], STROKE, rtol=0, atol=1e-8)
    assert 0 < min(stretch) <= max(stretch) < 100
    for sign in m.SIDES:
        assert np.allclose(h.marks(sign, spec), h.marks(sign, BLUE), rtol=0, atol=1e-8)
    chord = [length(taut(h.upper(t, 1, 1, spec=spec)[0])) for t in (0.0, 1.0)]
    return {
        "size": spec.key,
        "sweep_deg": spec.sweep,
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
            key: h.marks(s, spec).round(3).tolist()
            for key, s in [("inner", -1), ("outer", 1)]
        },
    }


def stop_contact(spec):
    # The stop slot is deliberately longer than the working stroke by
    # 0.41 degrees on each side. Probe beyond both ends at all three
    # axial positions. Both cuts must actually strike the slotted shaft.
    pivot = -c.H
    shaft = h.axle().translate((c.H, 0, stack.BRIDGE))
    volumes = []
    for angle in (-0.60, spec.sweep + 0.60):
        for play in (-h.PLAY, 0, h.PLAY):
            lobe = h.lobe(spec).translate((-pivot, 0, 0)).rotate((0, 0, -angle))
            lobe = lobe.translate((pivot, 0, h.PLANE + h.GAP / 2 + play))
            volumes.append((shaft ^ lobe).volume())
    assert min(volumes) > 0.001, volumes
    return round(min(volumes), 5)


def run(spec=BLUE, output=OUT, quick=False):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    angles = [0, SAMPLES // 2, SAMPLES - 1] if quick else range(SAMPLES)
    with ProcessPoolExecutor(min(5, len(angles))) as pool:
        sweep = list(pool.map(partial(pose, spec=spec), angles))
    report = {
        **dimensions(spec),
        "minimum_slot_interference_0_60_deg_past_ends_mm3": stop_contact(spec),
        "assembly_samples": insertion(spec),
        "poses": len(sweep) * len(PLAYS),
        "axial_play_each_way_mm": h.PLAY,
        "approaches": ["formed", "straight"],
        "minimum_wire_center_distance_upper_loop_mm": round(
            min(x for x, _ in sweep), 6
        ),
        "maximum_wire_length_drift_mm": max(y for _, y in sweep),
        "scope": "Prescribed motion of the head, frame, trigger, cables and six crimp envelopes. No print errors, friction, elastic force, retention or fatigue simulated.",
    }
    (output / ("head-quick.json" if quick else "head-checks.json")).write_text(
        json.dumps(report, indent=2) + "\n"
    )
    print(json.dumps(report, indent=2))
    return report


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


def red_walls(p, centers, hand):
    """Measure the material between each Red port and its neighboring opening.

    Reconstruct the two channels, complete slot edge and outer tread locally
    from every deposited layer of the lobe. The two probes beyond the bores
    select the actual slot and the outside, not voids in the infill.
    """
    a, b = np.min(centers, axis=0) - 2.6, np.max(centers, axis=0) + 2.6
    region = box(*a, *b)
    limits = p.q[:, :4].reshape(-1, 2, 2)
    near = np.all(limits.max(axis=1) > a - 0.5, axis=1)
    near &= np.all(limits.min(axis=1) < b + 0.5, axis=1)
    q = p.q[p.model & near & (p.z <= h.THICK + 0.001)]
    holes = sh.points(centers)
    targets = sh.points(centers + np.array([[-2.35 * hand, 0], [2.35 * hand, 0]]))
    widths = []
    for z in np.unique(q[:, 5]):
        layer = q[q[:, 5] == z]
        lines = sh.linestrings(layer[:, :4].reshape(-1, 2, 2))
        material = sh.union_all(sh.buffer(lines, layer[:, 4] / 2, quad_segs=8))
        voids = sh.get_parts(region - material)

        def opening(point, voids=voids):
            (cavity,) = voids[sh.contains(voids, point)]
            return cavity

        pair = [
            opening(port).distance(opening(target))
            for port, target in zip(holes, targets, strict=True)
        ]
        assert min(pair) > 0.4, (z, pair)
        widths.append(pair)
    assert len(widths) == 58  # 0.20 first layer + 57 at 0.10 mm
    return {
        "entry_to_slot": widths[0][0],
        "entry_to_tread": widths[0][1],
        "wall_to_slot": min(w[0] for w in widths),
        "wall_to_tread": min(w[1] for w in widths),
    }


def inspect_lobe(p, obj, hand, ring_lines, spec=BLUE):
    center = np.asarray(h.lobe(spec).bounding_box()).reshape(2, 3).mean(axis=0)[:2]

    def at(xy):
        return obj["center"] + (xy - center) * [hand, 1]

    pivot = at([-c.H, 0])
    check_land(p, pivot, 0.2)
    slot = LineString(
        [
            pivot + m.polar(stack.PITCH, angle) * [hand, 1]
            for angle in np.linspace(0, spec.sweep, 169)
        ]
    )
    # The first 0.30 mm contains the relief over the root of the shoulder.
    centers = np.asarray(
        [at(c.eye(spec, 0) + s * wire.PAIR * c.axis(spec, 0)) for s in m.SIDES]
    )
    ports = [p.radius(*point) * 2 for point in centers]
    assert min(ports) > wire.WIRE
    stud = p.radial_envelope(*at(c.stud(spec, 0)), p.z > h.THICK + 0.001, 2.5)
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
        **(red_walls(p, centers, hand) if spec.straight_ports else {}),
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


def plate_paths(name, output):
    d = output / "slices" / name
    job = json.loads((d / "job.json").read_text())
    gcode = d / "plate_1.gcode"
    assert sha256(gcode.read_bytes()).hexdigest() == job["gcode_sha256"]
    assert (
        sha256((output / "plates" / job["file"]).read_bytes()).hexdigest()
        == job["sha256"]
    )
    assert np.isclose(job["layer_mm"], 0.1)
    paths = Paths(list(base.paths(gcode)))
    for obj in job["objects"]:
        assert (
            sha256((output / "stl" / obj["stl"]).read_bytes()).hexdigest()
            == obj["source_sha256"]
        )
        yield int(obj["stl"][:2]), obj, paths


def sliced(spec=BLUE, output=OUT):
    """Run after printing --slicer. Use real line widths on all three plates."""
    output = Path(output)
    shared = (
        output if (output / "slices" / "frame").is_dir() else output.parent / "shared"
    )
    ring_lines = np.asarray([local_ring(t, spec) for t in np.linspace(0, 1, 741)])
    lobes = [
        inspect_lobe(p, obj, 1 if n == 6 else -1, ring_lines, spec)
        for n, obj, p in plate_paths("lobes", output)
    ]
    shafts, passages = [], []
    for n, obj, p in plate_paths("frame", shared):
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
        for n, obj, p in plate_paths("grip", shared)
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
    if spec.straight_ports:
        result.update(
            min_first_layer_to_slot_mm=least("entry_to_slot"),
            min_first_layer_to_tread_mm=least("entry_to_tread"),
            min_port_wall_to_slot_mm=least("wall_to_slot"),
            min_port_wall_to_tread_mm=least("wall_to_tread"),
        )
    assert min(result.values()) > 0, result
    report = {k: round(float(v), 4) for k, v in result.items()}
    report.update(
        size=spec.key,
        scope="Projected bead widths after removing supports and brims. Includes both stops and the full swept slot. No shrinkage, backlash or physical fit test.",
        copies={
            "lobes": 4,
            "wire_ports": 8,
            "half_axles": 4,
            "axial_bores": 10,
            "caps": 2,
        },
    )
    (output / "head-paths.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--slices",
        action="store_true",
        help="Probe the exported G-code instead of running the CAD motion sweep.",
    )
    parser.add_argument("--size", choices=SIZES, default="blue")
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    if args.slices:
        sliced(SIZES[args.size], args.output)
    else:
        run(SIZES[args.size], args.output, args.quick)
