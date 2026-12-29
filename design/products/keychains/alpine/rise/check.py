"""Check oval contact, independent grip motion and opening torque of Alpine Rise."""

from itertools import combinations, product
from math import pi

import numpy as np
from shapely import LinearRing, Point, unary_union

from design.components.hardware import screw
from design.core.geometry import mesh_of

from ..compact.check import disjoint
from ..open.check import dimensions
from ..oring_b import mechanism as original
from . import band
from . import mechanism as m

ANGLES = range(m.LIMIT + 1)


def return_path():
    # Recompute the contact hull using the physical shoe contours. This
    # check is independent of the support-function integral in band.py.
    axle = Point(0, 0).buffer(band.AXLE_R, quad_segs=192)
    for t in np.linspace(0, 2 * m.LIMIT, 113):
        left, right = min(t, m.LIMIT), max(0, t - m.LIMIT)
        curve = band.pose(left, right)
        path = LinearRing(curve.points)
        assert path.is_simple
        seats = [axle, m.shoe(-1, left), m.shoe(1, right)]
        hull = unary_union(seats).convex_hull
        neutral = hull.buffer(curve.radius, quad_segs=48)
        assert abs(hull.length - band.length_base(t)) < 0.005
        assert path.hausdorff_distance(neutral.boundary) < 0.005
        assert abs(path.length - (1 + curve.strain) * band.FREE) < 0.004
        for contact in seats:
            assert abs(path.distance(contact) - curve.radius) < 0.002
        assert abs(curve.radius**2 * (1 + curve.strain) - (band.CORD / 2) ** 2) < 1e-9
        # Each straight span must meet both end arcs tangentially.
        steps = np.cumsum(np.array(band.ARC_STEPS) + 1)
        for i in steps:
            a, b = i - 1, i % len(curve.points)
            np.testing.assert_allclose(curve.normals[a], curve.normals[b], atol=1e-11)
            assert abs((curve.points[b] - curve.points[a]) @ curve.normals[a]) < 1e-10


def motion():
    fixed = m.fixed()
    frame = fixed["Frame"]
    for (n, p), (k, q) in combinations(fixed.items(), 2):
        disjoint(p, q, (n, k))
    groups = {}
    for sign in (-1, 1):
        groups[sign] = [m.moving(sign, a) for a in ANGLES]
        for angle, pair in enumerate(groups[sign]):
            inner, outer = pair
            disjoint(inner, outer, (sign, angle, "drive post"))
            assert inner.min_gap(outer, 0.4) > 0.18
            for index, body in enumerate(pair):
                for name, part in fixed.items():
                    disjoint(body, part, (sign, angle, index, name))
            gap = outer.min_gap(frame, 1)
            if angle in (0, m.LIMIT):
                assert gap < 0.004, (sign, angle, gap)
            else:
                assert gap > 0.04, (sign, angle, gap)
        for extra in (-0.5, m.LIMIT + 0.5):
            out = groups[sign][0][1].rotate((0, 0, -sign * extra))
            assert (out ^ frame).volume() > 0.003

    # In the left lobe's frame, relative geometry depends only on the sum
    # of the turns. The rubber sits on an axisymmetric waist. Every fixed
    # object except the waist lies outside the band's Z or radial interval.
    checked = set()
    for left, right in product(ANGLES, repeat=2):
        total = left + right
        if total in checked:
            continue
        ring = m.shared(left, right)
        for name, body in fixed.items():
            disjoint(ring, body, (left, right, "O-ring", name))
        assert ring.min_gap(fixed["Sleeve L"], 0.1) < 0.002
        a, b = groups[-1][left], groups[1][right]
        for i, p in enumerate(a):
            for j, q in enumerate(b):
                disjoint(p, q, (left, right, i, j))
        for inner, outer in (a, b):
            disjoint(inner, ring, ("inner", left, right))
            disjoint(outer, ring, ("outer", left, right))
            assert inner.min_gap(ring, 0.1) < 0.002
            assert outer.min_gap(ring, 1) > 0.50
        checked.add(total)
    assert len(checked) == 2 * m.LIMIT + 1
    print(
        f"{len(ANGLES) ** 2} independent grip combinations, {len(checked)} distinct ring shapes"
    )


def compare():
    # total is in degrees from the open stop. A reset proceeds from 56
    # to 0. This derivative applies to both grips and to one alone.
    total = np.linspace(0, 2 * m.LIMIT, 1121)
    t = np.radians(total)
    lengths = np.array([band.length_base(a) for a in total])
    lever = np.array([band.lever(a) for a in total])
    energy = np.array([band.energy(a) for a in total])
    torque = np.array([band.torque(a) for a in total])
    previous = np.array([band.torque_b(a) for a in total])
    contact = band.contact(pi / 2 + t / 2)
    radial = np.linalg.norm(contact, axis=-1)
    np.testing.assert_allclose(np.gradient(lengths, t, edge_order=2), lever, atol=2e-6)
    np.testing.assert_allclose(np.gradient(energy, t, edge_order=2), torque, atol=2e-6)
    assert min(lever) > 0 and max(np.diff(lever)) < 0 and max(np.diff(radial)) < 0
    assert np.all(np.diff(torque) < 0) and min(torque) > 0
    assert torque[0] > previous[0] and torque[-1] < previous[-1]
    print(f"Reset contact radius {radial[-1]:.3f} to {radial[0]:.3f} mm")
    print(f"Effective lever {lever[-1]:.3f} to {lever[0]:.3f} mm")
    print(
        f"Mean O-ring stretch {band.pose(m.LIMIT, m.LIMIT).strain:.2%} to {band.pose(0, 0).strain:.2%}"
    )
    print(
        f"Available ideal energy {energy[-1] - energy[0]:.3f} mJ at assumed E={band.MODULUS:g} MPa"
    )
    print("Torque at 0/25/50/75/100% reset (N mm per grip)")
    print("B", previous[::-280].round(3), "Rise", torque[::-280].round(3))


def check():
    compare()
    assert len(m.assembly()) == 10 and len(m.printable()) == 7
    for body in m.printable().values():
        mesh_of(body)
    for part in ("Screw", "Nut"):
        bounds = m.fixed()[part].bounding_box()
        assert max(abs(bounds[2]), abs(bounds[5])) < m.HALF - 0.4
    assert -m.TIP - m.NUT_SEAT - screw.NUT_H > 0.40
    for front in (True, False):
        assert ((m.rail() | m.shoe()) - m.face(True, front)).area < 1e-6
    return_path()
    motion()
    size = dimensions(m)
    np.testing.assert_allclose(size, dimensions(original), atol=0.01)
    print(
        "Body XYZ released / squeezed",
        size.round(3),
        dimensions(m, m.LIMIT).round(3),
        "mm",
    )


if __name__ == "__main__":
    check()
