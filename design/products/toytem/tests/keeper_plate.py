"""G-code checks for the curved trigger, solid keys and one removable cap.

Use deposited centerlines and slicer line widths. These measure commanded
clearances, not bond strength, removal force or deflection in printed PETG.
"""

import numpy as np
import shapely as sh

from design.components.hardware import screw
from design.products.toytem.interfaces import (
    BOLT_Y,
    COVER_SEAT,
    COVER_SKIN,
    FACE_DEPTH,
    SHORT_SEAT,
    TRIGGER_SCREW,
)

LAYER = 0.20


def _sections(data, group, grip):
    """Undo bed placement. Columns 0:4 become local (−Z, Y) endpoints."""
    mid = (data[:, :2] + data[:, 2:4]) / 2
    parts = {}
    for part in group:
        number = int(part.label[:2])
        if number not in (2, 3, 16):
            continue
        center = part.body.bounds.mean(0)[:2]
        inside = (abs(mid - center) < part.body.extents[:2] / 2).all(axis=1)
        # Include the flush logo in the skin of the rear body.
        rows = data[inside & (data[:, 6] == 0)].copy()
        solid = grip.cover() if number == 16 else grip.wing(number == 2)
        origin = np.array(solid.bounding_box()).reshape(2, 3).mean(0)
        # The cap prints with its outer face on the bed. The body and keeper
        # print in the opposite direction, from the rear toward the logo.
        pts = rows[:, :4].reshape(-1, 2, 2) - center
        rows[:, [0, 2]] = pts[:, :, 1] * (-1 if number == 16 else 1) - origin[2]
        rows[:, [1, 3]] = origin[1] - pts[:, :, 0]
        parts[number] = rows
    return parts[2], parts[3], parts[16]


def _crossings(rows, x, y, direction):
    """Signed distance, height and line radius on one ray from the key axis."""
    line = rows[(rows[:, 0] > x) != (rows[:, 2] > x)]
    a, b, c, d, z, w = line[:, :6].T
    distance = direction * (b + (x - a) * (d - b) / (c - a) - y)
    return np.column_stack([distance, z, w / 2])[distance > 0]


def _shoulders(keeper, male, key):
    """Each solid key must clear every earlier layer of its socket on insertion."""
    gaps, pilots = [], []
    heights = np.arange(1, round(key.length / LAYER) + 1) * LAYER
    for side in (-1, 1):
        center = (side * key.offset, key.y)
        # A split peg also has the correct outside dimensions. Check for
        # material across the former center slot throughout the key.
        for h in heights:
            rows = male[np.isclose(male[:, 4], FACE_DEPTH + h)]
            lines = sh.linestrings(rows[:, :4].reshape(-1, 2, 2))
            gap = (sh.distance(lines, sh.Point(*center)) - rows[:, 5] / 2).min()
            assert gap < 0.35, ("Split or hollow shoulder key", side, h, gap)
        for axis in (0, 1):
            order = [axis, 1 - axis, axis + 2, 3 - axis, 4, 5]
            peg, socket = male[:, order], keeper[:, order]
            for offset in (-0.45, 0, 0.45):
                for direction in (-1, 1):
                    ray = center[axis] + offset, center[1 - axis], direction
                    outside, inside = _crossings(peg, *ray), _crossings(socket, *ray)
                    # Exclude the integral wing tips and the key on the far side.
                    outside = outside[outside[:, 0] < key.width]
                    opening = np.inf
                    for h in heights:
                        key_layer = outside[np.isclose(outside[:, 1], FACE_DEPTH + h)]
                        wall = inside[np.isclose(inside[:, 1], h)]
                        assert len(key_layer) and len(wall), (
                            "Missing key or pocket",
                            ray,
                            h,
                        )
                        extent = max(key_layer[:, 0] + key_layer[:, 2])
                        opening = min(opening, min(wall[:, 0] - wall[:, 2]))
                        gaps.append(opening - extent)
                    pilots.append(gaps[-1])
    assert min(gaps) > 0.10, ("Shoulder interference", min(gaps))
    assert min(pilots) > 0.35, ("Blocked pilot", min(pilots))
    print(
        f"Two solid keys · minimum insertion clearance {min(gaps):.3f} mm, "
        f"pilot clearance {min(pilots):.3f} mm."
    )


def _plug(keeper, cap, key):
    """Measure both catches at three stations across each printed tab."""
    # On the logo-up trial the seat and the plug both start on the bed.
    # Verify that the first-layer lip leaves room for the whole disk.
    center = sh.Point(0, BOLT_Y)
    rim_gaps = []
    for layer in range(1, round(COVER_SKIN / LAYER) + 1):
        d = layer * LAYER
        seat = keeper[np.isclose(keeper[:, 4], FACE_DEPTH + LAYER - d)]
        disk = cap[np.isclose(cap[:, 4], d)]
        edges = sh.linestrings(seat[:, :4].reshape(-1, 2, 2))
        radius = np.linalg.norm(disk[:, :2] - [0, BOLT_Y], axis=1) + disk[:, 5] / 2
        rim_gaps.append(min(sh.distance(center, edges) - seat[:, 5] / 2) - max(radius))
    assert min(rim_gaps) > 0.05, ("Screw plug disk blocked", rim_gaps)
    # The shoulder check crosses Y. Swap axes here to probe the radial slots.
    front, plug = (rows[:, [1, 0, 3, 2, 4, 5]] for rows in (keeper, cap))
    overlaps, gaps = [], []
    for side in (-1, 1):
        for offset in (-0.28, 0, 0.28):
            y = BOLT_Y + key.width * offset
            tab = _crossings(plug, y, 0, side)
            pocket = _crossings(front, y, 0, side)
            teeth, wall, inner = [], [], []
            for layer in range(1, round(key.length / LAYER) + 1):
                d = layer * LAYER
                leaf = tab[np.isclose(tab[:, 1], COVER_SKIN + d)]
                hole = pocket[np.isclose(pocket[:, 1], COVER_SEAT + LAYER - d)]
                assert len(leaf) and len(hole), ("Missing plug layer", side, d)
                inner.append(min(leaf[:, 0] - leaf[:, 2]))
                teeth.append(max(leaf[:, 0] + leaf[:, 2]))
                wall.append(min(hole[:, 0] - hole[:, 2]))
            overlap = max(teeth) - min(wall)
            gap = min(np.subtract(wall, teeth))
            assert min(np.subtract(teeth[:-1], inner[:-1])) > 0.55
            assert min(inner) - overlap > screw.HEAD_DIAMETER / 2 + 0.15
            assert teeth[-1] < min(wall) - 0.08
            assert 0.05 < overlap < key.catch + 0.10 and gap > 0.04, (
                side,
                gap,
                overlap,
            )
            overlaps.append(overlap)
            gaps.append(gap)
    print(
        f"Plug · two hooks, overlap {min(overlaps):.3f}–{max(overlaps):.3f} mm, "
        f"minimum seated clearance {min(gaps):.3f} mm, rim gap {min(rim_gaps):.3f} mm."
    )


def _seat(front, back, grip):
    # Slide a full-size hex nut from the thumb end. Check the entire channel,
    # including its two closed facets, in every layer of the nut envelope.
    theta = np.radians(np.arange(30, 360, 60))
    vertices = (
        np.column_stack([np.cos(theta), np.sin(theta)])
        * round(screw.NUT_AF, 2)
        / np.sqrt(3)
    )
    nose = vertices + [0, BOLT_Y]
    slot = sh.MultiPoint(np.vstack([nose, nose - [0, 12]])).convex_hull
    center = sh.Point(0, BOLT_Y)

    def margin(rows, gauge):
        assert len(rows)
        lines = sh.linestrings(rows[:, :4].reshape(-1, 2, 2))
        return min(sh.distance(lines, gauge) - rows[:, 5] / 2)

    # A layer centered on a 3.1 mm seat can round either way. Check the
    # material boundaries obtained from the slice, not just the CAD depths.
    nut_layers = []
    shanks = []
    head_layers = []
    for rows, is_back in ((front, False), (back, True)):
        for h in np.arange(LAYER, FACE_DEPTH + 0.01, LAYER):
            layer = rows[np.isclose(rows[:, 4], h)]
            free = margin(layer, center)
            if is_back:
                if h - LAYER / 2 <= FACE_DEPTH - grip.BLIND_DEPTH:
                    continue
                if free > screw.NUT_AF / 2:
                    clearance = margin(layer, slot)
                    assert 0.05 < clearance < 0.35, ("Nut slide", h, clearance)
                    nut_layers.append(h)
                    continue
            elif free > screw.HEAD_DIAMETER / 2:
                head_layers.append(h)
                continue
            assert screw.THREAD / 2 + 0.1 < free < 2.4, ("Screw bore", is_back, h, free)
            shanks.append(free)

    assert np.allclose(np.diff(nut_layers), LAYER) and np.allclose(
        np.diff(head_layers), LAYER
    )
    assert len(nut_layers) * LAYER >= screw.NUT_H + 0.15
    face_seat = min(head_layers) - LAYER
    back_seat = FACE_DEPTH - max(nut_layers)
    assert np.allclose([face_seat, back_seat], SHORT_SEAT, atol=LAYER / 2 + 1e-5)
    assert FACE_DEPTH - grip.BLIND_DEPTH >= 1.2
    floor = back[np.isclose(back[:, 4], grip.LOGO_RECESS + LAYER)]
    assert margin(floor, center) < 0.01, "Open back"
    thread = TRIGGER_SCREW - face_seat - back_seat - screw.NUT_H
    assert 0 < thread and TRIGGER_SCREW - face_seat + 0.2 < grip.BLIND_DEPTH
    print(
        f"Single trigger screw · passage ≥{2 * min(shanks):.2f} mm, nut access {len(nut_layers) * LAYER:.2f} mm deep, thread beyond nut {thread:.3f} mm."
    )


def check_keeper(data, group, spec):
    """Check printed parts 02, 03 and 16 in the same assembly frame."""
    front, back, cap = _sections(data, group, spec.grip)
    _shoulders(front, back, spec.grip.SHOULDER)
    if spec.logo_part == 2:
        # The shoulder joint stays put. Only the screw, nut and cap reverse.
        front, back = back, front
        for rows in (front, back):
            rows[:, 4] = FACE_DEPTH + LAYER - rows[:, 4]
    _seat(front, back, spec.grip)
    _plug(front, cap, spec.grip.CAP)
