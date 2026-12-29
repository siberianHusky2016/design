"""Inspect an offline A1 slice, including its bed layout and moving clearances."""

import json
import re
from collections import defaultdict
from itertools import combinations
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import shapely as sh
from scipy.optimize import brentq

from design.components.hardware import screw
from design.products.toytem.interfaces import SLEEVE_R

from . import interfaces as dims
from .export import layout, logo_geometry
from .parts import frame as chassis
from .parts.geometry import rot
from .parts.lines import WIRE
from .specs import SPRING_IDS

FIELDS = re.compile(r"([XYZEIJ])([-+.\d]+)")


def arc_bounds(start, end, fields, clockwise):
    """Account for arc turns in Studio's support paths, including extrema."""
    origin = np.asarray(start) + [fields["I"], fields["J"]]
    d = np.array([start, end]) - origin
    start_a, end_a = np.arctan2(d[:, 1], d[:, 0])
    sign = -1 if clockwise else 1
    sweep = sign * (end_a - start_a) % (2 * np.pi)
    cardinal = np.arange(4) * np.pi / 2
    hit = cardinal[(sign * (cardinal - start_a)) % (2 * np.pi) <= sweep]
    extrema = origin + np.linalg.norm(d[0]) * np.c_[np.cos(hit), np.sin(hit)]
    points = np.vstack([start, end, extrema])
    return *points.min(0), *points.max(0)


def check_roof(paths, eye, y, close, opening, *, walls_only=False):
    """Follow each strand at the crown back to material on both shoulders."""
    z = paths[:, 4]
    previous = paths[eye & np.isclose(z, close - 0.2)]
    supports = sh.linestrings(previous[:, :4].reshape(-1, 2, 2))
    crosses = (paths[:, 1] > y) != (paths[:, 3] > y)
    bridges = np.flatnonzero(eye & crosses & (z == close))
    assert len(bridges) >= 2, "Missing roof paths"
    anchored = []
    for idx in bridges:
        # A crossing is sometimes split into many short line segments.
        # Trace both ends to the material on the previous layer.
        lands = []
        for step in (-1, 1):
            start, end = (
                (slice(0, 2), slice(2, 4)) if step == 1 else (slice(2, 4), slice(0, 2))
            )
            j = idx
            direction = 1 if paths[j, end][1] > y else -1
            while True:
                p = paths[j, end]
                if abs(p[1] - y) >= opening[int(direction > 0)] - 0.3:
                    gap = (
                        sh.distance(supports, sh.Point(p))
                        - (previous[:, 5] + paths[j, 5]) / 2
                    )
                    if gap.min() <= 0:
                        lands.append(True)
                        break
                j += step
                if (
                    z[j] != close
                    or np.linalg.norm(paths[j, start] - p) > 0.002
                    or (paths[j, end][1] - y) * direction <= 0
                ):
                    # A deliberately short extrusion at a perimeter seam
                    # can finish on an earlier supported path in this same
                    # layer. Require overlap at the endpoint itself, and
                    # confirm the earlier bead has material directly below.
                    previous_rows = paths[: min(j, idx)]
                    earlier = previous_rows[previous_rows[:, 4] == close]
                    offsets = np.linalg.norm(earlier[:, :2] - p, axis=1)
                    seams = earlier[
                        offsets < np.minimum(earlier[:, 5], paths[j - step, 5]) / 2
                    ]
                    lands.append(
                        any(
                            (
                                sh.distance(
                                    supports, sh.LineString(q[:4].reshape(2, 2))
                                )
                                - (previous[:, 5] + q[5]) / 2
                            ).min()
                            <= 0
                            for q in seams
                        )
                    )
                    break
        if all(lands):
            anchored.append(idx)
        else:
            assert not walls_only, ("unsupported socket ledge", paths[idx])
            # A narrower central fill strand may end short of the shoulder.
            # Require contact with earlier anchored strands along its length.
            assert len(anchored) >= 2, "Unanchored first bridge"
            neighbors = paths[anchored]
            lines = sh.linestrings(neighbors[:, :4].reshape(-1, 2, 2))
            fill = sh.points(np.linspace(paths[idx, :2], paths[idx, 2:4], 101))
            gap = (
                sh.distance(fill[:, None], lines)
                - (neighbors[:, 5] + paths[idx, 5]) / 2
            )
            assert np.all((gap <= 0).sum(axis=1) >= 2), "Detached infill across bridge"
    assert len(anchored) >= 2
    return len(bridges)


def fork_windows(spec):
    """Use the two through-openings visible from the side of the finished frame.

    The thumb saddle hides part of the lower opening. The projected silhouette
    locates the actual accessible part instead of assuming a fixed station.
    """
    rings = spec.frame().project().to_polygons()
    area = sh.build_area(sh.MultiLineString([np.vstack([r, r[0]]) for r in rings]))
    bounds = chassis.fork().bounding_box()
    windows = []
    for region in sh.get_parts(area):
        for ring in region.interiors:
            _, lo, _, hi = ring.bounds
            if bounds[1] < lo and hi < bounds[4]:
                windows.append((lo + hi) / 2)
    assert len(windows) == 2, windows
    return sorted(windows, reverse=True)


def check_fork(origin, lo, hi, paths, spec):
    """Check all four unsupported roofs where the fork crosses its windows."""
    z = paths[:, 4]
    x, y, h = origin
    bounds = chassis.fork().bounding_box()
    for at in fork_windows(spec):
        section = y + at
        for side, name in dims.SIDE:
            a, b = sorted((x - side * bounds[2], x - side * bounds[5]))
            leg = (hi[:, 0] > a - 0.5) & (lo[:, 0] < b + 0.5)
            over = leg & (lo[:, 1] <= section) & (hi[:, 1] >= section) & (z > h)
            cap = z[over].min()
            last = leg & np.isclose(z, cap - 0.2)
            opening = (
                section - hi[last & (hi[:, 1] < section), 1].max(),
                lo[last & (lo[:, 1] > section), 1].min() - section,
            )
            assert not np.any(last & over)
            strands = check_roof(paths, leg, section, cap, opening)
            print(f"{name} fork Y{at:.2f} · {strands} paths at Z{cap:g}")


def check_eyes(origin, lo, hi, paths):
    """Sweep a 10 × 1 mm rectangle through both eyes along the axle.

    Bed X is assembly -Z. Use the full projected bead boxes from |Z| 16
    through the outside of each eye.
    """
    z, brim = paths[:, 4], paths[:, 6]
    x, y, h = origin
    y += dims.EYE_Y
    eye_box = chassis.lower_eye().bounding_box()
    inner, outer = eye_box[2] - 1.5, eye_box[5] + 3.3

    def gap(mask, name):
        assert not np.any(mask & (lo[:, 1] <= y) & (hi[:, 1] >= y)), (
            name,
            "blocked eye",
        )
        lower = hi[mask & (hi[:, 1] < y), 1].max()
        upper = lo[mask & (lo[:, 1] > y), 1].min()
        return y - lower, upper - y

    # With the arch raised, the two feet start as separate islands. Each
    # floor must connect to its own collar without the brim or supports.
    mid = (paths[:, :2] + paths[:, 2:4]) / 2
    lower = (
        (abs(mid[:, 0] - x) < outer)
        & (mid[:, 1] < origin[1] + chassis.fork().bounding_box()[4])
        & (brim == 0)
    )
    for level in (0.2, 0.4):
        base = paths[lower & (z == level)]
        outlines = sh.buffer(
            sh.linestrings(base[:, :4].reshape(-1, 2, 2)), base[:, 5] / 2, quad_segs=8
        )
        islands = sh.get_parts(sh.union_all(outlines))
        for side, name in dims.SIDE:
            stations = (y, y + 0.75 * (eye_box[4] - dims.EYE_Y))
            probes = [
                sh.LineString([(x - side * inner, t), (x - side * outer, t)])
                for t in stations
            ]
            assert any(
                all(probe.intersects(island) for probe in probes) for island in islands
            ), (name, level, "detached eye")

    for side, name in dims.SIDE:
        start, stop = sorted((x - side * inner, x - side * outer))
        eye = (hi[:, 0] > start) & (lo[:, 0] < stop)
        # Each 0.2 mm layer ends at the G-code Z value.
        depth = eye & (z > h - 0.5) & (z - 0.2 < h + 0.5)
        span = eye & (hi[:, 1] > y - 5) & (lo[:, 1] < y + 5)

        ends = gap(depth, name)
        assert min(ends) > 5, (name, "ribbon width", ends)
        bottom = z[span & (z <= h)].max()
        top = z[span & (z > h)].min() - 0.2
        assert bottom < h - 0.5 and top > h + 0.5, (
            name,
            "ribbon thickness",
            bottom,
            top,
        )
        # The last open layer gives the unsupported distance at the crown.
        across = eye & (lo[:, 1] <= y) & (hi[:, 1] >= y)
        close = z[across & (z > h)].min()
        last = eye & np.isclose(z, close - 0.2)
        opening = gap(last, name)
        count = check_roof(paths, eye, y, close, opening)
        # At the center of each eye, check for a printed floor and an
        # external brim on both sides of it.
        first = eye & (z == 0.2) & ((paths[:, 1] > y) != (paths[:, 3] > y))
        base = first & (brim == 0)
        edge = first & (brim > 0)
        assert np.any(base) and np.any(edge), (name, "eye missing from first layer")
        assert (
            lo[edge, 0].min() < lo[base, 0].min()
            and hi[edge, 0].max() > hi[base, 0].max()
        )
        print(
            f"{name} eye · {sum(ends):.2f} mm across a 1 mm ribbon, "
            f"{top - bottom:.2f} mm height over 10 mm, {count} paths bridge {sum(opening):.2f} mm at Z{close:g}"
        )


def check_bores(group, lo, hi, paths, spec):
    """Estimate horizontal openings from conservative bead boxes in bed axes.

    Use the full bead footprint of each toolpath and the full 0.2 mm
    layer height. This detects a missing opening, but cannot predict sag.
    """

    z = paths[:, 4]

    def diameter(axis, start, end, offset, height):
        other = 1 - axis
        mask = (hi[:, axis] > start) & (lo[:, axis] < end)
        side = np.maximum(
            0, np.maximum(lo[mask, other] - offset, offset - hi[mask, other])
        )
        level = np.maximum(0, np.maximum(z[mask] - 0.2 - height, height - z[mask]))
        return 2 * np.hypot(side, level).min()

    # Bed axes for the frame are (-Z, Y, X) in assembly coordinates.
    # Use the axle as the origin even when the two faces differ in depth.
    x, y, height = spec.frame_origin(group[0])
    axle = diameter(0, x - dims.BASE, x + dims.BASE, y, height)
    check_eyes((x, y, height), lo, hi, paths)
    check_fork((x, y, height), lo, hi, paths, spec)
    pull, ports, turns = [], [], []
    # An open-sided notch can pass a diameter test. Check for deposited
    # walls on both sides, above and below each cable at the throat.
    mid = y + (dims.EXIT + dims.GUIDE) / 2
    throat = (lo[:, 1] <= mid) & (mid <= hi[:, 1])
    for side, _ in dims.SIDE:
        for i, (hand, _) in enumerate(dims.ROWS):
            args = 1, y + dims.EXIT, y + dims.GUIDE, x - side * dims.LANES[i]
            u, v = args[-1], height - hand * dims.PULL_X
            pull.append(diameter(*args, v))
            horizontal = throat & (z >= v) & (z - 0.2 <= v)
            vertical = throat & (lo[:, 0] <= u) & (hi[:, 0] >= u)
            walls = [
                u - hi[horizontal & (hi[:, 0] < u), 0].max(),
                lo[horizontal & (lo[:, 0] > u), 0].min() - u,
                v - z[vertical & (z < v)].max(),
                z[vertical & (z > v)].min() - 0.2 - v,
            ]
            assert min(walls) > 0 and max(walls) < 2, (side, hand, "guide wall", walls)
            if len(group) < 3:
                continue
            # Both trigger halves are turned 90 degrees in the plate layout.
            trigger = group[1 + i].body
            a, b = trigger.bounds
            wing = spec.grip.wing(i == 0)
            edge = a[0] + wing.bounding_box()[4]
            height_at_wire = (
                dims.LEAD_X if i == 0 else -dims.LEAD_X - wing.bounding_box()[0]
            )
            center = (a[1] + b[1]) / 2
            sign = -side
            for at, entry in (
                (dims.LEAD_Z, dims.PULL_Y),
                (dims.RETURN_Z, dims.RETURN_Y),
            ):
                ports.append(
                    diameter(
                        0,
                        edge - entry,
                        edge - dims.TROUGH_Y,
                        center + sign * at,
                        height_at_wire,
                    )
                )
            # Test the complete semicircular wire centerline inside the
            # underside trough, including both legs just below the bores.
            radius = (dims.RETURN_Z - dims.LEAD_Z) / 2
            arc = np.linspace(0, np.pi, 81)
            turn = sh.LineString(
                np.c_[
                    edge
                    - np.r_[
                        dims.TROUGH_Y,
                        dims.TURN_Y - radius * np.sin(arc),
                        dims.TROUGH_Y,
                    ],
                    center
                    + sign
                    * np.r_[
                        dims.LEAD_Z,
                        dims.LEAD_Z + radius * (1 - np.cos(arc)),
                        dims.RETURN_Z,
                    ],
                ]
            )
            nearby = (
                (hi[:, 0] > edge - dims.TROUGH_Y - 2)
                & (lo[:, 0] < b[0] + 0.1)
                & (hi[:, 1] > a[1])
                & (lo[:, 1] < b[1])
                & (abs(z - height_at_wire) < 2.5)
            )
            local = paths[nearby]
            beams = sh.linestrings(local[:, :4].reshape(-1, 2, 2))
            horizontal = np.maximum(0, sh.distance(beams, turn) - local[:, 5] / 2)
            vertical = np.maximum(0, abs(local[:, 4] - 0.1 - height_at_wire) - 0.1)
            turns.append(np.hypot(horizontal, vertical).min() - WIRE / 2)
    print(
        f"Estimated openings in mm: axle {axle:.2f}, four pull guides {np.round(pull, 2)}"
    )
    assert axle > 7 and len(pull) == 4 and min(pull) > 1.22
    if ports:
        print(f"Smallest trigger port {min(ports):.2f} mm")
        assert len(ports) == 8 and min(ports) > WIRE
        assert len(turns) == 4 and min(turns) > 0, ("obstructed U-turn", turns)
        print(f"Minimum clearance around the four wire turns {min(turns):.3f} mm")


def check_legs(rows, x, y):
    """Scan both upper legs at quarter-millimeter stations through the trim."""
    samples = y + np.arange(dims.TRIM_LOW + 0.5, dims.TRIM_HIGH - 0.5, 0.25)
    mid = (rows[:, 0] + rows[:, 2]) / 2
    for z in dims.RAIL_BED + np.array([0.2, 2.2, 4.4]):
        spans = []
        for sign, _ in dims.SIDE:
            leg = rows[((x - mid) * sign > 0) & np.isclose(rows[:, 4], z)]
            for k in samples:
                # Take intersections with the horizontal scan line, then
                # include the bead radii on the two outside paths.
                p = leg[(leg[:, 1] > k) != (leg[:, 3] > k)]
                assert len(p), (sign, k, z, "missing frame path")
                u = p[:, 0] + (p[:, 2] - p[:, 0]) * (k - p[:, 1]) / (p[:, 3] - p[:, 1])
                spans.append((u + p[:, 5] / 2).max() - (u - p[:, 5] / 2).min())
        print(f"Frame legs · minimum width {min(spans):.2f} mm at Z{z:g}")


def check_pivots(group, paths, spec):
    """Check the vertical dowels, blind seats and simultaneous straight stroke.

    Use the largest deposited pin radius for the full stroke. The ends of
    each slot are stops, so find contact from mid-travel in both directions.
    """
    frame, *wings = group[:3]
    x, y, _ = spec.frame_origin(frame)
    all_mids = (paths[:, :2] + paths[:, 2:4]) / 2
    material = paths[:, 6] == 0

    def within(part):
        lo, hi = part.body.bounds[:, :2]
        return paths[material & ((lo < all_mids) & (all_mids < hi)).all(axis=1)]

    def nearby(rows, x, y, height=0):
        # Include long paths crossing the test region even if both endpoints
        # are outside the circular area swept by the pin.
        a = np.minimum(rows[:, :2], rows[:, 2:4])
        b = np.maximum(rows[:, :2], rows[:, 2:4])
        keep = ((a < [x + 4, y + 4]) & (b > [x - 4, y - height - 4])).all(axis=1)
        return sh.linestrings(rows[keep, :4].reshape(-1, 2, 2)), rows[keep, 5] / 2

    def check_steps(beads, u, v):
        # Sample all eight directions just inside the first circular wall.
        # The long ledges print first, then the cross-ledges, then the ring.
        # A circular path at 2.8 would start in midair above the rail slot.
        angles = np.arange(8) * np.pi / 4
        probes = sh.points(np.c_[u + 2.27 * np.cos(angles), v + 2.27 * np.sin(angles)])
        for z, order in ((2.6, 0), (2.8, 2), (3.0, 4), (3.2, 8)):
            lines, widths = nearby(beads[np.isclose(beads[:, 4], z)], u, v)
            hit = (sh.distance(probes[:, None], lines) < widths + 0.04).any(axis=1)
            want = np.zeros(8, bool)
            if order:
                want[:: 8 // order] = True
            assert np.array_equal(hit, want), (u, v, z, hit)

        # On a tapered shoulder a ledge can have the expected outline yet
        # turn back in air. Follow the three perimeter tracks on either
        # side of the cut to both ends. Ignore the later diagonal fill.
        prev = np.isclose(beads[:, 4], 2.6)
        across = (beads[:, 1] > v) != (beads[:, 3] > v)
        rows = np.flatnonzero(across & np.isclose(beads[:, 4], 2.8))
        x, y, xx, yy = beads[rows, :4].T
        offset = x + (xx - x) * (v - y) / (yy - y) - u
        for sign in (-1, 1):
            mask = prev.copy()
            mask[rows] = (sign * offset > 2.04) & (sign * offset < 3.25)
            assert check_roof(beads, mask, v, 2.8, (0, 0), walls_only=True) == 3

    def check_floor(beads, u, v, sign):
        # The Ø1.88 pull channel passes above the Ø4.08 blind socket.
        # Test all five layers separating them over their common footprint.
        cable_v = v + sign * (dims.LEAD_Z - dims.RADIUS)
        channel = sh.box(
            u + dims.PIVOT_Y - dims.PULL_Y,
            cable_v - 0.94,
            u + dims.PIVOT_Y - dims.TROUGH_Y,
            cable_v + 0.94,
        )
        witness = sh.Point(u, v).buffer(2.04).intersection(channel)
        assert witness.area > 0
        fills = []
        for z in np.arange(4.8, dims.LEAD_X - 0.94 + 0.1, 0.2):
            lines, widths = nearby(beads[np.isclose(beads[:, 4], z)], u, v)
            material = sh.union_all(sh.buffer(lines, widths, quad_segs=8))
            fills.append(witness.intersection(material).area / witness.area)
        assert len(fills) >= 5 and min(fills) > 0.95, ("thin pivot floor", u, v, fills)
        return min(fills)

    def travel(channel, u, v, radius):
        lines, widths = nearby(channel, u, v, dims.STROKE)
        middle = dims.STROKE / 2

        def gap(pull):
            ref = (u, v - middle)
            segment = (
                sh.Point(ref) if pull == middle else sh.LineString([ref, (u, v - pull)])
            )
            return (sh.distance(lines, segment) - widths - radius).min()

        assert gap(middle) > 0
        return (
            brentq(gap, -1, middle),
            brentq(gap, middle, dims.STROKE + 1),
            gap(middle),
        )

    channel, halves = within(frame), [within(p) for p in wings]
    check_legs(channel, x, y)
    if not wings:
        return
    pins = [p for p in group if p.label.startswith(("14 ", "15 "))]
    assert len(pins) in (0, 2)
    for index, (side, name) in enumerate(dims.SIDE):
        # The upgrade uses the original pin pair. Gauge its new seats and
        # guide slots against the nominal size when the pins are not on the bed.
        if pins:
            pin = pins[index]
            label = pin.label
            rows = within(pin)
            endpoints = rows[:, :4].reshape(-1, 2, 2)
            center = pin.body.bounds.mean(0)[:2]
            r = np.linalg.norm(endpoints - center, axis=2) + rows[:, 5, None] / 2
            radius = r.max()
            assert np.allclose(
                np.unique(rows[:, 4]), np.arange(0.2, pin.body.extents[2] + 0.01, 0.2)
            )
            assert np.isclose(radius, dims.PIN_R, atol=0.05)
        else:
            label = name + " nominal pin"
            radius = dims.PIN_R
        clearance, floors = [], []
        for i, (part, beads) in enumerate(zip(wings, halves, strict=True)):
            # Normalize both orientations to height from the mating seam.
            # The one-screw rear body prints on the closed outside face.
            back_down = i == 1
            sign = -side
            if back_down:
                beads = beads.copy()
                beads[:, 4] = np.round(
                    -spec.grip.wing(False).bounding_box()[0] + 0.2 - beads[:, 4], 4
                )
            u = (
                part.body.bounds[0, 0]
                + spec.grip.wing(i == 0).bounding_box()[4]
                - dims.PIVOT_Y
            )
            v = part.body.bounds.mean(0)[1] + sign * dims.RADIUS
            if not back_down:
                check_steps(beads, u, v)
            floors.append(check_floor(beads, u, v, sign))
            lines, widths = nearby(beads[beads[:, 4] <= 4.4], u, v)
            clearance.append(
                (sh.distance(lines, sh.Point(u, v)) - widths - radius).min()
            )
        assert min(clearance) > 0, (label, clearance)

        # Either tilt direction brings the pin inward by the same amount.
        # Compare each pin's available slot travel at the two lateral limits.
        starts, ends, margins = [], [], []
        for tilt in (0, dims.MAX_TILT):
            u = x - side * dims.RADIUS * np.cos(np.radians(tilt))
            first, last, margin = travel(channel, u, y + dims.PIVOT_Y, radius)
            starts.append(first)
            ends.append(last)
            margins.append(margin)
        print(
            f"{label} · OD {2 * radius:.3f} mm, minimum radial seat gap {min(clearance):.3f} mm, "
            f"straight travel {ends[0] - starts[0]:.3f} mm, "
            f"midpoint gap at full tilt {margins[1]:.3f} mm, "
            f"minimum floor coverage {min(floors):.1%}"
        )
        assert max(starts) < 0.2 and min(ends) > dims.STROKE - 0.2, (
            label,
            starts,
            ends,
        )


def check_spring(part, paths, spring_spec=None):
    """Trace the strip and the middle of the gap through every strip layer.

    Use the CAD free shape, not the preloaded assembly. Sample at most every
    0.10 mm. Allow half that spacing when testing nominal bead clearance.
    """
    from design.products.toytem.parts import spring

    profile = spring_spec or spring.STRONG
    depth, width = profile.depth, profile.width
    xy = np.array(spring.centerline(0, profile), dtype=float)
    if part.label.startswith("06 "):
        xy[:, 1] *= -1
    angle = np.unwrap(np.arctan2(xy[:, 1], xy[:, 0]))
    angle = abs(angle - angle[0])
    assert np.all(np.diff(angle) > 0) and angle[-1] > 2 * np.pi
    # Exclude the two end bosses. Interpolate the next turn at the same ray.
    angles = angle[(angle > 0.5) & (angle < angle[-1] - 0.5)]
    common = angles[angles + 2 * np.pi <= angles[-1]]

    def positions(q):
        return np.column_stack([np.interp(q, angle, axis) for axis in xy.T])

    gap = (positions(common) + positions(common + 2 * np.pi)) / 2

    def sample(points):
        return sh.get_coordinates(sh.segmentize(sh.LineString(points), 0.10))

    strip = sample(positions(angles))
    probes = sh.points(np.vstack([strip, sample(gap)]))
    clearance = np.inf
    for z in np.arange(0.2, depth + 0.01, 0.2):
        layer = paths[np.isclose(paths[:, 4], z)]
        assert len(layer), (part.label, z)
        lines = sh.linestrings(layer[:, :4].reshape(-1, 2, 2))
        widths = layer[:, 5]
        # Test every nearby bead. The nearest center need not be the widest.
        i, j = sh.STRtree(lines).query(probes, predicate="dwithin", distance=1.5)
        distance = sh.distance(probes[i], lines[j])
        nearest = np.full(len(probes), np.inf)
        np.minimum.at(nearest, i, distance - widths[j] / 2)
        assert nearest[: len(strip)].max() + 0.05 < width / 2, (
            part.label,
            z,
            "missing strip",
        )
        clearance = min(clearance, nearest[len(strip) :].min() - 0.05)
        assert clearance > 0, (part.label, z, "closed turn gap")
    print(
        f"{part.label} · {round(depth / 0.2)} strip layers, gap center about {clearance:.2f} mm from nominal beads"
    )


def check_lobe(number, rows, clock_deg, spring_spec=None):
    """Probe both cable ports, the axle bore and the closed rims on the two faces."""
    from design.products.toytem.parts import spring

    segments = sh.linestrings(rows[:, :4].reshape(-1, 2, 2))

    def gauge(x, y):
        return 2 * (sh.distance(segments, sh.Point(x, y)) - rows[:, 5] / 2).min()

    hand = -1 if number % 2 == 0 else 1
    bore = gauge(0, 0)
    ends = [
        (hand * (dims.PULL[0] + sign * dims.PITCH / 2), dims.PULL[1])
        for sign in (-1, 1)
    ]
    ports = [gauge(*point) for point in ends]
    assert bore > 7 and min(ports) > WIRE, (number, bore, ports)

    def check_rim(z, pocket):
        # A clear probe alone also passes an open notch. The projected
        # beads must leave an independent pocket, including on layer one.
        mask = np.isclose(rows[:, 4], z)
        layer = sh.union_all(sh.buffer(segments[mask], rows[mask, 5] / 2))
        point = pocket.representative_point()
        holes = [
            sh.Polygon(ring)
            for island in sh.get_parts(layer)
            for ring in island.interiors
        ]
        assert any(
            h.contains(point) and 0.6 * pocket.area < h.area < 1.5 * pocket.area
            for h in holes
        ), (number, z, "broken rim or closed pocket")

    check_rim(dims.THICK, sh.LineString(ends).buffer(1.48))
    if hand < 0:
        check_rim(
            0.2,
            sh.affinity.rotate(
                spring.tip_socket(spring_spec or spring.STRONG),
                clock_deg,
                origin=(0, 0),
            ),
        )
    print(
        f"Lobe {number:02} · axle bore {bore:.2f} mm, smallest cable hole {min(ports):.2f} mm"
    )


def check_keys(white, clock_deg, preload):
    """Compare toolpaths of the printed mating sectors in the open pose.

    Project every engaged layer into XY. This checks lateral fit only. The
    physical tip socket may lose depth to sag at the first bridge layer.
    """

    def gap(plug, socket):
        a = sh.linestrings(plug[:, :4].reshape(-1, 2, 2))
        b = sh.linestrings(socket[:, :4].reshape(-1, 2, 2))
        i, j = sh.STRtree(b).query(a, predicate="dwithin", distance=1.25)
        assert len(i), "Missing mating paths"
        return (sh.distance(a[i], b[j]) - (plug[i, 5] + socket[j, 5]) / 2).min()

    hubs, tips = [], []
    for n in SPRING_IDS:
        spring = white[n].copy()
        # The strip is shared. Rotate the printed spring into the installed
        # hub orientation before checking the two mating lobe sectors.
        if clock_deg:
            spring[:, :4] = (spring[:, :4].reshape(-1, 2) @ rot(clock_deg).T).reshape(
                -1, 4
            )
        inner, outer = (white[k + 2 * (n % 2)] for k in (8, 9))
        # The 3.6 mm hub slot is open through its full depth. Only the
        # sector above the outer lobe's 0.6 mm land enters it.
        hub = outer[outer[:, 4] > dims.THICK + 0.6 + 1e-6]
        hubs.append(gap(hub, spring[spring[:, 4] <= 3.6]))
        # Align the free spring tip with the inner lobe's bed-facing pocket.
        # The first twelve 0.20 mm layers are open. The next one closes it.
        tip = spring[spring[:, 4] > 3.6].copy()
        tip[:, :4] = (tip[:, :4].reshape(-1, 2) @ rot(-preload).T).reshape(-1, 4)
        tips.append(gap(tip, inner[inner[:, 4] <= 2.4]))
    assert min(hubs + tips) > 0, (hubs, tips)
    print(f"Projected key clearance in mm: hub {min(hubs):.3f}, tip {min(tips):.3f}")


def check_frame_brims(data, part, spec):
    """Studio reports custom adhesion contours as ordinary model walls."""
    pose = spec.frame().rotate((0, -90, 0)).translate(spec.frame_origin(part))
    ids = np.flatnonzero(data[:, 4] == 0.2)
    rows = data[ids]
    mid = (rows[:, :2] + rows[:, 2:4]) / 2
    # A brim clear of layer one can still fuse along the flared second layer.
    second = data[data[:, 4] == 0.4]
    segments = sh.linestrings(second[:, :4].reshape(-1, 2, 2))
    fills, overlaps = [], []
    for foot, brim in spec.frame_brims(pose, spec.black_brim_width):
        pick = sh.contains_xy(brim, *mid.T)
        assert pick.any() and np.all(rows[pick, 7] == 1)
        beads = sh.linestrings(rows[pick, :4].reshape(-1, 2, 2))
        actual = sh.union_all(sh.buffer(beads, rows[pick, 5] / 2))
        fills.append(actual.intersection(brim).area / brim.area)
        assert actual.distance(foot) > 0.05, "Frame brim merged with the part"
        nearby = sh.dwithin(segments, brim, 1)
        surface = sh.union_all(sh.buffer(segments[nearby], second[nearby, 5] / 2))
        overlaps.append(surface.intersection(actual).area)
        # The eye and clearance checks distinguish model from adhesion lines.
        data[ids[pick], 6] = 1
    assert len(fills) == 3 and min(fills) > 0.90, ("Incomplete frame brim", fills)
    if spec.numbers == {1}:
        assert all(0.1 < a < 3.5 for a in overlaps), ("Check breakaway pads", overlaps)
    print(
        f"Three frame brims · minimum first-layer coverage {min(fills):.1%}, "
        f"layer-two overlap {sum(overlaps):.2f} mm²."
    )


def check_grip_brims(data, group):
    """Test actual bead envelopes, including the recessed field and plug."""
    rows = data[data[:, 6] != 0]
    if len(rows):
        lines = sh.linestrings(rows[:, :4].reshape(-1, 2, 2))
        for part in group:
            if part.label.startswith(("02 ", "03 ", "16 ")):
                gap = (sh.distance(lines, part.footprint) - rows[:, 5] / 2).min()
                assert gap > 1, ("Brim near the trigger", part.label, gap)
    print("Keeper, rear grip and plug · no brim.")


def check_clean_edge(rows):
    """How much of layer two's outer bead has plastic directly under it?"""

    def area(z):
        layer = rows[np.isclose(rows[:, 4], z)]
        assert len(layer) and not layer[:, 6].any()
        lines = sh.linestrings(layer[:, :4].reshape(-1, 2, 2))
        return sh.union_all(sh.buffer(lines, layer[:, 5] / 2))

    first, second = area(0.2), area(0.4)
    outline = sh.Polygon(max(sh.get_parts(second), key=lambda a: a.area).exterior)
    rim = outline - outline.buffer(-0.42)
    coverage = (first & rim).area / rim.area
    assert coverage > 0.60, ("Unsupported cap edge", coverage)
    print(f"Cap · {coverage:.1%} of the outer 0.42 mm of layer two lands on layer one.")


def check_logo(cover, ink, black, depth, grip, *, front=False):
    """Check the actual white paths, the dot center and the next black layer."""

    carrier, emblem, orient = logo_geometry(grip, depth, front=front)

    def layer(distance):
        # Center the first probe half a layer from the visible surface.
        return round(dims.FACE_DEPTH + 0.2 - distance if front else distance, 2)

    def material(rows):
        segments = sh.linestrings(rows[:, :4].reshape(-1, 2, 2))
        return sh.union_all(sh.buffer(segments, rows[:, 5] / 2, quad_segs=10))

    offset = cover.body.bounds[0] - orient(carrier).bounding_box()[:3]
    placed = orient(emblem).translate(offset)
    glyphs = sorted(
        (sh.Polygon(r) for r in placed.slice(layer(0.2) - 0.1).to_polygons()),
        key=lambda p: p.area,
    )
    assert len(glyphs) == 3, "Expected the dot and two arcs"
    levels = np.arange(0.2, depth + 0.01, 0.2)
    assert len(ink) and np.array_equal(
        np.unique(ink[:, 4]), sorted(layer(d) for d in levels)
    )
    # Studio charges the A1 startup test lines to the first spool. Separate
    # them from the small amount of white actually placed inside the cover.
    grams = ink[:, 8].sum() * np.pi * (1.75 / 2) ** 2 * 1.25 / 1000
    print(f"White PETG in the logo · {grams:.6f} g")
    center = sh.Point(offset[0] - grip.LOGO_CENTER_Y, offset[1])
    field = center.buffer(grip.LOGO_R, quad_segs=64)
    previous = None
    for distance in levels:
        z = layer(distance)
        white = material(ink[np.isclose(ink[:, 4], z)])
        rows = black[np.isclose(black[:, 4], z)]
        base = material(rows)
        if distance <= grip.LOGO_RECESS:
            radius = center.distance(base)
            assert abs(radius - grip.LOGO_R) < 0.12, ("Logo recess", radius)
            assert field.contains(white)
            # The first perimeter is 0.50 mm wide on the bed and typically
            # 0.42 mm on the next layer. A fixed 0.45 mm probe can land in
            # the seam between walls. Check a continuous band inside the
            # actual perimeter, allowing 0.05 mm at either edge.
            paths = sh.linestrings(rows[:, :4].reshape(-1, 2, 2))
            inner = sh.distance(center, paths) - rows[:, 5] / 2
            widths = rows[np.abs(inner - grip.LOGO_R) < 0.10, 5]
            assert len(widths), ("Missing logo perimeter", z)
            width = np.median(widths)
            assert width >= 0.40, ("Thin logo perimeter", z, width)
            band = field.buffer(width - 0.05) - field.buffer(0.05)
            assert base.covers(band), ("Broken circular rim", z)
            print(f"Logo rim at Z{z:g} · continuous {width - 0.10:.2f} mm band.")
        elif np.isclose(distance, grip.LOGO_RECESS + 0.20):
            fill_fraction = (base.union(white) & field).area / field.area
            assert fill_fraction > 0.96, ("Logo floor", fill_fraction)
            print(f"Recess floor at Z{z:g} · coverage {fill_fraction:.1%}.")
        assert len(sh.get_parts(white)) == 3, ("missing or split white islands", z)
        assert white.contains(glyphs[0].centroid), ("empty center dot", z)
        fill = [glyph.intersection(white).area / glyph.area for glyph in glyphs]
        assert min(fill) > 0.95, ("underfilled logo", z, fill)
        assert not base.covers(glyphs[0].centroid), ("black center dot", z)
        assert max(g.intersection(base).area / g.area for g in glyphs) < 0.05
        assert white.difference(sh.union_all(glyphs).buffer(0.1)).area < 0.001
        if previous is not None:
            assert previous.intersection(white).area > 0.95 * previous.area
        previous = white
        print(
            f"White at Z{z:g} · dot {fill[0]:.1%}, arcs {fill[1]:.1%} and {fill[2]:.1%}"
        )

    for z in [layer(depth + 0.2), layer(depth + 0.4)]:
        backing = material(black[np.isclose(black[:, 4], z)])
        fill = [glyph.intersection(backing).area / glyph.area for glyph in glyphs]
        assert min(fill) > 0.98, ("missing black backing", z, fill)
        print(f"Black backing at Z{z:g} · minimum coverage {min(fill):.1%}")


def check_axle(part, paths, spec):
    """Inspect the sleeve screw clearance and cap nut seats at nominal sizes."""
    center = part.body.bounds.mean(0)[:2]
    lines = sh.linestrings(paths[:, :4].reshape(-1, 2, 2) - center)
    radii = paths[:, 5] / 2
    free = sh.distance(lines, sh.Point(0, 0)) - radii
    assert free.min() > screw.THREAD / 2, ("blocked screw passage", part.label)
    if part.label.startswith("04 "):
        # The print starts at the outer face on 04. Read the last open
        # layer from the toolpaths before checking both bridge directions.
        z = paths[:, 4]
        depth = z[free < screw.HEAD_DIAMETER / 2].min() - 0.2
        assert abs(depth - spec.head_depth) <= 0.1001, ("head seat", depth)
        bore = free[z <= depth + 0.001].min()
        assert bore > screw.HEAD_DIAMETER / 2, ("blocked head recess", bore)
        # The first two ledges bridge the head pocket in perpendicular
        # directions. A free circular wall on the first ledge would sag.
        angles = np.arange(8) * np.pi / 4
        probes = sh.points(np.c_[2.28 * np.cos(angles), 2.28 * np.sin(angles)])
        for step, count in enumerate((0, 2, 4, 8)):
            height = depth + 0.2 * step
            layer = np.isclose(paths[:, 4], height)
            occupied = (
                sh.distance(probes[:, None], lines[layer]) < radii[layer] + 0.04
            ).any(axis=1)
            assert np.count_nonzero(occupied) == count, (
                "sleeve bridge",
                height,
                occupied,
            )
        print(
            f"Sleeve · minimum bore {2 * free.min():.2f} mm, head counterbore {2 * bore:.2f} mm, depth {depth:.2f} mm"
        )
        edge = (
            np.linalg.norm(paths[:, :4].reshape(-1, 2, 2) - center, axis=2).max(axis=1)
            + radii
        )
        flange = z[edge > SLEEVE_R + 0.5].max()
        assert np.isclose(z.max() - flange, 2 * dims.FACE), ("bearing span", flange)
        return z.max(), depth
    else:
        angles = np.deg2rad(30 + 60 * np.arange(6))
        nut = sh.Polygon(
            np.c_[np.cos(angles), np.sin(angles)]
            * (round(screw.NUT_AF, 2) / np.sqrt(3))
        )
        # Part 05 starts on its bearing face. Find the solid floor,
        # then test the hex clearance on every layer above it.
        z = paths[:, 4]
        floor = z[free < screw.NUT_AF / 2].max()
        assert abs(floor - (spec.nut_seat - dims.FACE)) <= 0.1001, ("nut seat", floor)
        wall = z > floor + 0.001
        clearance = (sh.distance(lines[wall], nut) - radii[wall]).min()
        assert clearance > 0, ("blocked hex pocket", clearance)
        print(
            f"Nut cap · nominal hex clearance {clearance:.3f} mm, floor {floor:.2f} mm, depth {z.max() - floor:.2f} mm"
        )
        return z.max(), z.max() - floor


def check_axle_stack(readings, spec):
    """Check screw reach and rim levels after layer rounding at both ends."""
    length, head_depth = readings[4]
    cap, nut_depth = readings[5]
    tip = screw.SCREW_LENGTH - (length - head_depth) - cap
    beyond_nut = tip + nut_depth - screw.NUT_H
    assert beyond_nut >= -1e-5, ("short of last nut thread", beyond_nut)
    assert tip <= 1e-5, ("screw past outer rim", tip)
    assert abs(screw.HEAD_HEIGHT - head_depth) <= 0.1001
    assert abs(screw.NUT_H - nut_depth) <= 0.1001
    assert abs(tip) <= 0.1001
    print(
        f"Axle · {length + cap:.2f} mm printed span, {beyond_nut:.2f} mm past nut, {abs(tip):.2f} mm inside rim."
    )


def check_accents(zones, accents, spec):
    color = np.asarray(accents)
    expected = np.round(dims.RAIL_BED + np.array([0.2, 0.4, 4.2, 4.4]), 1)
    assert np.allclose(np.unique(color[:, 4]), expected)
    origin = spec.frame_origin(zones["black"][0])
    for z in expected:
        ends = color[color[:, 4] == z, :4].reshape(-1, 2) - origin[:2]
        assert np.all(
            (ends[:, 1] > dims.TRIM_LOW - 0.1) & (ends[:, 1] < dims.TRIM_HIGH + 0.1)
        )
        profile = (
            spec.stem_trim(dims.TRIM_LAYERS)
            .rotate((0, -90, 0))
            .slice(z - origin[2] - 0.1)
        )
        regions = sh.union_all([sh.Polygon(poly) for poly in profile.to_polygons()])
        assert np.all(sh.contains_xy(regions.buffer(0.08), ends[:, 0], ends[:, 1])), (
            z,
            "accent outside rail",
        )
        for side in (-1, 1):
            extent = np.ptp(ends[side * ends[:, 0] > 0, 1])
            assert extent > dims.TRIM_HIGH - dims.TRIM_LOW - 1.0


def check_thumb(frame, paths, supports, spec):
    """Sample the underside of the arch between its end collars.

    Use the actual low point of the oval or padded CAD section at each
    station. The nominal centerline is not the bottom of the thumb pad.
    """
    x, y, h = spec.frame_origin(frame)
    arch = chassis.thumb_bridge()
    extent = chassis.lower_eye().bounding_box()[2] - 0.5
    stations = np.arange(-extent, extent + 0.001, 0.25)
    points = []
    for station in stations:
        section = np.vstack(arch.slice(station).to_polygons())
        bottom = section[:, 0].min()
        landing = section[section[:, 0] < bottom + 0.08, 1].mean()
        points.append([x - station, y + landing, h + bottom])
    intended = np.asarray(points)
    probes = sh.points(intended[:, :2])

    def nearby(rows, distance):
        segments = sh.linestrings(rows[:, :4].reshape(-1, 2, 2))
        return sh.STRtree(segments).query(
            probes, predicate="dwithin", distance=distance
        )

    # A support path should run under each station within approximately
    # one extrusion width and within a few layers of its lowest surface.
    selected = paths[
        (abs(paths[:, 0] - x) < extent + 4)
        & (paths[:, 1] < y + arch.bounding_box()[4] + 3)
        & (paths[:, 6] == 0)
    ]
    i, j = nearby(selected, 0.4)
    base = np.full(len(points), np.inf)
    np.minimum.at(base, i, selected[j, 4] - 0.2)
    i, j = nearby(supports, 0.55)
    below = supports[j, 4] < intended[i, 2]
    top = np.full(len(points), -np.inf)
    np.maximum.at(top, i[below], supports[j[below], 4])
    assert np.all(np.isfinite(base)) and np.all(np.isfinite(top)), (
        "Missing arch or support"
    )
    assert np.max(intended[:, 2] - top) < 0.65, (
        "Support too far below pad",
        np.max(intended[:, 2] - top),
    )
    print(
        f"Thumb arch · support beneath {len(points)} stations, "
        f"first model surface Z{base.min():.1f}–{base.max():.1f} mm"
    )


def check_support(frame, paths, spec):
    """Check that every support bead stays under frame 01 and away from holes."""
    x, y, _ = spec.frame_origin(frame)
    xys = paths[:, :4].reshape(-1, 2, 2) - [x, y]
    assert np.max(abs(xys[:, :, 0])) < frame.body.extents[0] / 2 + 0.5
    assert xys[:, :, 1].min() > chassis.thumb_bridge().bounding_box()[1] - 2.5
    assert xys[:, :, 1].max() < dims.EXIT + 2.5
    # The thumb arch has a separate support level. Keep its support out
    # of the ribbon path and the two fork windows.
    under_arch = xys[:, :, 1].min(1) < chassis.thumb_bridge().bounding_box()[4] + 2.0
    assert paths[~under_arch, 4].max() <= dims.RAIL_BED + 0.01
    assert paths[under_arch, 4].max() < -dims.BED
    assert xys[:, :, 1].min() > dims.EYE_Y + 5
    windows = fork_windows(spec)
    for side, _ in dims.SIDE:
        halves = xys[:, 0, 0] * side > 0
        if spec.numbers == {1}:
            rail = halves & (xys[:, 0, 1] > -70) & (xys[:, 0, 1] < -50)
            gap = dims.RAIL_BED - paths[rail, 4].max()
            expected = float(dict(spec.print_overrides)["support_top_z_distance"])
            assert np.isclose(gap, expected), ("Wrong rail support gap", side, gap)
            print(f"Rail {side:+d} · sliced support gap {gap:.2f} mm.")
        for a, b in [
            (dims.TRIM_LOW, dims.TRIM_HIGH),
            (dims.PIVOT_Y - dims.STROKE, dims.PIVOT_Y),
            (min(windows), max(windows)),
        ]:
            sample = (xys[:, 0, 1] > a) & (xys[:, 0, 1] < b) & halves
            assert sample.any(), ("Missing support", side, a, b)
    grams = paths[:, 6].sum() * np.pi * (1.75 / 2) ** 2 * 1.25 / 1000
    print(f"Support under frame only · {grams:.3f} g")


def check(folder, parts, *, spec):
    report = json.loads((folder / "result.json").read_text())
    assert report["return_code"] == 0
    (plate,) = report["sliced_plates"]
    assert not plate["warning_message"], plate["warning_message"]
    small = len(plate["objects"]) == 1
    groups = (
        [2] if small else [list(spec.spools).index(color) + 1 for color in spec.groups]
    )
    depth = spec.logo_depth
    frame = 1 in spec.numbers
    swaps = [0, 1] if spec.logo_part in spec.numbers else []
    if spec.logo_part in spec.numbers and depth > 0.4:
        swaps.extend([0, 1])
    if spec.accent_ids:
        assert not small
        swaps.insert(0, 1)  # Optional colored springs print before black.
    if frame:
        swaps.extend([2, 1, 2, 1])
    if not small:
        swaps.append(0)
    assert plate["filament_change_times"] == len(swaps), (
        swaps,
        plate["filament_change_times"],
    )
    expected = list(spec.groups.values())
    assert [o["name"] for o in plate["objects"]] == expected
    assert bool(plate["feature_type_times"].get("Support")) == (
        frame and dims.RAIL_BED > 0
    )
    if (folder / "qa.gcode.3mf").is_file():
        with ZipFile(folder / "qa.gcode.3mf") as z:
            (sheet,) = ET.fromstring(z.read("Metadata/slice_info.config")).findall(
                "plate"
            )
        assert [o.get("skipped") for o in sheet.findall("object")] == ["false"] * len(
            groups
        )
        warnings = {w.get("msg") for w in sheet.findall("warning")}
        print("Slice metadata", sorted(warnings))
        assert all("timelapse" in msg for msg in warnings)

    zones = layout(parts, spec=spec)
    cfg, order, tools, lifts = {}, [], [], []
    paths = defaultdict(list)
    x = y = z = 0.0
    flush = False
    extruded = 0.0
    accents, supports = [], []
    peak = 0.0
    role, width, zone, slot = "", 0.5, None, None
    for line in (folder / "plate_1.gcode").open():
        if line.startswith("; MACHINE_END_GCODE_START"):
            break
        if not order and line.startswith("; ") and " = " in line:
            key, value = line[2:].rstrip("\n").split(" = ", 1)
            cfg[key] = value
        if line.startswith("; FLUSH_START"):
            flush = True
        elif line.startswith("; FLUSH_END"):
            flush = False
        elif line.startswith("; start printing object, unique label id:") or (
            small and line.startswith("; OBJECT_ID:")
        ):
            zone = int(line.split(":")[1])
            if not order or order[-1] != zone:
                order.append(zone)
        elif line.startswith("; stop printing object"):
            zone = None
        elif line.startswith("; FEATURE:"):
            role = line.split(":")[1].strip()
        elif line.startswith("; LINE_WIDTH:"):
            width = float(line.split(":")[1])
        elif not order and re.match(r"M620 S\d+A", line):
            slot = int(line[6])
        elif order and re.match(r"^T\d+\b", line):
            slot = int(line[1:].split()[0])
            tools.append(slot)
        elif line.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
            fields = {k: float(v) for k, v in FIELDS.findall(line.split(";")[0])}
            if flush:
                extruded += max(fields.get("E", 0), 0)
            xx, yy = fields.get("X", x), fields.get("Y", y)
            z = fields.get("Z", z)
            if order and fields.get("X") == 267:
                lifts.append(z - peak)
            if zone and fields.get("E", 0) > 0 and (xx, yy) != (x, y):
                peak = max(peak, z)
                if not tools:
                    assert slot == groups[0] - 1
                assert slot == zone - 1 or (zone == 2 and slot in (0, 2))
                if role.startswith("Support"):
                    assert zone == 2 and slot == 1, (zone, slot, role)
                    # Studio uses short G2/G3 arcs on support turnarounds
                    # independently of arc fitting on the part itself.
                    if line.startswith(("G2 ", "G3 ")):
                        box = arc_bounds(
                            (x, y), (xx, yy), fields, line.startswith("G2 ")
                        )
                        supports.append((*box, z, width, fields["E"]))
                    else:
                        supports.append((x, y, xx, yy, z, width, fields["E"]))
                elif role != "Brim" and zone == 2 and slot == 2:
                    accents.append((x, y, xx, yy, z))
                elif zone == 2 and slot == 0:
                    assert role != "Brim"
                if not role.startswith("Support"):
                    assert line.startswith("G1 "), line
                    paths[zone].append(
                        (x, y, xx, yy, z, width, role == "Brim", slot, fields["E"])
                    )
            x, y = xx, yy

    assert cfg["printer_model"] == "Bambu Lab A1" and cfg["nozzle_diameter"] == "0.4"
    assert cfg["print_sequence"] == "by object" and cfg["enable_prime_tower"] == "0"
    assert cfg["printable_area"] == "0x0,256x0,256x256,0x256"
    assert order == groups and tools == swaps and len(lifts) == len(swaps)
    assert cfg["use_relative_e_distances"] == "1"
    colors = cfg["filament_colour"].split(";")
    assert colors == ["#FFFFFF", "#141414"] + ([spec.color] if frame else [])
    purge = sum(f["total_used_g"] - f["main_used_g"] for f in plate["filaments"])
    assert np.isclose(
        purge, extruded * np.pi * (1.75 / 2) ** 2 * 1.25 / 1000, atol=0.0001
    )
    print(f"Tool changes {tools}. Color-change flush {purge:.3f} g.")
    assert min(lifts) >= 2.999, ("cutter travel clearance", lifts)
    if not frame:
        assert not accents and not supports
    else:
        check_accents(zones, accents, spec)
        if dims.RAIL_BED > 0:
            check_support(zones["black"][0], np.asarray(supports), spec)
    bounds, white, axle = [], {}, {}
    for i, group in zip(groups, zones.values(), strict=True):
        data = np.array(paths[i])
        if i == 2 and spec.has_frame_brims:
            check_frame_brims(data, group[0], spec)
        if i == 2 and 16 in spec.numbers:
            check_grip_brims(data, group)
        z, w, brim, tool = data[:, 4:8].T
        assert bool(brim.any()) == (
            (i == 2 and (not small or frame)) or (i == 1 and 4 in spec.numbers)
        )
        lo = np.minimum(data[:, :2], data[:, 2:4]) - w[:, None] / 2
        hi = np.maximum(data[:, :2], data[:, 2:4]) + w[:, None] / 2
        assert lo.min() > 0 and hi.max() < 256
        bounds.append((lo.min(axis=0), hi.max(axis=0)))
        if i != 1:
            assert z.max() < float(cfg["extruder_clearance_height_to_rod"])
        if i == 2:
            assert cfg["layer_height"] == "0.2"
            if frame:
                check_thumb(group[0], data, np.asarray(supports), spec)
                check_bores(group, lo, hi, data, spec)
                check_pivots(group, data, spec)
            if 16 in spec.numbers:
                from design.products.toytem.tests.keeper_plate import check_keeper

                check_keeper(data, group, spec)
        else:
            assert z.max() < float(cfg["extruder_clearance_height_to_lid"])
        mids = (lo + hi) / 2
        for p in group:
            a, b = p.body.bounds
            inside = ((a[:2] < mids) & (mids < b[:2])).all(axis=1)
            layers = np.unique(z[inside & (brim == 0)])
            assert np.array_equal(layers[:2], [0.2, 0.4]), p.label
            assert abs(layers[-1] - b[2]) <= 0.21, (p.label, layers[-1], b[2])
            if p.label.startswith("16 "):
                check_clean_edge(data[inside])
            if int(p.label[:2]) == spec.logo_part:
                assert np.array_equal(
                    layers, np.round(np.arange(0.2, b[2] + 0.01, 0.2), 1)
                )
                assert inside[tool == 0].all(), (
                    "white leaked outside the emblem carrier"
                )
                black = data[inside & (brim == 0) & (tool == 1)]
                check_logo(
                    p,
                    data[tool == 0],
                    black,
                    depth,
                    spec.grip,
                    front=spec.logo_part == 2,
                )
            elif p.label.startswith("16 "):
                assert not np.any(inside & (brim > 0)), "Brim touching plain cap"
                assert np.all(tool[inside] == i - 1)
            elif p.label.startswith(("04 ", "05 ")):
                axle[int(p.label[:2])] = check_axle(
                    p, data[inside & (brim == 0)], spec.axle_spec
                )
            elif i in (1, 3):
                assert not np.any(inside & (brim > 0)), (
                    p.label,
                    "brim on lobe or spring",
                )
                # Undo the bed placement and mirror the front parts back
                # to the common screw-end view for the key fit test.
                n = int(p.label[:2])
                blank = parts[n][2]
                section = data[inside]
                turn = spec.spring_turn if p.spring else 0
                origin = a[:2] - blank.rotate((0, 0, turn)).bounding_box()[:2]
                section[:, :4] -= np.tile(origin, 2)
                if turn:
                    assert np.all(section[:, 7] == i - 1)
                    section[:, :4] = (
                        section[:, :4].reshape(-1, 2) @ rot(turn)
                    ).reshape(-1, 4)
                if p.spring:
                    check_spring(p, section, spec.spring_spec)
                if n in (6, 8, 9):
                    section[:, [1, 3]] *= -1
                if n in (8, 9, 10, 11):
                    check_lobe(n, section, spec.clock_deg, spec.spring_spec)
                white[n] = section
            if p.label.startswith(("04 ", "14 ", "15 ")):
                radius = p.body.extents[0] / 2
                distances = np.linalg.norm(
                    mids[brim > 0] - p.body.bounds.mean(0)[:2], axis=1
                )
                assert (
                    (distances > radius + 2.5) & (distances < radius + 4.5)
                ).any(), (p.label, "Missing brim")
    if small:
        print(f"Single group. Full height verified. Color changes {len(swaps)}.")
        return
    if axle:
        check_axle_stack(axle, spec.axle_spec)
    if 6 in white and 8 in white:
        check_keys(white, spec.clock_deg, spec.spring_spec.preload)
    # Include brims. The spring and white groups share X and are separated
    # along Y. Both remain to the left of the frame.
    gap = min(
        np.maximum(lo1 - hi2, lo2 - hi1).max()
        for (lo1, hi1), (lo2, hi2) in combinations(bounds, 2)
    )
    assert gap >= float(cfg["extruder_clearance_max_radius"])
    print(
        f"{sum(map(len, zones.values()))} parts with first and second layers. {len(swaps)} swaps. Zone gap including brim {gap:.2f} mm."
    )


def check_dip(rows):
    """Measure the center of the concave top from the seam to the outer lip."""
    cross = rows[(rows[:, 0] > 0) != (rows[:, 2] > 0)]
    z, y, zz, yy, layers, width = cross[:, :6].T
    edge = y - z * (yy - y) / (zz - z) + width / 2
    heights = np.arange(0.2, dims.FACE_DEPTH + 0.01, 0.2)
    # Only the outermost pass at this section forms the lip. A narrow gap
    # fill deeper in the trigger does not support the next perimeter.
    perimeter = []
    for h in heights:
        layer = np.flatnonzero(np.isclose(layers, h))
        perimeter.append(layer[edge[layer].argmax()])
    lip = edge[perimeter]
    lip_width = width[perimeter]
    # Use layer two to exclude the deliberately inset first perimeter.
    depth = lip.max() - lip[1]
    steps = np.diff(lip)
    advance = steps.max()
    limit = np.minimum(lip_width[:-1], lip_width[1:]) / 2
    assert abs(depth - 3.35) < 0.15 and np.all(steps < limit), (depth, advance)
    print(f"Trigger dip · depth {depth:.2f} mm, largest outward step {advance:.3f} mm")
