"""Check the common snap joint and each size's lobe sweep on the actual solids.

The bent hook model approximates insertion only. The return centerline ignores
elastic stiffness. Check springback, friction and rocking on unloaded prints.
"""

from dataclasses import replace
from functools import lru_cache
from math import acos, cos, pi, radians, sin

import numpy as np
from shapely import LineString, Point, Polygon, box

from design.components.joints.keyed import StemJoint
from design.core.geometry import pose, post
from design.products.mildcountry import profiles as m
from design.products.mildcountry.parts import bridge, head, lobe

# Bound rotational slack of the collar key, including lateral travel. The
# nominal contact test below keeps the elastic path fixed and rotates the shaft.
TURN_LIMIT = 9.0


def _section(solid, z, point, *, hole=False):
    """Find the circular seat or slot enclosing a point in the given slice."""
    loops = map(Polygon, solid.slice(z).to_polygons())
    (contour,) = [p for p in loops if p.exterior.is_ccw != hole and p.contains(point)]
    return contour


@lru_cache(None)
def _bridge_fit(h):
    """Slide a complete axle into its bridge socket and verify the flat key."""
    fit = head.FIT
    body = bridge.bridge().translate((0, 0, -fit.bridge_half))
    shaft = head.axle(h)
    center = h * head.HALF
    seated = shaft.translate((center, 0, 0))
    for offset in np.linspace(44, 0, 89):
        moving = seated.translate((0, 0, h * offset))
        assert (moving ^ body).volume() < 1e-6
        if offset > 0:
            assert moving.min_gap(body, 0.25) > fit.bridge_clearance - 0.002
    # The shoulder must stop further travel. The D shape rejects a reversed flat.
    assert (seated.translate((0, 0, -0.02 * h)) ^ body).volume() > 0.01
    wrong = shaft.rotate((0, 0, 180)).translate((center, 0, 0))
    assert (wrong ^ body).volume() > 1

    # The flat's outer corner sweeps a circle. Allow the shaft to move away
    # from the pocket flat by its entire nominal diametral clearance.
    r = fit.collar / 2
    q = fit.bed_radius
    turn = acos(q / r) - acos((q + 2 * fit.bridge_clearance) / r)
    assert turn < radians(TURN_LIMIT)
    for sign in (-1, 1):
        loose = shaft.rotate((0, 0, sign * TURN_LIMIT)).translate(
            (center, fit.bridge_clearance, 0)
        )
        assert (loose ^ body).volume() > 1e-3

    # Measure the narrow web between the driver tunnel and each axle aperture.
    joint = StemJoint.universal(center=fit.bridge_half)
    web = head.HALF - (joint.tunnel + fit.bridge_bore) / 2
    a, b = body.ray_cast((0, 0, 0), (center, 0, 0))
    assert web >= 0.449 and np.isclose(abs(a.position[0] - b.position[0]), web)

    # Check the D shape and 45-degree entry on the *actual* collar pocket.
    floor = fit.bridge_half - (fit.seat if h == 1 else 0)
    for depth in (fit.entry / 2, fit.collar_depth / 2):
        contour = _section(body, h * (floor - depth), Point(center, 0), hole=True)
        extra = fit.bridge_clearance + max(0, fit.entry - depth)
        assert np.isclose(contour.bounds[1], -fit.bed_radius - extra)
        assert np.isclose(contour.bounds[3], fit.collar / 2 + extra)

    # Bed plane runs uninterrupted from shoulder to shoulder. The smallest
    # cross section lies in a groove. These are geometric, not load ratings.
    stop = fit.face + (fit.seat if h == -1 else 0)
    land = _section(shaft.rotate((90, 0, 0)), -fit.bed_radius + 1e-4, Point(0, 0))
    assert np.allclose(land.bounds[1::2], [-stop, stop])
    # A continuous 2 mm strip lies on the bed, including across both grooves.
    assert land.covers(LineString([(-1, -stop + 0.01), (-1, stop - 0.01)]))
    assert land.covers(LineString([(1, -stop + 0.01), (1, stop - 0.01)]))
    for z, diameter, minimum in (
        (0, fit.shaft, 0.965),
        (-fit.groove(h), fit.groove_diameter, 0.985),
        (fit.groove(h), fit.groove_diameter, 0.985),
    ):
        section = _section(shaft, z, Point(0, 0))
        r = diameter / 2
        assert np.allclose(section.bounds, (-r, -fit.bed_radius, r, r))
        assert section.area > minimum * pi * r**2
        assert section.boundary.distance(Point(0, 0)) >= fit.bed_radius - 1e-5


@lru_cache(None)
def _check_snap(h, side):
    fit = head.FIT
    stop = fit.face + (fit.seat if h == -1 else 0)
    root = fit.split_root(h)
    lip = fit.shoulder
    ledge = fit.face + fit.plate - fit.well_depth
    rod = head.axle(h).transform(pose(side=side)[:3])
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

    # Verify the relaxed length and radial overlap on the actual hook solid.
    # V2.4 left 0.10 mm after the shoulder and only 0.25 mm of radial bite.
    assert np.isclose(rod.bounding_box()[5] - rod.bounding_box()[2], 74.90)
    assert np.isclose(lip - ledge, 0.25)
    assert np.isclose(fit.face + fit.plate - tip.bounding_box()[5], 0.15)
    for z in (lip + 0.01, lip + fit.hook_land - 0.01):
        halves = tip.slice(z).to_polygons()
        assert len(halves) == 2
        for half in halves:
            assert np.isclose(max(abs(half[:, 0])) - fit.cap_hole / 2, 0.33)

    pressed = squeezed(fit.squeeze)
    points = pressed.to_mesh().vert_properties[:, :3]
    nose = points[points[:, 2] >= lip - 1e-4]
    assert np.max(np.linalg.norm(nose[:, :2], axis=1)) < fit.cap_hole / 2 - 0.09
    assert 2 * np.min(abs(nose[:, 0])) > 0.50
    # A bore 0.15 mm undersize must still pass the compressed hooks.
    sleeve = post(fit.cap_hole, ledge - stop, stop, hole=fit.cap_hole - 0.15)
    tight = cap + sleeve
    for shift in np.linspace(9, 0, 55):
        assert (tight.translate((0, 0, shift)) ^ pressed).volume() < 1e-5
    # Check actual springback space with the plate up to 0.20 mm proud.
    for amount in np.linspace(fit.squeeze, 0, 12):
        assert (cap ^ squeezed(amount)).volume() < 1e-5
        assert (tight.translate((0, 0, 0.20)) ^ squeezed(amount)).volume() < 1e-5
    # The barrel bottoms on the inside floor, so a shaft cannot drift
    # through a seated cap. Any outward cap movement only recesses the
    # nose further. Use the entire shaft here, including its shoulder.
    assert (rod.translate((0, 0, 0.01)) ^ cap).volume() > 0.09
    for lift in (
        0.0,
        fit.catch_clearance / 2,
        fit.catch_clearance - 0.01,
        fit.catch_clearance,
    ):
        moved = cap.translate((0, 0, lift))
        assert (moved ^ rod).volume() < 1e-6
        inset = moved.bounding_box()[5] - rod.bounding_box()[5]
        assert np.isclose(inset, fit.tip_recess + lift)
    # Penetrating the flat ledge by 0.02 mm measures projected engagement
    # area on each hook separately. V2.4 gave 0.91 mm² per hook.
    depth = 0.02

    def catch_areas(plate, hooks, offset):
        caught = plate.translate((offset, 0, fit.catch_clearance + depth)) ^ hooks
        return [
            caught.trim_by_plane((sign, 0, 0), 0).volume() / depth for sign in (-1, 1)
        ]

    assert min(catch_areas(cap, tip, 0)) > 1.24
    # Simulate a 0.20 mm oversize hole, 0.10 mm misalignment and a residual
    # 0.05 mm inward set per hook. Neither hook may pull through its seat.
    wide = cap - post(fit.cap_hole + 0.20, fit.plate + 1, fit.face - 0.5)
    for offset in (-0.10, 0.10):
        assert min(catch_areas(wide, squeezed(0.05), offset)) > 0.17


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


def _lifted_return():
    """Keep both rings on the straight part of each stud at full cap lift."""
    # Slice the actual stud along its axis. The ring lies tangent to the
    # straight shaft by design. Check the root and retaining lip separately.
    stud = lobe._stud().translate((-m.STUD[0], -m.STUD[1], -m.LAYER))
    (section,) = stud.rotate((-90, 0, 0)).slice(0).to_polygons()
    profile = Polygon(section)
    root = profile.intersection(box(0, -1, head.LIP_D, 0.5))
    lip = profile.intersection(box(0, 2.25, head.LIP_D, head.STUD_HEIGHT))
    radius = head.RING_D / 2
    total = sum(head.NOMINAL) + head.FIT.catch_clearance
    assert np.isclose(total, 0.65)
    for gaps in np.eye(4) * total:
        inner, _, outer = head.stack(gaps)
        for depth in (
            inner - m.LAYER - head.groove(-1),
            head.groove(1) - outer - m.LAYER,
        ):
            center = Point(head.STUD_D / 2 + radius, depth)
            assert profile.distance(center) >= radius - 1e-6
            assert depth - radius >= 0.5 - 1e-6
            assert depth + radius < 2.25
            assert min(root.distance(center), lip.distance(center)) > radius + 0.20


def check(spec):
    """Verify the four catches, bearing fit and 225 lobe positions."""
    for h in (-1, 1):
        _bridge_fit(h)
        for side in (-1, 1):
            _check_snap(h, side)
    _lifted_return()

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
    arc_gap = np.inf
    lengths = []
    for t in np.linspace(0, 1, 225):
        axle = Point(*m.polar(2 * head.HALF, spec.sweep * t))
        assert slot.contains(axle)
        clearance = min(clearance, slot.boundary.distance(axle) - fit.shaft / 2)
        points = head.ring_path(spec, t)
        ring = LineString(points)
        # The second arc is the wrap on the axle. Reflecting X for the other
        # lane leaves its Y extent unchanged. Check the groove and both rims.
        wrap = np.asarray(points)[(len(points) - 1) // 2 : -1] - (2 * head.HALF, 0)
        directions = wrap / np.linalg.norm(wrap, axis=1)[:, None]
        assert directions[:, 1].min() * fit.shaft / 2 > -fit.bed_radius + 0.10
        # Check the groove floor at either extreme of the orientation key.
        ang = radians(TURN_LIMIT)
        y = directions[:, 1] * cos(ang) - np.abs(directions[:, 0]) * sin(ang)
        arc_gap = min(arc_gap, fit.bed_radius + y.min() * fit.groove_diameter / 2)
        assert ring.is_ring and ring.distance(origin) > (fit.boss + head.RING_D) / 2
        lengths.append(ring.length)
    assert clearance > 0.6 and np.all(np.diff(lengths) > 0)
    assert arc_gap > 0.06
    # Light 11 mm ID ring with a round 1 mm section.
    assert lengths[0] > pi * (11 + head.RING_D)
    print(
        "Four snap ends retained, both hooks per end. "
        f"225 positions, minimum slot clearance {clearance:.3f} mm. "
        f"Groove arc clears flat by ≥{arc_gap:.3f} mm at ±{TURN_LIMIT:g}°."
    )
