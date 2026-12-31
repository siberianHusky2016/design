"""Assembly, guard retention and optional checks of the centered A1 guard slice.

python -m design.products.blockdiamond.compact.revision.protector_checks [build/blockdiamond/study12/slices]
The clip motion is prescribed. These checks do not establish PETG strength,
fatigue life, physical retention force or print adhesion.
"""

import argparse
import json
from functools import lru_cache
from hashlib import sha256
from itertools import product
from pathlib import Path

import manifold3d as md
import numpy as np
import shapely as sh
from shapely import affinity

from design.components.hardware import wire
from design.core.geometry import mesh_of
from design.core.validation import sweep_wire

from ... import model as m
from ... import plates
from ...fit import cam as stem
from ...fit import cover, cover_print
from . import body, head
from . import protector as p
from .specs import BLUE

ENDS = (p.GUIDE, p.TRIGGER)
HOOKS = list(product(ENDS, m.SIDES))


def free(a, b, label):
    overlap = a ^ b
    assert overlap.status() == md.Error.NoError and overlap.volume() < 1e-6, (
        label,
        overlap.volume(),
    )


def base():
    raw, tied = p.bare_bed(), p.bed()
    for part in (p.guide(), p.trigger(), raw, tied):
        mesh_of(part)
    assert (raw - tied).volume() < 1e-6
    assert (tied - raw).bounding_box()[5] <= p.RAIL_HEIGHT + 1e-6
    assert len(raw.slice(0).decompose()) == cover.TURNS + 1
    assert len(tied.slice(0).decompose()) == 1
    assert len(tied.slice(p.RAIL_HEIGHT + 0.01).decompose()) == cover.TURNS + 1
    return {
        "cad_contact_before_mm2": round(raw.slice(0).area(), 2),
        "cad_contact_after_mm2": round(tied.slice(0).area(), 2),
        "removable_rail_height_mm": p.RAIL_HEIGHT,
        "tabs": 2 * (cover.TURNS + 1),
    }


@lru_cache(None)
def flexure(end, side):
    return p.finger(end, side).refine_to_length(0.32)


def pressed(end, side, distance):
    """Open each finger only as far as the incoming edge needs.

    Local +Y is distance from the seat. The free end continues along the
    tangent of the loaded beam. A 0.05 mm allowance clears the printed edge.
    """
    center = p.REACH
    contact = np.interp(distance - p.EXTENSION - center, [-0.02, 0.64], [p.TIP, 5.43])
    movement = max(0.0, 5.05 - contact) * np.clip(distance / 0.15, 0, 1)
    if not movement:
        return p.finger(end, side)

    def deflect(points):
        at = np.maximum(0, (points[:, 1] - p.ROOT) / (center - 0.30 - p.ROOT))
        scale = np.where(at < 1, 0.5 * at * at * (3 - at), 1 + 1.5 * (at - 1))
        points[:, 0] += movement * scale
        return points

    return flexure(end, side).warp_batch(deflect)


def receivers():
    """Measure the solid land between each rigid cuff window and the helical slit."""
    slits = (
        (cover.body_section().extrude(cover.FREE) - cover.sleeve())
        .rotate((-90, 0, 0))
        .translate((0, -stem.BAR, 0))
    )
    spacing = []
    for end, side in HOOKS:
        window = p.receiver(end, side)
        free(window, p.sleeve(), ("opening", end, side))
        spacing.append(window.min_gap(slits, 5))
        # The tooth must enter the dedicated aperture. Checking only
        # for absence of collisions would miss a finger that stops short.
        tooth = p.place(p.finger(end, side), end, side)
        witness = p.place(
            m.prism(
                sh.box(p.TIP + 0.02, p.REACH - 0.24, 4.94, p.REACH - 0.06),
                p.WIDTH - 0.1,
                -p.WIDTH / 2 + 0.05,
            ),
            end,
            side,
        )
        assert (witness - tooth).volume() < 1e-6
        assert (witness - window).volume() < 1e-6
    land = p.REACH + p.EXTENSION - p.WINDOW / 2
    assert min(spacing) > 1.0 and land >= 1
    return {
        "receiver_count": len(spacing),
        "opening_axial_by_lateral_mm": [p.WINDOW, p.WINDOW_Z],
        "center_from_cuff_tip_mm": round(p.REACH + p.EXTENSION, 3),
        "leading_land_mm": round(land, 3),
        "minimum_window_to_live_slit_mm": round(min(spacing), 4),
    }


def assembly():
    # These two unlatched pieces enter one at a time from the bare thumb end.
    # The frame itself stays in place, including the fixed routing plate.
    guard = p.sleeve()
    free(p.guide(), stem.guide_channels(), "guide bores")
    for offset in np.linspace(0, body.TIP - stem.TOP + 2, 33):
        free(guard.translate((0, -offset, 0)), body.rail(), "slide guard onto rail")
        free(p.trigger().translate((0, -offset, 0)), body.frame(), "slide trigger")
    samples = 0
    closest = p.REACH + p.EXTENSION
    distances = np.unique(
        np.r_[
            np.linspace(0, closest + 1, 37),
            np.linspace(0, 0.25, 17),
            closest + np.linspace(-0.1, 0.6, 19),
        ]
    )
    for end in ENDS:
        for offset in distances:
            moved = guard.translate((0, end * offset, 0))
            free(p.socket(end), moved, ("seat", end, offset))
            for side in m.SIDES:
                finger = p.place(pressed(end, side, offset), end, side)
                free(finger, moved, ("latch", end, side, offset))
            samples += 1
    # Test each tooth by itself, with the cup shifted laterally to either
    # side. An axial withdrawal must meet the lip even at those limits.
    volumes = []
    for end, side in HOOKS:
        tooth = p.place(p.finger(end, side), end, side)
        for dx, dz in product((-0.20, 0.0, 0.20), repeat=2):
            overlap = tooth.translate((dx, -0.50 * end, dz)) ^ guard
            assert overlap.status() == md.Error.NoError and overlap.volume() > 0.10
            volumes.append(overlap.volume())
    return {
        "insertion_positions": samples,
        "individual_withdrawal_checks": len(volumes),
        "withdrawal_test_mm": 0.50,
        "lateral_offsets_each_axis_mm": [-0.2, 0, 0.2],
        "nominal_hook_overlap_mm": round(cover.DEPTH / 2 - p.TIP, 3),
        "prescribed_max_opening_per_finger_mm": round(5.05 - p.TIP, 3),
    }


def travel(spec=BLUE, quick=False):
    gaps, wire_gaps = [], []
    poses = np.linspace(0.0, 1.0, 3 if quick else 47)
    for t in poses:
        pull = head.travel(t, spec=spec)
        sleeve = p.sleeve(pull)
        trigger = p.trigger().translate((0, -pull, 0))
        mesh_of(sleeve)
        free(sleeve, body.frame(), ("frame", t))
        free(sleeve, trigger, ("trigger", t))
        for end, side in HOOKS:
            finger = p.place(p.finger(end, side), end, side)
            if end == p.TRIGGER:
                finger = finger.translate((0, -pull, 0))
            gaps.append(finger.min_gap(sleeve, 1.0))
            # Pulling away from either cuff must still be blocked at extension.
            assert (finger.translate((0, -0.50 * end, 0)) ^ sleeve).volume() > 0.20
        for side, sign in product(m.SIDES, repeat=2):
            path = head.lead(t, side, sign, spec=spec)[0]
            # Start at the flare of the fixed plate, through the active
            # sleeve, and include the bend and return under the trigger.
            start = len(head.upper(t, side, sign, spec=spec)[0]) - 1
            strand = sweep_wire(path[start:], wire.WIRE)
            free(strand, body.frame(), ("frame wire", t, side, sign))
            free(strand, trigger, ("trigger wire", t, side, sign))
            wire_gaps.append(sleeve.min_gap(strand, 1.0))
    assert min(gaps) > 0.15 and min(wire_gaps) > 0.5
    return {
        "poses": len(poses),
        "cover_tip_spacing_mm": [
            round(stem.GUARD + 2 * p.EXTENSION, 3),
            round(stem.GUARD + head.travel(1, spec=spec) + 2 * p.EXTENSION, 3),
        ],
        "cuff_spacing_mm": [
            round(stem.GUARD, 3),
            round(stem.GUARD + head.travel(1, spec=spec), 3),
        ],
        "minimum_hook_gap_mm": round(min(gaps), 4),
        "minimum_guard_wire_gap_mm": round(min(wire_gaps), 4),
    }


def inspect_slice(folder):
    """Check the G-code footprint and clearances of the centered guard job."""
    segments = cover_print.paths(Path(folder))
    assert not {s[-1] for s in segments} & {
        "Brim",
        "Support",
        "Support interface",
        "Skirt",
    }
    raw = np.array([s[:7] for s in segments])
    assert len(np.unique(raw[:, 4])) == 71

    def region(z):
        rows = raw[np.isclose(raw[:, 4], z)]
        return sh.union_all(
            sh.buffer(sh.linestrings(rows[:, :4].reshape(-1, 2, 2)), rows[:, 6] / 2)
        )

    first, second = region(0.2), region(0.4)
    assert first.geom_type == "Polygon" and first.area > 450
    assert len([q for q in sh.get_parts(second) if q.area > 1.0]) == cover.TURNS + 1
    # Leave a measurable ligament from each foot into its respective rail.
    tabs = 0
    for side in m.SIDES:
        centers = p.runners() & sh.LineString([(-20, side * 3.5), (20, side * 3.5)])
        for line in sh.get_parts(centers):
            x = line.centroid.x
            zone = sh.box(x - 0.66, side * 1.85, x + 0.66, side * 4.9)
            paths = sh.get_parts((zone & first).buffer(-0.1))
            assert any(
                q.bounds[1] < min(side * 2.45, side * 4.55)
                and q.bounds[3] > max(side * 2.45, side * 4.55)
                for q in paths
            )
            assert second.contains(sh.Point(x, side * 2.45))
            tabs += 1
    assert tabs == 2 * (cover.TURNS + 1)

    # Simulate clipping off the rails on layer one before the cuff checks.
    trimmed = []
    for x, y, u, v, z, h, w, flow, mode in segments:
        if z <= 0.201:
            bound = 3.22 - w / 2
            line = sh.LineString([(x, y), (u, v)]) & sh.box(
                -16.11 - p.EXTENSION, -bound, 16.11 + p.EXTENSION, bound
            )
            if line.length < 1e-6:
                continue
            (x, y), (u, v) = line.coords
        trimmed.append((x, y, u, v, z, h, w, flow, mode))
    rows = np.array([s[:7] for s in trimmed])
    points = []
    for x, y, u, v, z, h, w in rows:
        n = max(1, int(np.ceil(np.hypot(u - x, v - y) / 0.08)))
        points.extend(
            (x + (u - x) * k / n, y + (v - y) * k / n, z, h, w) for k in range(n + 1)
        )
    track = np.array(points)
    # Intersect the complete deposited bead areas with the center plane.
    # Sampling only centers misses the sides of longitudinal infill lines.
    axis = sh.LineString([(-20, 0), (20, 0)])
    for section in (first, region(13.0)):
        assert len(sh.get_parts(section & axis)) == cover.TURNS + 1
    walls = cover_print.wall_checks(rows, track)
    # The original seat check uses the visible 32.2 mm length. Rebase the
    # extreme faces by each extension for the end-face and seat gauges.
    seat = cover_print.seat_fit(
        [
            (
                x - np.sign(x) * p.EXTENSION,
                y,
                u - np.sign(u) * p.EXTENSION,
                v,
                z,
                h,
                w,
                flow,
                mode,
            )
            for x, y, u, v, z, h, w, flow, mode in trimmed
            if max(abs(x), abs(u)) > cover.FREE / 2 - 2
        ]
    )
    _, y0, _, y1, z, height, width = rows.T

    def clearance(x, y):
        dx = np.maximum(0, np.abs(z - height / 2 - cover.BED_FLAT - y) - height / 2)
        dy = np.maximum(
            0, np.maximum(np.minimum(y0, y1) - x, x - np.maximum(y0, y1)) - width / 2
        )
        return np.hypot(dx, dy).min()

    radius = clearance(0, 0)
    gap = (
        min(
            clearance(x * cover.LANE_X, y * cover.LANE_Z)
            for x, y in product(m.SIDES, repeat=2)
        )
        - wire.WIRE / 2
    )
    assert radius > 3.3 and gap > 0.25
    # Sample the developed helical slit down to both retaining lips.
    x, y, z, h, w = track.T
    turns = cover.turns(np.arctan2(z - h / 2 - cover.BED_FLAT, y)) % 1
    start = cover.RIM + cover.GAP_FREE / 2 + turns * cover.PITCH
    index = np.clip(
        np.rint((x + cover.FREE / 2 - start) / cover.PITCH), 0, cover.TURNS - 1
    )
    spread = (1 + cover.FLATTEN) * cover.PITCH / (2 * np.pi)
    margin = np.abs(x + cover.FREE / 2 - start - index * cover.PITCH) - w / 2
    margin -= spread * np.arcsin(np.hypot(w / 2, h / 2) / radius)
    assert margin.min() > 0.16
    return {
        "first_layer_mm2": round(first.area, 2),
        "first_layer_islands": 1,
        "tabs_checked": tabs,
        "layers": len(np.unique(raw[:, 4])),
        "wire_gap_mm": round(float(gap), 4),
        "minimum_slot_half_gap_mm": round(float(margin.min()), 4),
        "minimum_cuff_margin_mm": seat["minimum_nominal_socket_gap_mm"],
        "midband_radial_samples": walls["midband_radial_samples"],
    }


def _rows(folder, part):
    """Read model paths in plate coordinates relative to the object's center."""
    job = json.loads((folder / "job.json").read_text())
    assert (
        sha256((folder / "plate_1.gcode").read_bytes()).hexdigest()
        == job["gcode_sha256"]
    )
    x, y = next(o["center"] for o in job["objects"] if o["object"].startswith(part))
    data = np.array(
        [
            (x0 - x, y0 - y, x1 - x, y1 - y, z, width)
            for z, feature, width, (x0, y0), (x1, y1), _ in plates.paths(
                folder / "plate_1.gcode"
            )
            if not feature.startswith("Support") and feature not in ("Skirt", "Brim")
        ]
    )
    levels, indices = np.unique(data[:, 4], return_inverse=True)
    heights = np.diff(levels, prepend=0.0)
    return np.c_[data, heights[indices]]


def _beads(rows):
    return sh.union_all(
        sh.buffer(sh.linestrings(rows[:, :4].reshape(-1, 2, 2)), rows[:, 5] / 2)
    )


def _plane(rows, z):
    return _beads(rows[(rows[:, 4] >= z) & (rows[:, 4] - rows[:, 6] < z)])


def _trigger_profiles(rows, stations):
    """Cross-section the upright trigger along its axial print direction."""
    layers = []
    for top in np.unique(rows[:, 4]):
        slab = rows[rows[:, 4] == top]
        layers.append((_beads(slab), top - slab[0, 6], top))
    for z in stations:
        line = sh.LineString([(-7, -z), (7, -z)])
        rectangles = []
        for field, lo, hi in layers:
            for piece in sh.get_parts(field & line):
                if piece.length > 1e-6:
                    rectangles.append(sh.box(piece.bounds[0], lo, piece.bounds[2], hi))
        yield sh.union_all(rectangles)


def _windows(guard):
    """Probe the inner and outer perimeter lines around all four windows."""
    spans, lands = [], []
    for z in (-2.05, -1.61, -0.81, 0.01, 0.81, 1.61, 2.05):
        section = _plane(guard, cover.BED_FLAT - z)
        for end, side in HOOKS:
            cuff = affinity.affine_transform(
                section, [0, side, end, 0, 0, cover.FREE / 2]
            )
            for x in (3.92, 4.78):
                track = sh.LineString([(x, -1.4), (x, 2.10)])
                runs = sorted(
                    (r.bounds[1], r.bounds[3]) for r in sh.get_parts(cuff & track)
                )
                if abs(z) > p.WINDOW_Z / 2:
                    # Both side edges close across the window.
                    assert any(lo < -1.0 and hi > 1.8 for lo, hi in runs)
                else:
                    # Continuous material before and after the aperture.
                    (a, b), (c, d) = runs
                    spans.append(c - b)
                    lands.extend([b - a, d - c])
    assert min(lands) > 0.90 and min(spans) > 1.1 and max(spans) < 1.3
    return {
        "window_perimeter_probes": len(spans),
        "sampled_axial_opening_mm": [round(min(spans), 4), round(max(spans), 4)],
        "sampled_perimeter_land_mm": round(min(lands), 4),
    }


def inspect_catches(folder):
    """Reassemble three sliced parts in longitudinal sections through the teeth."""
    guard = _rows(folder / "guard", "13_")
    frame = _rows(folder / "frame", "01_")
    grip = _rows(folder / "grip", "05_")
    bounds = np.array(body.frame().bounding_box()).reshape(2, 3)
    frame[:, :4] += np.tile(bounds.mean(axis=0)[:2], 2)
    frame[:, 4] += bounds[0, 2]
    frame = frame[
        (frame[:, 4] > -1.5)
        & (frame[:, 4] < 1.8)
        & (np.minimum(frame[:, 1], frame[:, 3]) < -32)
        & (np.maximum(frame[:, 1], frame[:, 3]) > -41)
    ]
    grip[:, 4] += stem.BAR - stem.BASE
    grip = grip[
        (grip[:, 4] > -p.EXTENSION - 0.20)
        & (np.minimum(grip[:, 0], grip[:, 2]) < 7.5)
        & (np.maximum(grip[:, 0], grip[:, 2]) > -7.5)
    ]
    # The two upright trigger teeth must build over several layers. Avoid
    # a full unsupported line at either change from shank to locking lip.
    step = 0.0
    for side in m.SIDES:
        finger = grip[
            (grip[:, 4] > -p.EXTENSION + 0.05)
            & (grip[:, 0] * side > 4.0)
            & (np.abs(grip[:, 1]) < 1.6)
            & (np.abs(grip[:, 3]) < 1.6)
        ]
        inside = []
        for z in np.unique(finger[:, 4]):
            layer = finger[finger[:, 4] == z]
            inside.append(float(np.min(side * layer[:, 0] - layer[:, 5] / 2)))
        step = max(step, float(np.max(-np.diff(inside))))
    assert step < 0.30
    stations = np.arange(-1.35, 1.4, 0.1)
    margins, projections, patches = [], [], []
    for z, trigger in zip(stations, _trigger_profiles(grip, stations), strict=True):
        coil = _plane(guard, cover.BED_FLAT - z)
        guide = affinity.translate(_plane(frame, z), yoff=stem.TOP)
        for end, side in HOOKS:
            # Work in the finger's plane, with +x outward and +y into the coil.
            clip = affinity.scale(
                guide if end == p.GUIDE else trigger,
                xfact=side,
                yfact=end,
                origin=(0, 0),
            )
            finger = clip & sh.box(4.0, -p.EXTENSION + 0.10, 6.6, p.REACH + 1)
            cuff = affinity.affine_transform(coil, [0, side, end, 0, 0, cover.FREE / 2])
            assert not finger.is_empty and not cuff.is_empty
            margins.append(finger.distance(cuff))
            projections.append(cover.DEPTH / 2 - finger.bounds[0])
            patches.append((affinity.translate(finger, yoff=-0.50) & cuff).area)
    assert min(margins) > 0.10 and min(projections) > 0.30 and min(patches) > 0.035
    return {
        **_windows(guard),
        "sliced_sections": len(margins),
        "maximum_trigger_tooth_layer_step_mm": round(step, 4),
        "minimum_sampled_clearance_mm": round(min(margins), 4),
        "minimum_tooth_projection_past_nominal_cuff_mm": round(min(projections), 4),
        "minimum_contact_area_at_0p5mm_withdrawal_mm2": round(min(patches), 4),
    }


def run(slices=None):
    report = {
        "base": base(),
        "receivers": receivers(),
        "retention": assembly(),
        "stroke": travel(),
    }
    if slices:
        report["slice"] = inspect_slice(slices / "guard")
        report["catches"] = inspect_catches(slices)
    report["scope"] = (
        "Prescribed flexible motion and geometric checks. Test adhesion, flex, "
        "insertion and release force, return and fatigue on a physical print."
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slices", type=Path, nargs="?")
    args = parser.parse_args()
    summary = json.dumps(run(args.slices), indent=2)
    if args.slices:
        (args.slices.parent / "protector-checks.json").write_text(summary + "\n")
    print(summary)
