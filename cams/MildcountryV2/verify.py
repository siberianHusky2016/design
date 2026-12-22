"""Geometry regression checks for V2. Run separately from export.py --check.

Nominal, unloaded rigid parts and idealized cords only. A real print still
needs a dry fit, elastic selection, knot adjustment and a return test.
"""

import sys
from itertools import combinations
from math import pi
from pathlib import Path

import manifold3d as md
import numpy as np
from shapely import get_coordinates
from shapely.geometry import LineString, Point, Polygon

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cams.MildcountryV2.src import model as m

STEPS = 125


def assembled(parts, matrices):
    return [p.solid.transform(matrix[:3]) for p, matrix in zip(parts, matrices, strict=True)]


def check_parts(parts):
    assert len({p.name for p in parts}) == len(parts)
    for p in parts:
        body = p.placed()
        assert body.is_volume and body.is_watertight and body.body_count == 1, p.name
        assert abs(p.solid.bounding_box()[2]) < 1e-5, p.name
        rot = p.matrix[:3, :3]
        assert np.allclose(rot @ rot.T, np.eye(3))


def interference(parts, solids, t):
    # Ignore touching faces and skip pairs that share a rigid motion already
    # checked at the open stop. All possibly overlapping boxes get a solid test.
    boxes = [np.array(p.bounding_box()).reshape(2, 3) for p in solids]
    for i, j in combinations(range(len(parts)), 2):
        a, b = parts[i], parts[j]
        if t and a.group == b.group:
            continue
        lo, hi = boxes[i]
        low, high = boxes[j]
        if np.any(np.minimum(hi, high) - np.maximum(lo, low) < 1e-6):
            continue
        overlap = solids[i] ^ solids[j]
        assert overlap.status() == md.Error.NoError
        assert overlap.volume() < 1e-6, (a.name, b.name, t, overlap.volume())


def check_gauge():
    parts = m.gauge()
    check_parts(parts)
    p = m.prototype()
    check_parts(p)
    normal = dict(zip([x.name for x in m.build(2)], range(len(m.build(2)))))
    for t in np.linspace(0, 1, 9):
        shift = m.pose(y=-m.SIZES[2].pull(t) + m.SIZES[2].rest)
        poses = [shift @ part.matrix if part.group == "slider" else part.matrix for part in parts]
        interference(parts, assembled(parts, poses), t)
        matrices = m.transforms(2, t)
        sample = [matrices[normal[x.name]] if x.name in normal else x.matrix for x in p]
        interference(p, assembled(p, sample), t)
    assert len(p) == 12


def routes(spec, t, parts, matrices):
    lines = m.lines(spec.size, t)
    transform = {p.name: mat for p, mat in zip(parts, matrices, strict=True)}
    assert len(lines) == 8
    for name, color, diameter, pts in lines:
        assert color and diameter > 0 and np.isfinite(pts).all()
        if name.endswith("return"):
            continue
        arm = name.removesuffix(" cord")
        # The 3D line must join the moving recessed eye to the correct wing,
        # not just preserve length in a 2D projection.
        x, y = m.polar(spec.eye, spec.angle)
        eye = transform[arm + " lobe"] @ np.array([x, y, m.LAYER - 2.2, 1])
        assert np.allclose(eye[:3], pts[0])
        inner = "inner" in name
        wing = transform["Trigger front" if inner else "Trigger back"]
        z = m.lane(-1 if inner else 1) * (-1 if name.startswith("Left") else 1)
        exit_point = wing @ np.array([z, 0, m.TRIGGER - m.EYE_X, 1])
        assert np.allclose(exit_point[:3], pts[2])
        free = np.array(pts[2]) - pts[1]
        assert abs(np.linalg.norm(free) - spec.length) < 1e-7
        assert abs(free[2]) < 1e-7
        assert min(abs(z) - m.INSIDE, m.OUTSIDE - abs(z)) > diameter / 2
    # Symmetric return paths share the same tangent construction in local XY.
    a, b = m.band_centres(spec, t)
    loop = LineString(m.loop_path(spec, t))
    assert loop.is_simple and loop.is_closed
    assert loop.distance(Point(0, 0)) > 4.2 + 0.5
    assert loop.distance(Point(a)) >= 2.59
    assert loop.distance(Point(b)) >= 3.29
    # The elastic must pull back toward open at every pose.
    assert a[1] < 0 < b[0]
    x, y = spec.anchor(t)
    pull = LineString([(x, y), (m.EYE_X, -spec.pull(t))])
    clearance = min(pull.distance(Point(axle, 0)) for axle in (-m.HALF, m.HALF)) - 4.4 - m.CORD / 2
    assert clearance > 0.5
    return loop.length, clearance


def span(spec, t):
    x, y = get_coordinates(m.outline(spec).exterior).T
    a = np.deg2rad(t * spec.sweep)
    return 2 * np.max(np.abs(x * np.cos(a) + y * np.sin(a) - m.HALF))


def check_size(spec):
    parts = m.build(spec.size)
    assert len(parts) == 17
    check_parts(parts)
    assert len(m.outline(spec).interiors) == (6 if spec.size == 1 else 7)
    face = m.outline(spec)
    eye = Point(m.polar(spec.eye, spec.angle))
    lands = [p for p in (face.exterior, *face.interiors) if Polygon(p).area > 4]
    assert min(eye.distance(r) for r in lands) > 2.4 + 1.2
    # Marking floors must remain inside the rail, below the trigger at full pull.
    for mark in m.marks(spec):
        assert m.stem_outline(spec).contains(mark)
        assert mark.bounds[3] < -spec.pull(1) + m.trigger_profile().bounds[1] - 2
    assert np.isclose(m.guide(spec).bounds[3] - m.guide(spec).bounds[1], spec.travel + m.PIN)
    assert m.DEPTH - (m.PIN_LENGTH - m.TRIGGER + m.WIDTH / 2) >= 0.7
    assert np.isclose(m.END - m.WIDTH / 2 - 2 * (m.LAYER + m.BOSS) - m.GAP, 4 * m.PLAY)
    assert np.isclose(m.FULL, 2 * (m.END + m.CAP + 0.4))
    readings = []
    for t in np.linspace(0.0, 1.0, STEPS):
        matrices = m.transforms(spec.size, t)
        interference(parts, assembled(parts, matrices), t)
        if t == 0:
            assert np.allclose(matrices, [p.matrix for p in parts])
        length, clearance = routes(spec, t, parts, matrices)
        # In the moving frame the second shaft follows a circle, not a line.
        opposite = Point(m.polar(2 * m.HALF, t * spec.sweep))
        slot_margin = opposite.distance(face) - m.AXLE / 2
        assert slot_margin > 0.6
        readings.append((spec.pull(t), length, span(spec, t), clearance, slot_margin))
    guide, elastic, head, gap, slot = np.transpose(readings)
    assert min(np.diff(guide)) > 0 and min(np.diff(elastic)) > 0
    assert np.max(np.diff(head)) < 0
    # Numerical envelope for an 11 mm ID, 1 mm round cross-section elastic.
    ratio = elastic / (12 * pi)
    assert min(ratio) > 1 and max(ratio) < 1.75
    print(
        f"#{spec.size}  span {head[0]:.2f} -> {head[-1]:.2f} mm, travel {spec.travel:.2f} mm, "
        f"line {spec.length:.2f} mm, return {ratio[0]:.2f} -> {ratio[-1]:.2f}x, "
        f"minimum cord/spacer {min(gap):.2f} mm, second axle {min(slot):.2f} mm"
    )


if __name__ == "__main__":
    check_gauge()
    for design in m.SIZES.values():
        check_size(design)
    print(f"Gauge and prototype plus {STEPS} poses per size passed. Physical fit untested.")
