"""Assembly and fit regressions for the common single-screw rocker."""

from itertools import combinations

import numpy as np
from shapely import Point, Polygon

from design.components.hardware import screw
from design.core.geometry import mesh_of
from design.products.toytem.assemblies.cam import Toytem
from design.products.toytem.interfaces import (
    BOLT_Y,
    COVER_SEAT,
    COVER_SKIN,
    FACE_DEPTH,
    HEAD_POCKET_R,
    PIVOT_Y,
    RADIUS,
    RAIL_X,
    SHORT_SEAT,
    SIDE,
    TRIGGER_SCREW,
)
from design.products.toytem.parts import frame, trigger
from design.products.toytem.parts import keyed_trigger as grip
from design.products.toytem.parts.geometry import post, yz
from design.products.toytem.specs import RED

from .assembly import clear


def _keys(front, back):
    """Inspect both assembled shoulders, including the pocket roof and tapered pilot."""
    key = grip.SHOULDER
    keeper, body = (s.rotate((0, -90, 0)) for s in (front, back))
    assert 0.15 <= key.clearance <= 0.25 and key.bottom_gap >= 0.20
    assert key.root_radius >= 0.4

    def rings(solid, height, center):
        contours = map(Polygon, solid.slice(RAIL_X + height).to_polygons())
        return sorted((p for p in contours if p.contains(center)), key=lambda p: p.area)

    gaps = []
    for side, _ in SIDE:
        center = Point(side * key.offset, key.y)
        # A slit through the peg or a pocket open to the edge breaks these counts.
        areas = []
        clearances = []
        for h in np.linspace(0.01, key.length - 0.01, 45):
            (peg,) = rings(body, h, center)
            hole, _ = rings(keeper, h, center)
            assert hole.contains(peg) and peg.area > 0.99 * peg.convex_hull.area
            core = 1.5 if h < key.length - 0.5 else 1.0
            assert peg.boundary.distance(center) >= core
            clearances.append(peg.distance(hole.boundary))
            areas.append(peg.area)
        # The fillet flares at the base. No undercut can catch on withdrawal.
        assert np.max(np.diff(areas)) <= 1e-4
        assert areas[0] > 1.2 * areas[6] and areas[-1] < 0.75 * areas[-6]
        assert not rings(body, key.length + 0.01, center)
        roof = key.length + key.bottom_gap
        assert len(rings(keeper, roof - 0.01, center)) == 2
        assert len(rings(keeper, roof + 0.01, center)) == 1
        gaps.append(min(clearances))
    assert np.allclose(gaps, key.clearance, atol=0.01), gaps
    return min(gaps)


def _curves(back):
    """Both faces must roll inward at both tips, which are integral with 03."""
    # Start beyond the keeper seam. Sample the actual finished outline so a
    # return to a flat bed-facing wing cannot pass by changing the front alone.
    tip = back.bounding_box()[5]
    stations = np.linspace(grip.KEEPER_HALF + grip.TIP_GAP + 0.05, tip - 0.15, 41)
    profiles = []
    for side, _ in SIDE:
        x = np.array([back.slice(z * side).bounds()[::2] for z in stations])
        depth = (x - RAIL_X) * [-1, 1]
        assert np.all(depth[0] > 6) and np.all(depth[-1] < 3)
        assert np.all(depth[0] - depth[30] > 0.8)
        step = np.diff(depth, axis=0)
        assert step.max() < 0.01 and step.min() > -1.25
        profiles.append(depth)
    assert np.allclose(*profiles, atol=1e-4)

    # Each tip grows outward at most 0.20 mm per 0.20 mm print layer,
    # with 0.02 mm tolerance at the transition from the flat bed contact.
    bed = grip.printable(False)
    ends = np.array(
        [bed.slice(z).bounds()[::2] for z in np.arange(0.1, FACE_DEPTH, 0.2)]
    )
    growth = np.diff(ends, axis=0) * [-1, 1]
    assert growth.max() <= 0.22, ("Rear tip overhang", growth.max())


def _plain_cap(cap, keeper, bolt):
    """Check the circular land, removable edge, hooks and screw together."""
    key = grip.CAP
    printed = grip.cover_print(cap)
    rings = []
    for z in (0.10, 0.30, COVER_SKIN - 0.15):
        (face,) = printed.slice(z).to_polygons()
        rings.append(Polygon(face))
    assert all(rings[0].symmetric_difference(p).area < 1e-4 for p in rings[1:])
    assert 2 * key.radius <= 10.0 and key.radius - HEAD_POCKET_R >= 1.0
    assert np.isclose(rings[0].area, np.pi * key.radius**2, rtol=0.002)
    assert np.isclose(cap.bounding_box()[3], RAIL_X + FACE_DEPTH)
    # A pick reaches under the bottom edge through 02, without cutting 16.
    notch = yz(
        post(0.22, COVER_SEAT - 0.45, COVER_SEAT - 0.12, 0, BOLT_Y - key.radius + 0.25)
    )
    clear(keeper, notch.translate((RAIL_X, 0, 0)), "pick access")
    assert cap.min_gap(bolt, 1.0) >= 0.4
    for side, _ in SIDE:
        tab = key.peg(side)
        pocket = key.pocket(side)
        # The insertion stroke needs only the latch overlap, not the entire
        # protrusion. Conservatively shift the whole tab toward the screw.
        flex = key.catch + 0.05
        pressed = tab.translate((-side * flex, 0, 0))
        max_outer = 0
        for depth in np.linspace(0.01, key.length - 0.01, 85):
            (section,) = tab.slice(depth).to_polygons()
            (hole,) = pocket.slice(depth).to_polygons()
            assert Polygon(hole).contains(Polygon(section))
            max_outer = max(max_outer, abs(section[:, 0]).max())
        assert np.isclose(max_outer - key.throat, key.catch)
        pilot = tab.slice(key.length - 0.05).to_polygons()[0]
        assert abs(pilot[:, 0]).max() < key.throat - 0.1
        assert key.inner - flex > screw.HEAD_DIAMETER / 2 + 0.15
        compressed = trigger._cover_pose(pressed.translate((0, 0, COVER_SKIN)), True)
        for shift in np.linspace(0, key.length, 22):
            moving = compressed.translate((shift, 0, 0))
            clear(moving, bolt, "compressed tab at screw")
            clear(moving, keeper, "compressed tab in side recess")


def _logo():
    # Every size has the same grip. Check the actual material split selected
    # by the family, including the handedness when viewed from behind.
    cam = Toytem(RED)
    assert cam.logo_part == 3
    body = cam.grip.wing(False)
    ink, black = cam.logo_inlay(), cam.logo_base()
    assert len(ink.decompose()) == 3 and len(black.decompose()) == 1
    assert (ink - body).volume() < 1e-5 and (body - (black + ink)).volume() < 1e-5
    clear(ink, black, "logo overlap")
    depth = cam.grip.LOGO_DEPTH
    assert depth >= 0.60 and FACE_DEPTH - grip.BLIND_DEPTH - depth >= 1.2
    outside = FACE_DEPTH - RAIL_X
    assert np.allclose(ink.bounding_box()[0::3], [-outside, depth - outside])
    # Rotate both outside views toward the reader before comparing artwork.
    rear = ink.rotate((0, 90, 0)).slice(outside - 0.10)
    original = grip.logo_inlay().rotate((0, -90, 0)).slice(FACE_DEPTH + RAIL_X - 0.10)
    assert (rear - original).area() + (original - rear).area() < 1e-4
    islands = [Polygon(r) for r in rear.to_polygons()]
    assert len(islands) == 3
    assert min(a.distance(b) for a, b in combinations(islands, 2)) > 0.8
    # The two exposed layers stand above the black floor. The third layer
    # embeds the three islands in the body, with the top flush to the rim.
    assert 2 * grip.LOGO_R == 13.0 and grip.LOGO_RECESS == 0.40
    assert np.isclose(depth - grip.LOGO_RECESS, 0.20)
    center = Point(0, grip.LOGO_CENTER_Y)
    field = center.buffer(grip.LOGO_R, quad_segs=40)
    base = black.rotate((0, 90, 0))
    for d in (0.01, 0.10, 0.30, grip.LOGO_RECESS - 0.01):
        mark = ink.rotate((0, 90, 0)).slice(outside - d)
        assert (mark - rear).area() + (rear - mark).area() < 1e-4
        rim, face = sorted(
            map(Polygon, base.slice(outside - d).to_polygons()), key=lambda p: p.area
        )
        assert rim.symmetric_difference(field).area < 0.05
        assert face.buffer(-0.50).contains(rim)
        assert all(rim.buffer(-0.60).contains(p) for p in islands)
    (floor,) = (
        body.rotate((0, 90, 0)).slice(outside - grip.LOGO_RECESS - 0.01).to_polygons()
    )
    assert Polygon(floor).contains(field)
    # Test the entire disk of backing behind the white material, including
    # the part nearest the screw tip and the thumb-side nut slot.
    support = post(
        grip.LOGO_R, outside - depth - 1.2, outside - depth, 0, grip.LOGO_CENTER_Y
    )
    assert (support - base).volume() < 1e-5
    area = ink.volume() / depth
    assert area >= 32.0
    return area


def check(quick=False):
    front, back, cap = grip.wing(True), grip.wing(False), grip.cover()
    for obj in [
        grip.printable(True),
        grip.printable(False),
        grip.cover_print(cap),
    ]:
        assert np.isclose(mesh_of(obj).bounds[0, 2], 0)
        assert len(obj.decompose()) == 1
    assert min(grip.printable(f).slice(0.1).area() for f in (True, False)) > 80
    assert back.bounding_box()[5] - front.bounding_box()[5] > 6
    gap = _keys(front, back)
    _curves(back)
    _plain_cap(cap, front, grip.hardware()[0])
    area = _logo()
    chassis = frame.frame(frame.REINFORCED)
    pins = [
        yz(trigger.pivot_pin()).translate((RAIL_X, PIVOT_Y, side * RADIUS))
        for side, _ in SIDE
    ]
    bolt, nut = grip.hardware()
    for a, b in combinations((front, back, cap, chassis, bolt, nut, *pins), 2):
        clear(a, b, "assembled trigger")
    # Only the screw plug has catches. The full, rigid shoulder keys must
    # slide into the keeper without deflection along the whole approach.
    assert (front ^ cap.translate((0.90, 0, 0))).volume() > 0.10
    plug = grip.cover(grip=False)
    driver = yz(post(3.30, SHORT_SEAT + screw.HEAD_HEIGHT, SHORT_SEAT + 32)).translate(
        (RAIL_X, BOLT_Y, 0)
    )
    for d in np.linspace(0, 14, 5 if quick else 29):
        # The back starts flat on the bench, the frame drops onto pin ends,
        # then the front slides straight over both pins and both shoulder keys.
        clear(back.translate((-d, 0, 0)), chassis, ("rear approach", d))
        moved = front.translate((d, 0, 0))
        for obj in (*pins, chassis, back):
            clear(moved, obj, ("keeper approach", d))
        # The nut moves along +Y from the thumb side. A full rear skin
        # prevents insertion through the back and conceals the thread end.
        for obj in (front, back, chassis):
            clear(nut.translate((0, -d, 0)), obj, ("nut access", d))
            clear(bolt.translate((d, 0, 0)), obj, ("screw access", d))
            clear(driver.translate((d, 0, 0)), obj, ("driver access", d))
        cap_in = plug.translate((d, 0, 0))
        for obj in (front, bolt):
            clear(cap_in, obj, ("cap approach", d))
    assert (nut.translate((0.5, 0, 0)) ^ back).volume() > 5
    assert (nut.translate((-2, 0, 0)) ^ back).volume() > 5
    thread = TRIGGER_SCREW - 2 * SHORT_SEAT - screw.NUT_H
    assert 0.2 < thread < grip.BLIND_DEPTH - SHORT_SEAT - screw.NUT_H - 0.2
    assert FACE_DEPTH - grip.BLIND_DEPTH >= 1.2
    print(
        f"Single-screw trigger · {2 * grip.KEEPER_HALF:.1f} mm keeper, "
        f"{thread:.3f} mm beyond the nut, {gap:.3f} mm minimum key clearance, "
        f"{area:.2f} mm² of white rear inlay.",
        flush=True,
    )


if __name__ == "__main__":
    check()
