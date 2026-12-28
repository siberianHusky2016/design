"""Check the open spring path, independent grips and change in material volume."""

from itertools import combinations, product

import numpy as np
from shapely import Point, Polygon
from shapely.affinity import rotate

from design.components.hardware import screw
from design.core.geometry import circle, mesh_of, prism
from design.products.keychains.poppy_square import pivot
from design.products.toytem.parts.spring import sector

from ..compact.check import disjoint
from ..enclosed import mechanism as previous
from ..enclosed import spiral
from ..enclosed.check import gravity
from ..pull import fan
from . import mechanism as m


def clear_arc():
    # A radial path from the coil to the outside must stay clear through
    # the full spring depth. Only the local fork may interrupt it. Check
    # in the co-rotating frame. The opposite post sweeps outside this band.
    assert m.END - m.START <= 40
    band = circle(28.8) - circle(21.6)
    reach = band - sector(10, 15, m.START - 0.01, m.END + 0.01)
    free = prism(reach, spiral.DEPTH, m.SPRING_Z)
    for front in (False, True):
        disjoint(m.lobe(True, front), free, ("inner", front))
        disjoint(m.lobe(False, front), free, ("outer", front))
        face = m.face(True, front)
        # Each of the four through windows must remain open.
        windows = [
            Polygon(loop)
            for loop in face.interiors
            if not Polygon(loop).contains(Point(0, 0)) and loop.bounds[1] > -5.0
        ]
        assert len(windows) == 4 and min(x.area for x in windows) > 7
    assert m.FRAME_Z < m.SPRING_Z
    assert np.linalg.norm(m.P) - m.POST_R > 14.4
    assert m.pad().distance(Point(0, 0)) > 14.4
    for a in np.linspace(-spiral.PRELOAD, m.LIMIT, 89):
        strip = spiral.profile(a)
        assert np.linalg.norm(strip, axis=1).max() + spiral.WIDTH / 2 < 10.8
        local = rotate(spiral.outline(a), a, origin=(0, 0))
        assert (local & m.fork()).area < 1e-6
        assert local.distance(m.fork()) < 1e-5
    print(
        f"Open arc at the rim {360 - m.END + m.START}°, all four windows on each inner lobe"
    )


def motion():
    fixed = m.fixed()
    for (n, p), (k, q) in combinations(fixed.items(), 2):
        disjoint(p, q, (n, k))
    frame = fixed["Frame"]
    angles = range(m.LIMIT + 1)
    sides = {}
    for sign in (-1, 1):
        sides[sign] = poses = [m.moving(sign, a) for a in angles]
        margin = gravity(poses)
        for a, pose in enumerate(poses):
            inner, outer, spring = pose
            for i, body in enumerate(pose):
                for key, part in fixed.items():
                    disjoint(body, part, (sign, a, i, key))
            for (i, p), (j, q) in combinations(enumerate(pose), 2):
                disjoint(p, q, (sign, a, i, j))
            assert inner.min_gap(outer, 0.4) > 0.16
            assert inner.min_gap(spring, 0.1) < 0.005
            gap = outer.min_gap(frame, 0.5)
            if a in (0, m.LIMIT):
                assert gap < 0.004, (sign, a, "missed stop", gap)
            else:
                assert gap > 0.04, (sign, a, "early stop", gap)
        for angle in (-0.5, m.LIMIT + 0.5):
            outer = poses[0][1].rotate((0, 0, -sign * angle))
            assert (outer ^ frame).volume() > 0.003
        print(f"Side {sign:+}, minimum ideal torque above gravity {margin:.3f} N mm")

    # Rigid pairs depend only on the sum of the opposed turns. Test every
    # unique sum and all pairings that involve either deforming spiral.
    tested = set()
    for a, b in product(angles, repeat=2):
        for i, p in enumerate(sides[-1][a]):
            for j, q in enumerate(sides[1][b]):
                if i < 2 and j < 2 and a + b in tested:
                    continue
                disjoint(p, q, (a, b, i, j))
        tested.add(a + b)
    print(f"{len(angles) ** 2} independent poses, {len(tested)} rigid relative angles")


def dimensions(model, a=0):
    bounds = np.array([p.bounding_box() for p in model.assembly(a, a).values()])
    return bounds[:, 3:].max(axis=0) - bounds[:, :3].min(axis=0)


def check():
    assert len(m.assembly()) == 14 and len(m.printable()) == 10
    assert 0 < fan.PORT - m.PEG < 0.5 and 0 < m.PEG_LENGTH < m.FAN
    assert 0 < m.TIP < pivot.SEAT - screw.NUT_H
    for part in m.printable().values():
        mesh_of(part)
    clear_arc()
    motion()
    angles = np.linspace(0, m.LIMIT, 281)
    for name, plan in [("Grip", m.pad()), ("Crown", m.crown())]:
        bounds = np.array([rotate(plan, -a, origin=(0, 0)).bounds for a in angles])
        span = bounds[:, 2] * 2
        assert max(np.diff(span)) < 0
        if name == "Grip":
            assert min(bounds[:, 0]) > 2.0
        print(f"{name} span {span[0]:.3f} to {span[-1]:.3f} mm")
    before, after = dimensions(previous), dimensions(m)
    assert abs(after[0] - m.WIDTH) < 0.005
    assert after[1] < before[1] and after[2] < before[2]
    assert abs(after[2] - 2 * (m.HEAD + screw.HEAD_HEIGHT)) < 0.005
    print("Released XYZ", before.round(3), "to", after.round(3), "mm")
    print("Pressed XYZ", dimensions(m, m.LIMIT).round(3), "mm")
    old, new = [
        sum(p.volume() for p in model.printable().values()) for model in (previous, m)
    ]
    assert new < 0.60 * old
    print(
        f"CAD volume, printed parts {old:.1f} to {new:.1f} mm³ ({1 - new / old:.1%} reduction)"
    )


if __name__ == "__main__":
    check()
