"""Nominal clearances and motion of the two pieces. No strength prediction."""

import numpy as np
from shapely import LinearRing, MultiLineString, build_area

from design.core.geometry import mesh_of

from .. import model as m
from . import model as lock


def section(body, z):
    paths = [LinearRing(p) for p in body.slice(z).to_polygons()]
    return build_area(MultiLineString(paths))


def clear(a, b):
    assert (a ^ b).volume() < 1e-6


def check():
    back, front, orange = lock.halves()
    rigid = lock.fixed_parts()[1]
    parts = [back, front, orange, front + orange]
    for shape in parts:
        assert mesh_of(shape).is_volume
    clear(back, front)
    clear(back, orange)
    clear(front, orange)
    assembled = back + (front + orange)
    np.testing.assert_allclose(
        np.ptp(np.array(assembled.bounding_box()).reshape(2, 3), axis=0),
        np.array([60, 103, 44]) * m.S,
        atol=0.005,
    )
    original = sum(lock.split()[1:], lock.split()[0])
    assert (assembled - original).volume() < 1e-5
    gap = assembled.min_gap(m.split_ring(), 2)
    assert gap > 1
    clear(assembled, m.cylinder(m.E * m.S, 6.6, -6, 14))
    print(f"Split ring gap {gap:.3f} mm. Eye admits a centered 6.6 mm gauge.")

    # Each button follows the same straight path. Only one track has a catch.
    pin = lock.stud().trim_by_plane((0, 0, 1), 0)
    track = lock.track()
    for lift in np.linspace(0, lock.TIP, 37):
        inserted = pin.translate((0, lock.TRAVEL, -lift)).trim_by_plane((0, 0, 1), 0)
        assert (inserted - track).volume() < 1e-6
    latch = lock.catch()
    # At fully seated the three shoulders must block a direct lift.
    for y in np.linspace(0, lock.TRAVEL, 79):
        head = pin.translate((0, y, 0))
        assert (head - track).volume() < 1e-6
        if y <= 7.1:
            raised = head.translate((0, 0, -1.8)).trim_by_plane((0, 0, 1), 0)
            assert (raised - track).volume() > 0.01
    # Check the real halves during the slide. The upper stud temporarily
    # bends the leaf. Its root remains attached to the stationary socket.
    for y in np.linspace(0, lock.TRAVEL, 14):
        clear(back, rigid.translate((0, -y, 0)))
    clear(pin, latch)
    assert (pin.translate((0, lock.TOOTH_Y, 0)) ^ latch).volume() > 0.5
    assert (pin.translate((-lock.PLAY, lock.TOOTH_Y, 0)) ^ latch).volume() > 0.1
    # Sweep the stem across the leaf. The check allows 0.03 mm extra
    # motion between the ideal circular follower and the curved beam.
    for y in np.linspace(0, 3.6, 73):
        flex = lock.flex(y)
        leaf = lock.catch(flex)
        clear(pin.translate((0, y, 0)), leaf)
        assert (leaf - lock.relief() - latch).volume() < 1.0e-5
    stroke = lock.flex(lock.TOOTH_Y)
    strain = 1.5 * lock.WIDTH * stroke / (lock.TOOTH_Y - lock.ROOT) ** 2
    print(f"Leaf sweep to {stroke:.2f} mm. Ideal bending strain {100 * strain:.2f}%.")
    # Test the retaining shoulders directly using the printed solids.
    for x, y in lock.STUDS:
        fastener = pin.translate((x, y, lock.SEAM))
        assert (fastener.translate((0, 0, -0.4)) ^ front).volume() > 0.02
        clear(fastener.translate((0, 0, -0.12)), front)
    print("All three heads captured. Straight lift free at 0.12 mm, blocked at 0.4 mm.")

    # Check wall thickness through the cavity, including the adjacent relief.
    mins = []
    for z in np.linspace(0.01, lock.DEPTH - 0.01, 18):
        stock = section(lock.split()[1], lock.SEAM + z)
        slots = [section(lock.place(track, p), lock.SEAM + z) for p in lock.STUDS]
        if z < lock.HEIGHT + 1:
            slots[-1] |= section(
                lock.place(lock.relief(), lock.STUDS[-1]), lock.SEAM + z
            )
        assert all(stock.contains(q) for q in slots)
        mins += [q.distance(stock.boundary) for q in slots]
        mins += [q.distance(h) for i, q in enumerate(slots) for h in slots[i + 1 :]]
    print(f"Minimum sampled wall between slots or to exterior {min(mins):.2f} mm.")
    assert min(mins) > 1.0
    # Both pieces surround the same opening on the seam, so a ring through
    # both limits reverse travel even if the catch wears. Check before release.
    bore = section(lock.split()[1], lock.SEAM + 0.01).interiors
    eye = max(bore, key=lambda p: p.length)
    print("Mating plane eye", eye.bounds)
    assert eye.bounds[3] - eye.bounds[1] < 7.1
    clear(front.translate((0, -2, 0)), m.split_ring())
    assert (front.translate((0, -3, 0)) ^ m.split_ring()).volume() > 0
    print("Entry, seating, slide, capture, and centered ring stop passed.")


if __name__ == "__main__":
    check()
