"""Check both printed guards, the rear of the thumb and the original mechanism."""

import csv
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
from math import hypot

import numpy as np
import trimesh as tm
from shapely import affinity
from shapely.geometry import LineString, Polygon

from .. import assembly as a
from .. import model as m
from ..direct.checks import wire_hits
from ..rings import head, head_checks
from ..sculpt import cam as old
from ..sculpt.checks import straightening, taut
from . import cam, trim


def sample(i):
    t = i / m.SWEEP
    for play in [(0.0, 0.0), *product((-head.PLAY, head.PLAY), repeat=2)]:
        parts, paths = cam.build(t, play)
        bad = a.overlaps(parts)
        assert not bad, (i, play, bad)
        wire_hits(parts, paths)
        wire_hits(parts, {k: taut(p) for k, p in paths.items()})
    state = cam.head_parts(t)
    for park in (0.0, 1.0):
        other = cam.head_parts(park)
        single = [
            p if (p.side, p.sign) == (1, 1) else q
            for p, q in zip(state, other, strict=True)
        ]
        assert not a.overlaps([a.Item("bridge", old.bridge(), m.WHITE), *single])
    return old.travel(t)


def measure_mesh(path):
    """Recover the side lines from the first cap layer, independently of the CAD parameters."""
    mesh = tm.load_mesh(path)
    assert mesh.is_volume and mesh.body_count == 1
    raw = m.md.Mesh64(mesh.vertices.copy(), mesh.faces.astype("u8"))
    cut = m.md.Manifold(raw).slice(0.23).to_polygons()
    shapes = sorted([Polygon(p[:, :2]) for p in cut], key=lambda p: p.area)
    assert len(shapes) == 3
    center = (shapes[0].centroid.x + shapes[1].centroid.x) * 0.5
    axle = (shapes[0].centroid.y + shapes[1].centroid.y) * 0.5
    shape = affinity.translate(shapes[-1], -center, -axle)
    mirror = affinity.scale(shape, xfact=-1, origin=(0, 0))
    error = shape.hausdorff_distance(mirror)
    assert error < 0.0001, error
    x, y = np.asarray(shape.exterior.coords).T
    # Read tangent endpoints independent of the edge fillets.
    ends = []
    for side in [-1.0, 1.0]:
        ok = (side * x[:-1] > 0) & (side * x[1:] > 0) & (y[:-1] < -5) & (y[1:] < -5)
        k = np.argmax(np.where(ok, np.hypot(np.diff(x), np.diff(y)), 0))
        ends.append((x[k + 1] - x[k]) / (y[k + 1] - y[k]))
    # Subdivision can split a straight line at a triangle boundary.
    fit = []
    for elev in (-12.0, -22.0):
        edge = shape.intersection(LineString([(-24.0, elev), (24.0, elev)]))
        fit.append(np.array([edge.bounds[0], edge.bounds[2]]))
    slopes = (fit[1] - fit[0]) / (-10.0)
    intercept = fit[0] + 12 * slopes
    assert np.allclose(slopes, ends, atol=1e-5)
    tip_y = (intercept[0] - intercept[1]) / (slopes[1] - slopes[0])
    tip_x = slopes[0] * tip_y + intercept[0]
    base = slopes * trim.BASE_Y + intercept
    lengths = np.hypot(tip_y - trim.BASE_Y, base - tip_x)
    assert max(abs(lengths - lengths.mean())) < 1e-4 and abs(tip_x) < 1e-4
    assert abs(tip_y - trim.TIP_Y) < 1e-4
    assert np.max(abs(abs(base) - trim.HALF_BASE)) < 1e-4
    return {
        "leg_lengths_before_rounding_mm": lengths.round(5).tolist(),
        "center_offset_mm": round(abs(float(tip_x)), 6),
        "reflected_outline_error_mm": round(error, 6),
        "actual_width_mm": round(mesh.extents[0], 4),
        "tip_below_axles_mm": round(-shape.bounds[1], 4),
    }


def run():
    out = cam.OUT
    shapes = {
        p.name: measure_mesh(p) for p in sorted((out / "stl").glob("1[12]_*.stl"))
    }
    assert len(shapes) == 2
    print(shapes, flush=True)
    differences = []
    for p in sorted((out / "stl").glob("*.stl")):
        if (
            sha256(p.read_bytes()).digest()
            != sha256((old.OUT / "stl" / p.name).read_bytes()).digest()
        ):
            differences.append(p.name[:2])
    assert differences == ["02", "11", "12"], differences
    # The two solids overlap in a side projection but are on distinct axial planes.
    depth = head.CAP - old.guide().bounding_box()[5]
    assert depth > 8.6
    rows = []
    for t in np.linspace(0.0, 1.0, 185):
        ring = LineString(head.ring_path(t, 1, 1)[:, :2]).buffer(head.RING_D / 2)
        assert trim.shield().covers(ring)
        row = head_checks.inspect_motion(t)
        row["cover_margin_mm"] = ring.distance(trim.shield().exterior)
        assert row["cover_margin_mm"] > 0.45 and row["effective_arm_mm"] > 0
        rows.append(row)
    with (out / "ring-motion.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for dx in range(16):
        assert (trim.thumb() ^ old.grip.dowel().translate((dx, 0, 0))).volume() < 1.0e-5
    for dy in range(23):
        assert (trim.thumb().translate((0, -dy, 0)) ^ old.bridge()).volume() < 1.0e-5
    for p in cam.display_parts([], 0.0):
        for part in cam.build(0.0)[0]:
            if (p.geom ^ part.geom).volume() > 1.0e-5:
                raise AssertionError((p.label, part.label))
    with ProcessPoolExecutor(5) as pool:
        stroke = np.array(list(pool.map(sample, range(47))))
    assert np.all(np.diff(stroke) > 0)
    result = {
        "scope": "CAD geometry only. No physical force, retention, wear or return test.",
        "changed_part_numbers": differences,
        "cap_sections": shapes,
        "construction_side_mm": round(
            hypot(trim.HALF_BASE, trim.BASE_Y - trim.TIP_Y), 6
        ),
        "corner_radius_mm": trim.RADIUS,
        "guide_axial_separation_lower_bound_mm": round(depth, 3),
        "minimum_ring_margin_mm": round(min(r["cover_margin_mm"] for r in rows), 4),
        "planar_samples": len(rows),
        "assembly_poses": 235,
        "additional_straight_wire_poses": 235,
        "additional_single_lobe_poses": 94,
        "stroke_mm": round(stroke[-1], 5),
        "straight_wire_stroke_mm": round(
            stroke[-1] - straightening(0.0) + straightening(1.0), 5
        ),
    }
    (out / "checks.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    run()
