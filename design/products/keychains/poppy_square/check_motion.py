"""Check square Poppy at independent left and right rocker positions.

The side view looks along Z. Compare the fan edges for crown span and the
outside of the ribbed pads for grip span. Only the body envelope includes
the fixed stops and ring eye. Dimensions in mm. No physical fit or force test.
"""

from itertools import combinations, product

import manifold3d as md
import numpy as np
from shapely.affinity import rotate, translate

from . import leaf, pivot
from . import rocker as r


def spring(deg, side):
    mesh = r.strip(leaf.profile(deg), side)
    solid = md.Manifold(
        md.Mesh(np.array(mesh.vertices, np.float32), np.array(mesh.faces, np.uint32))
    )
    assert solid.status() == md.Error.NoError and solid.volume() > 0
    return solid


def envelope(pieces):
    bounds = np.array([p.bounding_box() for p in pieces])
    return np.max(bounds[:, 3:], axis=0) - np.min(bounds[:, :3], axis=0)


def gravity(group, sign):
    """Rigid moving group only. Bound gravity about Z in any orientation.

    Uniform solid PETG at 1.25 g/cm³, one follower and grip per pair of arms.
    Bearings, the fixed frame and its flexible leaves are not carried by
    the rocker. No allowance for pivot friction, sliding friction or creep.
    """
    mass = 0.0
    first = np.zeros(2)
    for k, p in group[0].items():
        if k.startswith("Leaf"):
            continue
        m = r.mesh_of(p)
        grams = m.volume * 1.25e-3
        mass += grams
        first += grams * m.center_mass[:2]
    first *= 9.81e-3  # g mm -> N mm
    worst = np.linalg.norm(first)
    spring_torque = np.array([leaf.solve(a).torque_nmm for a in group])
    # Gravity toward the eye closes the open rocker. Compare each rotated
    # center of mass to its corresponding leaf torque over the full stroke.
    upright = np.array([sign * (r.rot(-sign * a) @ first)[0] for a in group])
    print(
        f"{'Right' if sign == 1 else 'Left'} moving group {mass:.3f} g solid PETG. "
        f"Gravity at rest, eye down {upright[0]:.3f}, any orientation ≤{worst:.3f} N mm."
    )
    print(
        f"  Minimum frictionless opening torque margin over stroke, "
        f"eye down {np.min(spring_torque - upright):.3f}, "
        f"any orientation {np.min(spring_torque) - worst:.3f} N mm."
    )


def no_overlap(ka, a, kb, b, pose):
    ba, bb = a.bounding_box(), b.bounding_box()
    if any(ba[i + 3] <= bb[i] or bb[i + 3] <= ba[i] for i in range(3)):
        return
    overlap = abs((a ^ b).volume())
    assert overlap < 1e-5, (pose, ka, kb, overlap)


def check():
    assert r.MAX == leaf.MAX
    ref = r.solids()
    for part in ref.values():
        r.mesh_of(part)
    for side in ("L", "R"):
        for name in ("Inner", "Outer"):
            lo, hi = ref[name + " " + side].bounding_box()[2::3]
            assert abs(hi - lo - pivot.FAN) < 1e-6
        assert ref["Inner " + side].min_gap(ref["Outer " + side], 1) > 0.12
        assert ref["Inner " + side].min_gap(ref["Block"], 1) > 0.12
        for cross in ("Follower", "Button"):
            for hand, arm in (("R", "Inner"), ("L", "Outer")):
                gap = ref[cross + " " + hand].min_gap(ref[arm + " " + side], 1)
                assert gap > 0.16, (cross, hand, arm, side, gap)
        for outside in (-0.5, r.MAX + 0.5):
            key = "Follower " + side
            follower = r.pose(key, ref[key], outside, outside)
            assert (follower ^ ref["Block"]).volume() > 0.01

    # Each body is fixed, moves with the right button, or moves with the left.
    # Cache only the unique relative poses of each pair, including the leaves.
    fixed = {
        k: v
        for k, v in ref.items()
        if k.startswith(("Block", "Screw", "Sleeve", "Nut"))
    }
    angles = range(r.MAX + 1)
    right, left = {}, {}
    fan = r.fan()
    grip = translate(r.PAD, r.GX, r.GY)
    reach, tips, gaps, grips = [], [], [], []
    for a in angles:
        hit = leaf.solve(a)
        assert hit.force_n > 0 and hit.torque_nmm > 0
        assert np.allclose(hit.pad, r.rot(-a) @ [r.PX, r.PY], atol=1e-6)
        assert abs(np.linalg.norm(hit.contact - hit.pad) - r.R - leaf.THICK / 2) < 1e-6
        assert hit.arc < leaf.LENGTH - 0.5
        reach.append(rotate(fan, -a, origin=(0, 0)).bounds[2])
        grips.append(r.rot(-a) @ [r.GX, r.GY])
        for group, side, sign, name in [
            (right, "R", 1, "Inner"),
            (left, "L", -1, "Outer"),
        ]:
            key = "Follower " + side
            pad = "Button " + side
            group[a] = {
                k: r.pose(k, v, a if sign > 0 else 0, a if sign < 0 else 0)
                for k, v in ref.items()
                if k.startswith(name) or k in (key, pad)
            }
            body = group[a][key]
            strip = group[a]["Leaf " + side] = spring(a, sign)
            gaps.append(body.min_gap(strip, 0.2))
            stop = body.min_gap(fixed["Block"], 1)
            if a in (0, r.MAX):
                assert stop < 0.002, (key, a, stop)
            else:
                assert stop > 0.10, (key, a, stop)
            assert group[a][pad].min_gap(strip, 1.0) > 0.25
            assert group[a][pad].min_gap(fixed["Block"], 1.0) > 0.25
        tip = right[a]["Button R"].bounding_box()[3]
        assert abs(tip + left[a]["Button L"].bounding_box()[0]) < 1e-6
        assert abs(rotate(grip, -a, origin=(0, 0)).bounds[2] - tip) < 0.005
        tips.append(tip)
    assert max(gaps) < 0.002 and np.all(np.diff(tips) < 0)
    assert np.all(np.diff(reach) < 0) and np.all(np.diff(grips, axis=0)[:, 0] < 0)
    assert len(fixed) + len(left[0]) + len(right[0]) == 17
    rest = envelope([*fixed.values(), *left[0].values(), *right[0].values()])
    assert np.allclose(rest, [r.SIDE, r.SIDE, pivot.WIDTH], atol=0.005, rtol=0)
    assert abs(2 * tips[0] - r.SIDE) < 0.005 and abs(reach[0] - r.TIP) < 0.005
    for (ka, a), (kb, b) in combinations(fixed.items(), 2):
        no_overlap(ka, a, kb, b, "fixed")
    for group in (right, left):
        for angle, moving in group.items():
            for (ka, a), (kb, b) in combinations(moving.items(), 2):
                no_overlap(ka, a, kb, b, angle)
            for (ka, a), (kb, b) in product(moving.items(), fixed.items()):
                no_overlap(ka, a, kb, b, angle)
    for ra, la in product(angles, repeat=2):
        for (ka, a), (kb, b) in product(right[ra].items(), left[la].items()):
            no_overlap(ka, a, kb, b, (ra, la))
    print(f"{len(angles) ** 2} independent combinations, 0–{r.MAX}° at 1° steps")
    print(f"Max leaf-to-follower mesh gap {max(gaps):.5f} mm")
    for a, b in ((0, 0), (r.MAX, 0), (0, r.MAX), (r.MAX, r.MAX)):
        dims = envelope([*fixed.values(), *right[a].values(), *left[b].values()])
        print(
            f"R {a:2d}° L {b:2d}°  crown {reach[a] + reach[b]:.3f}  "
            f"pads {tips[a] + tips[b]:.3f} mm  body XYZ {dims.round(3)} mm"
        )
    print(
        "Right grip center XY, rest and full (mm)",
        grips[0].round(3),
        grips[-1].round(3),
    )
    print("Right grip center travel XY (mm)", (grips[-1] - grips[0]).round(3))
    print(f"Nearest fan to pad edge, same side XY: {fan.distance(grip):.3f} mm")
    print(
        f"Spring torque at rest {leaf.solve(0).torque_nmm:.3f}, full {leaf.solve(r.MAX).torque_nmm:.3f} N mm"
    )
    gravity(right, 1)
    gravity(left, -1)


if __name__ == "__main__":
    check()
