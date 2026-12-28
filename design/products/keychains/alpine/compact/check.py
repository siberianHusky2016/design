"""Check Alpine Compact motion at nominal dimensions, including the split ring.

The two PETG return strips belong to the frame. Only their short anchor tabs
may intersect it. Units are mm, degrees and N mm. No physical test is implied.
"""

from itertools import combinations, product

import numpy as np
from shapely import LineString, box
from shapely.affinity import rotate

from design.components.hardware import screw
from design.core.geometry import mesh_of, prism
from design.products.keychains.poppy_square import pivot

from .. import model
from ..pull import fan
from . import leaf
from . import mechanism as m


def disjoint(p, q, info):
    a, b = p.bounding_box(), q.bounding_box()
    if any(a[i + 3] <= b[i] or b[i + 3] <= a[i] for i in range(3)):
        return
    overlap = abs((p ^ q).volume())
    assert overlap < 1.0e-5, (info, overlap)


def gravity(sign, poses):
    """Bound gravity on two lobes plus the modeled flexure at each angle.

    The derivative of the first mass moment gives the gravity contribution
    per radian. Evaluate the deforming strip by a finite difference. Use the
    vector norm to include the worst gravity direction for each sample.
    """
    first = []
    masses = []
    for pose in poses:
        parts = [mesh_of(p) for p in pose]
        grams = np.array([p.volume for p in parts]) * 1.25e-3
        first.append(grams @ np.array([p.center_mass[:2] for p in parts]))
        masses.append(grams.sum())
    torque = np.array([leaf.solve(a).torque_nmm for a in range(len(poses))])
    grav = (
        np.linalg.norm(
            np.gradient(np.array(first), np.pi / 180, axis=0, edge_order=2), axis=1
        )
        * 9.81e-3
    )
    margin = np.min(torque - grav)
    print(
        f"{'Right' if sign > 0 else 'Left'} group incl. spring: {masses[0]:.3f} g solid PETG, max gravity {grav.max():.3f}, min ideal return margin {margin:.3f} N mm"
    )
    assert margin > 0


def check():
    assert m.LIMIT == leaf.MAX and m.LIMIT <= fan.TRAVEL
    assert np.allclose((leaf.PX, leaf.PY), fan.FOLLOWER)
    assert 0 < fan.PORT - m.PEG < 0.5 and 0 < m.PEG_LENGTH < pivot.FAN
    assert m.PAD_BACK - m.FRONT > 0.5
    assert 0 < pivot.PAST < pivot.SLOT - screw.NUT_H
    assert 0 < pivot.TIP and leaf.BORE > 2 * leaf.R
    angles = range(m.LIMIT + 1)
    base = m.assembly(0, 0)
    fixed = m.fixed()
    assert len(fixed) == 7 and len(base) == 13
    prints = m.printable()
    assert len(prints) == 7
    for part in prints.values():
        mesh_of(part)
    for (n, p), (k, q) in combinations(fixed.items(), 2):
        disjoint(p, q, (n, k))
    frame = fixed["Frame"]
    ring = (
        model.solid(model.ring())
        .rotate((0, 90, 0))
        .translate((0, -34.8 - model.RING_CENTER, -3.8))
    )
    assert frame.min_gap(ring, 2) > 0.5
    print(
        f"20 mm ring in one centered pose, frame clearance {frame.min_gap(ring, 2):.3f} mm"
    )
    groups = {}
    for sign in (-1, 1):
        poses = [m.moving(sign, float(a)) for a in angles]
        groups[sign] = poses
        gravity(sign, poses)
        # Only the short anchored end is fused to the frame.
        x, y = leaf.ROOT
        tab = prism(box(sign * x - 0.5, y - 0.6, sign * x + 0.5, y + 0.001), 20, -10)
        outside_anchor = frame - tab
        contacts = []
        ring_gaps = []
        for angle, pose in enumerate(poses):
            front, rear, strip = pose
            c = leaf.solve(angle)
            assert abs(np.linalg.norm(c.pad - c.eye) - leaf.CLEARANCE) < 1.0e-6
            assert c.torque_nmm > 0 and c.strain < 0.015
            assert LineString(c.points).is_simple
            assert (
                0.48 * leaf.WIDTH * leaf.THICK
                < (strip ^ frame).volume()
                < 0.52 * leaf.WIDTH * leaf.THICK
            )
            for i, body in enumerate(pose):
                for name, stationary in fixed.items():
                    other = outside_anchor if i == 2 and name == "Frame" else stationary
                    disjoint(body, other, (sign, angle, i, name))
                ring_gaps.append(body.min_gap(ring, 2.0))
            for (i, a), (j, b) in combinations(enumerate(pose), 2):
                disjoint(a, b, (sign, angle, i, j))
            assert front.min_gap(rear, 0.4) > 0.16
            contacts.append(front.min_gap(strip, 0.1))
            stop = front.min_gap(frame, 0.5)
            if angle in (0, m.LIMIT):
                assert stop < 0.003, (sign, angle, "missed stop", stop)
            else:
                assert stop > 0.04, (sign, angle, "early stop", stop)
        print(
            f"Side {sign:+}, max spring wall gap {max(contacts):.5f}, min ring gap {min(ring_gaps):.3f} mm"
        )
        assert max(contacts) < 0.005 and min(ring_gaps) > 0.50
        for outside in (-0.50, m.LIMIT + 0.50):
            p = poses[0][0].rotate((0, 0, -sign * outside))
            assert (p ^ frame).volume() > 0.003, (sign, outside, "missing stop")
    # Rigid-vs-rigid intersections depend only on the sum of the turns.
    # Recheck all pairs containing a flexible spring for every combination.
    sums = set()
    for a, b in product(angles, repeat=2):
        for i, p in enumerate(groups[-1][a]):
            for j, q in enumerate(groups[1][b]):
                if i < 2 and j < 2 and a + b in sums:
                    continue
                disjoint(p, q, (a, b, i, j))
        sums.add(a + b)
    print(f"{len(angles) ** 2} independent poses, {len(sums)} rigid relative angles")
    pads = [rotate(m.pad(), -a, origin=(0, 0)) for a in np.linspace(0, m.LIMIT, 281)]
    inside, outside = np.array([[p.bounds[0], p.bounds[2]] for p in pads]).T
    assert np.all(np.diff(inside) < 0) and np.all(np.diff(outside) < 0)
    gap = 2 * inside[-1]
    assert gap > 4.0
    ring_half_width = max(abs(ring.bounding_box()[j]) for j in (0, 3))
    assert inside[-1] - ring_half_width > 0.3
    print(
        f"Pad span {2 * outside[0]:.3f} to {2 * outside[-1]:.3f} mm, minimum gap {gap:.3f} mm. Centered ring axial margin {inside[-1] - ring_half_width:.3f} mm, no tilt."
    )
    reach = [rotate(fan.profile(), -a, origin=(0, 0)).bounds[2] for a in angles]
    assert np.all(np.diff(reach) < 0)
    print(f"Lobe span {2 * reach[0]:.3f} to {2 * reach[-1]:.3f} mm")
    for a in (0, m.LIMIT):
        dims = np.array([p.bounding_box() for p in m.assembly(a, a).values()])
        extent = dims[:, 3:].max(axis=0) - dims[:, :3].min(axis=0)
        assert extent[1] < 40 and abs(extent[2] - pivot.WIDTH) < 0.005
        if a == 0:
            assert abs(extent[0] - m.WIDTH) < 0.005
        print(f"Body XYZ at {a} degrees", extent.round(3), "mm")


if __name__ == "__main__":
    check()
