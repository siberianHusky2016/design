"""Check the nominal tangent geometry, opening direction and independent grip travel."""

from itertools import combinations, product
from math import cos, radians

import numpy as np
from shapely import LineString, Point

from design.components.hardware import screw
from design.core.geometry import mesh_of

from ..compact.check import disjoint
from ..open.check import dimensions
from ..oring import band as old_band
from ..oring import mechanism as original
from ..single.check import first_moment
from . import band
from . import mechanism as m

ANGLES = range(m.LIMIT + 1)


def return_path():
    # With equal strand tensions, the torque on either peg is T times
    # the derivative of the belt envelope perimeter per radian. Check
    # this against the cross product of both tangents with the peg arm.
    lengths, levers, radii = [], [], []
    for total in np.linspace(0, 2 * m.LIMIT, 225):
        half = radians(band.CLOCK + total / 2)
        lever = band.ARM * cos(half) - (band.AXLE_R - band.PEG_R)
        assert lever > 0
        curve = band.pose(0, total)
        path = LineString(np.vstack([curve.points, curve.points[0]]))
        assert path.is_ring
        length = (1 + curve.strain) * band.FREE
        assert abs(length - path.length) < 0.002
        assert abs(curve.radius**2 * length - (band.CORD / 2) ** 2 * band.FREE) < 1e-8
        for center, seat in [
            (np.zeros(2), band.AXLE_R),
            (band.peg(1, total), band.PEG_R),
            (band.peg(-1, 0), band.PEG_R),
        ]:
            assert abs(path.distance(Point(center)) - curve.radius - seat) < 0.001
        right_steps, left_steps, _ = band.ARC_STEPS
        for sign, angle, start, end in [
            (1, total, 0, right_steps),
            (-1, 0, right_steps + 1, right_steps + 1 + left_steps),
        ]:
            center = band.peg(sign, angle)
            v = curve.normals[end] - curve.normals[start]
            force = np.array([-v[1], v[0]])
            torque = center[0] * force[1] - center[1] * force[0]
            assert abs(sign * torque - lever) < 1e-7
        lengths.append(length)
        levers.append(lever)
        radii.append(curve.radius)
    strains = np.array(lengths) / band.FREE - 1
    assert min(strains) > 0 and np.min(np.diff(strains)) > 0
    assert np.all(np.diff(radii) < 0)
    print(
        f"Mean ring stretch at rest / one / both {strains[0]:.2%} / {strains[112]:.2%} / {strains[-1]:.2%}"
    )
    print(f"Effective opening lever {levers[0]:.3f} to {levers[-1]:.3f} mm")
    # This is a requirement on ideal strand tension, not an estimate of
    # what a particular rubber compound delivers on the printed parts.
    gravity = (
        max(
            np.linalg.norm(sum(first_moment(p) for p in m.moving(sign, 0)))
            for sign in (-1, 1)
        )
        * 9.81e-3
    )
    print(
        f"Worst frictionless strand tension needed against lobe weight {gravity / min(levers):.3f} N"
    )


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
    """Verify the design change using the same illustrative rubber for both."""
    # Uniform incompressible neo-Hookean extension. This excludes slip,
    # bending around the pegs, local friction, creep and hysteresis.
    total = np.linspace(0, 2 * m.LIMIT, 225)
    modulus = 5.0  # illustrative Young's modulus in MPa
    results = []
    for loop in (old_band, band):
        stretch = np.array([1 + loop.pose(0, t).strain for t in total])
        volume = np.pi * (loop.CORD / 2) ** 2 * loop.FREE
        energy = volume * modulus / 6 * (stretch**2 + 2 / stretch - 3)
        torque = np.gradient(energy, np.radians(total), edge_order=2)
        results.append(
            (
                stretch[0],
                (stretch[-1] - stretch[0]) * loop.FREE,
                energy[-1] - energy[0],
                torque[-1],
            )
        )
    old, new = results
    assert abs(new[0] - old[0]) < 0.005
    assert new[1] > old[1] and new[2] > old[2] and new[3] > old[3]
    print(f"Additional extension {old[1]:.3f} to {new[1]:.3f} mm")
    print(
        f"Ideal energy added {old[2]:.3f} to {new[2]:.3f} mJ at assumed E = {modulus:g} MPa"
    )
    print(f"Full-squeeze torque {old[3]:.3f} to {new[3]:.3f} N mm per grip")


def check():
    compare()
    assert len(m.assembly()) == 10 and len(m.printable()) == 7
    for body in m.printable().values():
        mesh_of(body)
    for part in ("Screw", "Nut"):
        bounds = m.fixed()[part].bounding_box()
        assert max(abs(bounds[2]), abs(bounds[5])) < m.HALF - 0.4
    assert -m.TIP - m.NUT_SEAT - screw.NUT_H > 0.40
    assert (m.rail() - m.face(True, True)).area < 1e-6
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
