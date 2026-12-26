"""G-code checks for the flat-back trigger, snap keys and one removable cap.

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
        # Include the flush ink in the solid skin, whether on 03 or 16.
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


def _keys(keeper, male, key, cap):
    base = COVER_SKIN if cap else FACE_DEPTH
    overlaps, gaps = [], []
    for side in (-1, 1):
        for direction in (-1, 1):
            location = (side * key.offset, key.y, direction)
            leaf = _crossings(male, *location)
            hole = _crossings(keeper, *location)
            teeth, wall = [], []
            for step in range(1, round(key.length / LAYER) + 1):
                d = step * LAYER
                seat = COVER_SEAT + LAYER - d if cap else d
                peg = leaf[np.isclose(leaf[:, 1], base + d)]
                pocket = hole[np.isclose(hole[:, 1], seat)]
                assert len(peg) and len(pocket), ("Missing key or pocket", location, d)
                # Both independent fingers must remain separate to flex.
                inner = min(peg[:, 0] - peg[:, 2])
                outer = max(peg[:, 0] + peg[:, 2])
                assert inner > key.catch + 0.20 and outer - inner > 0.55, (location, d)
                teeth.append(outer)
                wall.append(min(pocket[:, 0] - pocket[:, 2]))
            overlap = max(teeth) - min(wall)
            gap = min(np.subtract(wall, teeth))
            assert gap > 0.04, ("Key interference at rest", location, gap)
            assert teeth[-1] < min(wall) - 0.08, ("Blocked pilot", location)
            assert 0.05 < overlap < key.catch + 0.10, ("Detent", location, overlap)
            overlaps.append(overlap)
            gaps.append(gap)
    name = "Cap" if cap else "Shoulder"
    print(
        f"{name} · four leaves, detent overlap {min(overlaps):.3f}–{max(overlaps):.3f} mm, seated clearance {min(gaps):.3f} mm."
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
    assert margin(back[np.isclose(back[:, 4], LAYER)], center) < 0.01, "Open back"
    thread = TRIGGER_SCREW - face_seat - back_seat - screw.NUT_H
    assert 0 < thread and TRIGGER_SCREW - face_seat + 0.2 < grip.BLIND_DEPTH
    print(
        f"Single trigger screw · passage ≥{2 * min(shanks):.2f} mm, nut access {len(nut_layers) * LAYER:.2f} mm deep, thread beyond nut {thread:.3f} mm."
    )


def check_keeper(data, group, spec):
    """Check printed parts 02, 03 and 16 in the same assembly frame."""
    front, back, cap = _sections(data, group, spec.grip)
    _seat(front, back, spec.grip)
    _keys(front, back, spec.grip.SHOULDER, False)
    _keys(front, cap, spec.grip.CAP, True)
