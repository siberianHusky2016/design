"""Check the common snap joint and each size's lobe sweep on the actual solids.

The bent hook model approximates insertion only. The return centerline ignores
elastic stiffness. Check springback, friction and rocking on unloaded prints.
"""

from dataclasses import replace
from functools import lru_cache
from math import pi

import numpy as np
from shapely import LineString, Point, Polygon

from design.core.geometry import pose
from design.products.mildcountry import profiles as m
from design.products.mildcountry.parts import head, lobe


def _section(solid, z, point, *, hole=False):
    """Find the circular seat or slot enclosing a point in the given slice."""
    loops = map(Polygon, solid.slice(z).to_polygons())
    (contour,) = [p for p in loops if p.exterior.is_ccw != hole and p.contains(point)]
    return contour


@lru_cache(None)
def _check_snap(h, side):
    fit = head.FIT
    stop = fit.face + (fit.seat if h == -1 else 0)
    root = stop + 0.75
    lip = fit.face + fit.plate - fit.well_depth + 0.1
    rod = head.axle(h).transform(pose(side=side)[:3])
    groove = _section(rod, head.groove(h), Point(0, 0))
    assert abs(2 * groove.boundary.distance(Point(0, 0)) - fit.groove_diameter) < 0.01
    tip = rod.trim_by_plane((0, 0, 1), stop - 0.03).refine_to_length(0.24)
    cap = head.plate().transform(
        pose(-h * head.HALF, 0, fit.face + fit.plate, side=-1)[:3]
    )

    def squeezed(amount):
        # Bend the two snap arms inward, then continue the slope past the lip.
        def bend(points):
            moved = np.array(points)
            t = np.maximum(0, (moved[:, 2] - root) / (lip - root))
            k = np.where(t < 1, t * t * (3 - t) / 2, 1 + 1.5 * (t - 1))
            moved[:, 0] -= np.sign(moved[:, 0]) * amount * k
            return moved

        return tip.warp_batch(bend)

    pressed = squeezed(0.35)
    points = pressed.to_mesh().vert_properties[:, :3]
    nose = points[points[:, 2] >= lip - 1e-4]
    assert np.max(np.linalg.norm(nose[:, :2], axis=1)) < fit.cap_hole / 2 - 0.09
    assert 2 * np.min(abs(nose[:, 0])) > 0.50
    assert np.isclose(fit.face + fit.plate - tip.bounding_box()[5], 0.30)
    for shift in np.linspace(9, 0, 55):
        assert (cap.translate((0, 0, shift)) ^ pressed).volume() < 1e-5
    for amount in np.linspace(0.35, 0, 12):
        assert (cap ^ squeezed(amount)).volume() < 1e-5
    assert (cap.translate((0, 0, 0.09)) ^ tip).volume() < 1e-6
    caught = cap.translate((0, 0, 0.11)) ^ tip
    for sign in (-1, 1):
        assert caught.trim_by_plane((sign, 0, 0), 0).volume() > 1e-6


def _check_fit(body, fit):
    origin = Point(0, 0)
    opposite = Point(2 * head.HALF, 0)
    boss = _section(body, m.LAYER + m.BOSS, origin)
    bore = _section(body, m.LAYER + m.BOSS, origin, hole=True)
    slot = _section(body, m.LAYER / 2, opposite, hole=True)
    seat = _section(fit.bearing_pocket(), fit.seat / 2, origin)
    clearance = seat.boundary.distance(origin) - fit.boss / 2
    assert abs(2 * boss.boundary.distance(origin) - fit.boss) < 0.01
    assert abs(clearance - fit.radial_clearance) < 0.01
    assert abs(bore.boundary.distance(origin) - fit.lobe_bore / 2) < 0.005
    assert abs(slot.boundary.distance(opposite) - fit.slot_radius) < 0.005
    assert np.isclose(body.bounding_box()[5], m.LAYER + m.BOSS + fit.seat)
    return slot


def check(spec):
    """Verify the four catches, bearing fit and 225 lobe positions."""
    for h in (-1, 1):
        for side in (-1, 1):
            _check_snap(h, side)

    fit = head.FIT
    origin = Point(0, 0)
    body = head.lobe(spec)
    slot = _check_fit(body, fit)
    # Changing both diameters must update the actual pocket, bore and slot.
    larger = replace(fit, shaft=fit.shaft + 0.2, boss=fit.boss + 0.1)
    _check_fit(lobe.lobe(spec, larger), larger)
    for z, d in [(0.75, head.STUD_D), (head.STUD_HEIGHT - 0.1, head.LIP_D)]:
        center = Point(*m.STUD)
        stud = _section(body, m.LAYER + z, center)
        assert abs(2 * stud.boundary.distance(center) - d) < 0.01

    # In each stack extreme the whole ring section must fit on the stud,
    # above its 0.5 mm root bevel and below the shoulder at 2.25 mm.
    for gaps in np.eye(4) * sum(head.NOMINAL):
        inner, _, outer = head.stack(gaps)
        for depth in (
            inner - m.LAYER - head.groove(-1),
            head.groove(1) - outer - m.LAYER,
        ):
            assert depth - head.RING_D / 2 >= 0.5 - 1e-6
            assert depth + head.RING_D / 2 < 2.25

    clearance = np.inf
    lengths = []
    for t in np.linspace(0, 1, 225):
        axle = Point(*m.polar(2 * head.HALF, spec.sweep * t))
        assert slot.contains(axle)
        clearance = min(clearance, slot.boundary.distance(axle) - fit.shaft / 2)
        ring = LineString(head.ring_path(spec, t))
        assert ring.is_ring and ring.distance(origin) > (fit.boss + head.RING_D) / 2
        lengths.append(ring.length)
    assert clearance > 0.6 and np.all(np.diff(lengths) > 0)
    # Light 11 mm ID ring with a round 1 mm section.
    assert lengths[0] > pi * (11 + head.RING_D)
    print(
        f"Four snap ends retained. 225 positions, minimum slot clearance {clearance:.3f} mm."
    )
