"""Kinematics and ideal return of the four lobes and their one shared spring."""

from itertools import combinations, product

import numpy as np
from shapely.affinity import rotate

from design.components.hardware import screw
from design.core.geometry import mesh_of
from design.products.toytem.parts.geometry import rot

from ..compact.check import disjoint
from ..open import mechanism as previous
from ..open.check import dimensions
from . import mechanism as m
from . import spiral

ANGLES = range(m.LIMIT + 1)
TOTALS = range(2 * m.LIMIT + 1)


def first_moment(solid):
    """g mm about the pivot, treating each printed part as solid PETG."""
    part = mesh_of(solid)
    return part.center_mass[:2] * part.volume * 1.25e-3


def return_margin():
    # U depends only on a+b. Its negative derivative pushes both grip
    # angles toward zero. The fixed frame stops the opposite set when
    # just one grip is used. The other set still receives spring torque.
    torque = np.array([spiral.solve(t).torque_nmm for t in TOTALS])
    energy = [spiral.solve(t).energy_nmm for t in TOTALS]
    gradient = np.gradient(energy, np.pi / 180, edge_order=2)
    np.testing.assert_allclose(torque, gradient, atol=0.00015)
    left, right = [sum(first_moment(p) for p in m.moving(sign, 0)) for sign in (-1, 1)]
    # The spring's first moment is in the left lobe's rotating frame.
    # Differentiate with respect to each grip angle independently.
    moment = np.array([first_moment(m.spring_local(t)) for t in TOTALS])
    rate = np.gradient(moment, np.pi / 180, axis=0, edge_order=2)
    j = rot(90)
    margins = []
    for t in TOTALS:
        dl = j @ (left + moment[t]) + rate[t]
        dr = -j @ rot(-t) @ right + rate[t]
        worst = 9.81e-3 * np.linalg.norm([dl, dr], axis=1)
        margins.append(torque[t] - worst)
    minima = np.min(margins, axis=0)
    assert min(minima) > 0
    print("Minimum ideal return margin above gravity, L/R", minima.round(3), "N mm")
    print(
        "Ideal return torque per grip at rest / one / both",
        torque[:: m.LIMIT].round(3),
        "N mm",
    )


def static_fit():
    fixed = m.fixed()
    assert len(m.assembly()) == 10 and len(m.printable()) == 8
    for body in m.printable().values():
        mesh_of(body)
    for (n, p), (k, q) in combinations(fixed.items(), 2):
        disjoint(p, q, (n, k))
    assert (m.dogs() - m.mirror(m.face(True, False))).area < 1e-6
    assert (m.fork() - m.face(True, True)).area < 1e-6
    assert abs(m.PORT - 2 * m.POST_R - 0.4) < 1e-6
    assert abs(m.HUB - m.D - 0.4) < 1e-6
    for name in ("Screw", "Nut"):
        bounds = fixed[name].bounding_box()
        assert max(abs(bounds[2]), abs(bounds[5])) < m.HALF - 0.4
    engagement = -m.TIP - m.NUT_SEAT - screw.NUT_H
    assert engagement > 0.40
    print(f"Screw beyond nut {engagement:.3f}, tip inset {m.HALF + m.TIP:.3f} mm")


def motion():
    frame = m.frame()
    fixed = m.fixed()
    groups = {}
    # Check all parts against the stationary axle and the frame in world coordinates.
    for sign in (-1, 1):
        groups[sign] = [m.moving(sign, a) for a in ANGLES]
        for angle, pair in enumerate(groups[sign]):
            inner, outer = pair
            disjoint(inner, outer, (sign, angle, "post"))
            assert inner.min_gap(outer, 0.4) > 0.18
            for index, body in enumerate(pair):
                for name, part in fixed.items():
                    disjoint(body, part, (sign, angle, index, name))
            stop = outer.min_gap(frame, 1)
            if angle in (0, m.LIMIT):
                assert stop < 0.004, (sign, angle, stop)
            else:
                assert stop > 0.04, (sign, angle, stop)
        for angle in (-0.5, m.LIMIT + 0.5):
            outer = groups[sign][0][1].rotate((0, 0, -sign * angle))
            assert (outer ^ frame).volume() > 0.003

    # In the left lobe's frame all relative positions, INCLUDING the
    # deformed spring, depend only on the sum. Every independent pose
    # is tested against the fixed parts; reuse identical internal tests.
    checked = set()
    for left, right in product(ANGLES, repeat=2):
        total = left + right
        spring = m.shared(left, right)
        for key, part in fixed.items():
            disjoint(spring, part, (left, right, "spring", key))
        if total in checked:
            continue
        a = groups[-1][left]
        b = groups[1][right]
        for i, p in enumerate(a):
            for j, q in enumerate(b):
                disjoint(p, q, (left, right, i, j))
        for inner, outer in (a, b):
            disjoint(inner, spring, ("inner", left, right))
            disjoint(outer, spring, ("outer", left, right))
            assert inner.min_gap(spring, 0.5) < 0.005
            assert outer.min_gap(spring, 1) > 0.50
        local = spiral.outline(total)
        assert (m.dogs() & local).area < 1e-7
        right_view = rotate(local, total, origin=(0, 0))
        assert (right_view & m.fork()).area < 1e-7
        assert m.fork().distance(right_view) < 1e-5
        checked.add(total)
    print(
        f"{len(ANGLES) ** 2} independent poses, {len(checked)} distinct spring shapes"
    )


def check():
    assert 2 * m.LIMIT == spiral.MAX
    static_fit()
    motion()
    return_margin()
    before, after = dimensions(previous), dimensions(m)
    assert np.allclose(before[:2], after[:2], atol=0.01)
    assert abs(after[2] - 2 * m.HALF) < 1e-5
    print(
        "Dimensions at rest",
        after.round(3),
        "mm, thickness reduced by",
        f"{1 - after[2] / before[2]:.1%}",
    )
    print("Dimensions fully squeezed", dimensions(m, m.LIMIT).round(3), "mm")


if __name__ == "__main__":
    check()
