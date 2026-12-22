"""Check the exported geometry, nominal return path, grip and gravity.

This is a kinematic check of tabletop toys. It cannot measure actual friction,
fastener retention, long-term creep or return reliability.
"""

import xml.etree.ElementTree as ET
from functools import lru_cache
from itertools import combinations, pairwise
from math import pi
from zipfile import ZipFile

import numpy as np
import trimesh
from contours import (
    GRIP_X,
    INNER,
    THUMB_Y,
    lettering,
    opening,
    stem_outline,
    trigger_outline,
    trim,
)
from export_kits import OUT, kits, pack
from model import (
    CAP,
    OPEN,
    PULL,
    SCALES,
    SPLIT_BOSS,
    angle_at,
    build,
    circle,
    crank,
    finger_height,
    mesh_of,
    pose,
    reach,
    slot,
)
from shapely import affinity as af
from shapely.geometry import Polygon, box

EPS = 1e-5


@lru_cache(maxsize=128)
def sections(solid):
    # At each axial shoulder, split off a slab and project *all* its faces.
    # This conservative envelope includes the widest part of each roundover.
    # Using a single mid-plane slice would miss some curved edges.
    mesh = solid.to_mesh()
    heights = mesh.vert_properties[mesh.tri_verts, 2].astype(float)
    z = np.unique(np.round(heights[np.ptp(heights, axis=1) < 1e-7, 0], 5))
    result = []
    for lo, hi in pairwise(z):
        slab = solid
        if lo > z[0]:
            slab = slab.trim_by_plane((0, 0, 1), lo)
        if hi < z[-1]:
            slab = slab.trim_by_plane((0, 0, -1), -hi)
        cut = slab.project()
        shape = Polygon()
        for contour in cut.to_polygons():
            shape = shape.symmetric_difference(Polygon(contour))
        assert cut.area() > 0 and shape.is_valid and abs(shape.area - cut.area()) < 0.0001
        result.append((lo, hi, shape))
    return result


def layers(parts):
    for part in parts:
        p = part.matrix
        xy = [*p[0, :2], *p[1, :2], p[0, 3], p[1, 3]]
        for lo, hi, poly in sections(part.solid):
            z = sorted(p[2, 3] + p[2, 2] * np.array([lo, hi]))
            yield part.name, *z, af.affine_transform(poly, xy)


def clear(parts, split, d, other):
    """Detect positive-volume overlap, including enclosed or hidden components."""
    solids = list(layers(parts))
    for (a, l, h, p), (b, m, n, q) in combinations(solids, 2):
        if a == b or min(h, n) - max(l, m) < EPS or not p.intersects(q):
            continue
        area = p.intersection(q).area
        assert area < EPS, (d, other, a, b, "overlap mm2", area)
    # Through-gauges extend through the full thickness. Place both fingertips
    # on the bar closest to the head, which the fingers contact first.
    tangent = finger_height(split) - min(d, other)
    tests = [circle(30, 0, THUMB_Y)] + [circle(20, x, tangent) for x in (-GRIP_X, GRIP_X)]
    for name, _, _, poly in solids:
        for i, gauge in enumerate(tests):
            if gauge.intersects(poly):
                assert gauge.intersection(poly).area < EPS, (name, "hand gauge", i, d, other)


@lru_cache(None)
def mass_geometry(solid):
    m = mesh_of(solid)
    return m.volume * 1.27e-6, np.r_[m.center_mass, 1.0]  # kg, solid PETG assumed


def gravity(split, d):
    # Virtual work for a vertical head-up toy, one moving face for Split.
    def energy(x):
        e = 0.0
        for p in build(split, x):
            if p.group != "front":
                continue
            mass, com = mass_geometry(p.solid)
            e += 9.81 * mass * (p.matrix @ com)[1]
        return e

    return (energy(d) - energy(d + 0.001)) / 0.001


def bands(split):
    # 1 mm assumed radial wall. Each path has two straight segments and
    # two semicircles. The flat band length is half the centerline length.
    boss = SPLIT_BOSS if split else 0.0
    free = 25.4 if split else 63.5
    lengths = [d - boss + pi * (6 + 1) / 2 for d in [OPEN, PULL]]
    print(
        "Band lay-flat path",
        np.round(lengths, 2),
        "mm, stretch ratios",
        np.round(np.array(lengths) / free, 3),
    )
    assert free < lengths[0]
    # At full opening a larger loop clears BOTH outer lips at once.
    # Test the entire approach from outboard down to the seating plane.
    outer = CAP + 0.8
    approach = slot(0, -boss, -OPEN, outer + 2) - slot(0, -boss, -OPEN, outer)
    floor = 12 if split else 18.6
    for name, lo, hi, p in layers(build(split)):
        if max(hi, -lo) > floor + EPS:
            assert approach.intersection(p).area < EPS, (name, "band mounting path")
    print("Slip-over ratio at open", round((OPEN - boss + pi * (outer + 1) / 2) / free, 3))


def grips():
    x0, y0, x1, y1 = opening().bounds
    assert np.allclose((x1 - x0, y1 - y0), (2 * INNER[0], 2 * INNER[1]))
    for split in [True, False]:
        shell = stem_outline(split)
        for rear in [False, True]:
            name = lettering(split, rear)
            assert shell.contains(name) and shell.contains(trim())
            assert name.distance(trim()) > 1.0
            assert name.distance(shell.boundary) > 1.4
        assert trigger_outline().bounds[1] - PULL > -108.6
    print("Oval opening", x1 - x0, "x", y1 - y0, "mm. Lettering and grooves inside the rim.")


def verify_plate(name, parts):
    """Check flat STL and all individual, named 3MF meshes against the CAD."""
    nominal = pack(parts)
    raw = trimesh.load_mesh(OUT / (name + ".stl"))
    pieces = raw.split(only_watertight=False, repair=False)
    assert len(pieces) == len(parts) and all(m.is_volume for m in pieces)
    assert np.allclose(
        raw.triangles,
        trimesh.util.concatenate([m for _, m in nominal]).triangles,
        atol=0.00003,
        rtol=0,
    )
    with ZipFile(OUT / (name + ".3mf")) as z:
        root = ET.fromstring(z.read("3D/3dmodel.model"))
    models = root.findall(".//{*}object")
    assert len(models) == len(parts) == len(root.findall(".//{*}item"))
    boxes = []
    for obj, (label, m), part in zip(models, nominal, parts):
        assert obj.get("name") == label
        v = np.array(
            [[float(x.get(k)) for k in ("x", "y", "z")] for x in obj.iterfind(".//{*}vertex")]
        )
        f = np.array(
            [[int(x.get(k)) for k in ("v1", "v2", "v3")] for x in obj.iterfind(".//{*}triangle")]
        )
        assert np.allclose(v, m.vertices, atol=1e-6, rtol=0) and np.array_equal(f, m.faces)
        assert abs(v[:, 2].min()) < EPS
        # Confirm every part, including the mirrored finger pads, can move
        # from the print orientation into the assembly by proper rotation.
        p = part.matrix.copy()
        if np.linalg.det(p[:3, :3]) < 0:
            p = p @ np.diag([-1.0, 1.0, 1.0, 1.0])
        assert np.linalg.det(p[:3, :3]) > 0.999
        target = part.placed().vertices
        centered = v - v.mean(axis=0)
        assert any(
            np.allclose(
                centered @ pose(a=turn)[:3, :3].T @ p[:3, :3].T,
                target - target.mean(axis=0),
                atol=2e-5,
            )
            for turn in (0, -90)
        )
        boxes.append(box(*m.bounds[:, :2].flatten()))
    assert min(a.distance(b) for a, b in combinations(boxes, 2)) >= 3.999
    print(name, len(pieces), "flat solids, named meshes and handedness OK")


def main():
    for title, parts in kits().items():
        verify_plate(title, parts)
    for size in SCALES:
        ds = np.linspace(OPEN, PULL, 211)
        edges = np.array([reach(size, d) for d in ds])
        assert np.all(np.diff(edges) < 0)
        follower = np.array([crank(angle_at(d))[0] + 5.6 for d in ds])
        # The link head must not be the widest point in a mock crack.
        assert min(edges - follower) > 0.3
        print(
            size,
            "open / pulled mm",
            np.round(2 * edges[[0, -1]], 2),
            "minimum lateral link margin",
            round(min(edges - follower), 2),
        )
    for split in [True, False]:
        bands(split)
        # Also check independent strokes on the two halves of Toytem.
        for d in np.linspace(OPEN, PULL, 43):
            for rear in [d, OPEN + PULL - d] if split else [d]:
                clear(build(split, d, rear, "bands"), split, d, rear)
        print("Passed nominal interference and grip checks for", "Toytem" if split else "Needle")
        print("Gravity at release, excluding bands (N)", round(gravity(split, OPEN), 3))
    grips()


if __name__ == "__main__":
    main()
