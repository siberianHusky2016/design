"""Nominal enclosure, independent actuation and stop checks for Alpine Enclosed."""

from itertools import combinations, product

import numpy as np
from shapely.affinity import rotate

from design.components.hardware import screw
from design.core.geometry import mesh_of, post
from design.products.keychains.poppy_square import pivot

from ..compact.check import disjoint
from ..pull import fan
from . import mechanism as m
from . import spiral


def continuous_band(solid, r0, r1, z0, z1):
    """A complete annulus must remain, including under windows and the lug."""
    witness = post(2 * r1, z1 - z0, z0, 2 * r0)
    assert abs((witness - solid).volume()) < 1e-6, (r0, r1, z0, z1)


def enclosure():
    # The covers are circular so these checks apply unchanged at any angle.
    for front in (True, False):
        cup = m.lobe(True, front)
        continuous_band(cup, 3.48, 13.52, m.INNER, m.INNER + pivot.FAN)
        continuous_band(cup, 12.53, 13.52, m.LIP_Z, m.INNER)
        continuous_band(cup, 12.10, 13.52, m.WALL_Z, m.INNER)
    continuous_band(m.plate(), 6.18, 12.12, 0, m.STEP_Z)
    continuous_band(m.plate(), 6.18, 13.95, 0, m.PLATE_Z)
    # Include outer plate and post end play. Both cups can move out as far
    # as their respective sleeve flanges. The plates can slide to one end
    # until the far lip touches the plate. Bound the other gap conservatively.
    out = pivot.HALF + pivot.BARREL - 2 * pivot.FAN - m.INNER
    seam = m.LIP_Z - m.PLATE_Z
    overlap = m.STEP_Z - m.LIP_Z
    worst = overlap - out - (out + seam)
    assert 0 < seam < 0.20 and worst > 0.19
    assert (m.CUP_R - m.LIP_R) >= 1.0 and m.LIP_R - m.STEP_R > 0.3
    assert m.STEP_R - spiral.TIP_R > 0.3
    assert m.SPRING_Z > m.STEP_Z and m.SPRING_Z + spiral.DEPTH < m.INNER
    print(
        f"Nominal seam {seam:.3f}, lip overlap {overlap:.3f}, "
        f"lower bound with axial play {worst:.3f} mm"
    )


def gravity(poses):
    # Change in the first mass moment per radian bounds the torque for
    # any direction of gravity. Use solid PETG and include the moving spring.
    first = []
    for pose in poses:
        parts = [mesh_of(p) for p in pose]
        grams = np.array([p.volume for p in parts]) * 1.25e-3
        first.append(grams @ np.array([p.center_mass[:2] for p in parts]))
    rate = np.gradient(first, np.pi / 180, axis=0, edge_order=2)
    weight = np.linalg.norm(rate, axis=1) * 9.81e-3
    torque = np.array([spiral.solve(a).torque_nmm for a in range(len(poses))])
    margin = min(torque - weight)
    assert margin > 0
    return margin


def motion():
    angles = range(m.LIMIT + 1)
    fixed = m.fixed()
    for (n, p), (k, q) in combinations(fixed.items(), 2):
        disjoint(p, q, (n, k))
    frame = fixed["Frame"]
    groups = {}
    for sign in (-1, 1):
        groups[sign] = poses = [m.moving(sign, a) for a in angles]
        margin = gravity(poses)
        for angle, pose in enumerate(poses):
            cup, outer, spring = pose
            for i, body in enumerate(pose):
                for name, stationary in fixed.items():
                    disjoint(body, stationary, (sign, angle, i, name))
            for (i, a), (j, b) in combinations(enumerate(pose), 2):
                disjoint(a, b, (sign, angle, i, j))
            assert cup.min_gap(outer, 0.4) > 0.16
            assert cup.min_gap(spring, 0.1) < 0.005
            assert cup.min_gap(frame, 0.5) > 0.12
            stop = outer.min_gap(frame, 0.5)
            if angle in (0, m.LIMIT):
                assert stop < 0.004, (sign, angle, "missed stop", stop)
            else:
                assert stop > 0.04, (sign, angle, "early stop", stop)
        for outside in (-0.50, m.LIMIT + 0.50):
            test = poses[0][1].rotate((0, 0, -sign * outside))
            assert (test ^ frame).volume() > 0.003
        print(f"Side {sign:+}, min ideal torque above gravity {margin:.3f} N mm")
    # Rigid collisions depend only on relative rotation. Flexible strips
    # occupy opposite half spaces and the opposite inner cup cannot reach
    # them. The only outer part in the strip's Z range is a post or grip.
    for a, b in product(angles, repeat=2):
        for i, p in enumerate(groups[-1][a]):
            for j, q in enumerate(groups[1][b]):
                if i < 2 and j < 2 and a and b < m.LIMIT:
                    continue  # a=0 or b=LIMIT covers every possible sum.
                disjoint(p, q, (a, b, i, j))
    print(f"{len(angles) ** 2} independent poses, {2 * m.LIMIT + 1} relative angles")


def check():
    assert len(m.assembly()) == 14 and len(m.printable()) == 11
    assert 0 < fan.PORT - m.PEG < 0.5 and 0 < m.PEG_LENGTH < pivot.FAN
    assert 0 < pivot.PAST < pivot.SLOT - screw.NUT_H and pivot.TIP > 0
    for part in m.printable().values():
        mesh_of(part)
    enclosure()
    motion()
    angles = np.linspace(0, m.LIMIT, 281)
    for name, plan in [("Pad", m.pad()), ("Crown", m.crown())]:
        bounds = np.array([rotate(plan, -a, origin=(0, 0)).bounds for a in angles])
        span = bounds[:, 2] * 2
        assert max(np.diff(span)) < 0
        if name == "Pad":
            assert min(bounds[:, 0]) > 2.0
        print(f"{name} span {span[0]:.3f} to {span[-1]:.3f} mm")
    for a in (0, m.LIMIT):
        dims = np.array([p.bounding_box() for p in m.assembly(a, a).values()])
        size = dims[:, 3:].max(axis=0) - dims[:, :3].min(axis=0)
        assert size[1] < 44 and abs(size[2] - pivot.WIDTH) < 0.005
        if a == 0:
            assert abs(size[0] - m.WIDTH) < 0.005
        print(f"Body XYZ at {a} degrees", size.round(3), "mm")


if __name__ == "__main__":
    check()
