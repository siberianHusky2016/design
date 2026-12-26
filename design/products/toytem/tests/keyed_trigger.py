"""Assembly and fit regressions for the common single-screw rocker."""

from itertools import combinations

import numpy as np
from shapely import Point, Polygon

from cams.Toytem.src.v3.check import clear
from design.components.hardware import screw
from design.core.geometry import mesh_of
from design.products.toytem.assemblies.cam import Toytem
from design.products.toytem.interfaces import (
    BOLT_Y,
    COVER_SKIN,
    FACE_DEPTH,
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


def _key(key):
    # Insertion envelope with the two beams free to bend toward each other.
    # This checks the geometric travel needed, not strain or fatigue life.
    for side, _ in SIDE:
        peg = key.peg(side)
        pocket = key.pocket(side)
        assert len(peg.decompose()) == 2
        sections = []
        for h in np.linspace(0.02, key.length - 0.02, 101):
            leaves = [Polygon(p) for p in peg.slice(h).to_polygons()]
            assert len(leaves) == 2
            assert leaves[0].distance(leaves[1]) > 2 * (key.catch + 0.10)
            (hole,) = pocket.slice(h).to_polygons()
            for leaf in leaves:
                assert Polygon(hole).contains(leaf)
            sections.append(max(a.bounds[3] for a in leaves) - key.y)
        # The pilot fits without flexion, but the shoulders engage the throat.
        neck = key.outer + key.clearance
        assert sections[-1] < neck and abs(max(sections) - neck - key.catch) < 1e-5


def _plain_cap(cap):
    """The first two layer centers share a perimeter. The notch opens only inside."""
    printed = grip.cover_print(cap)
    (first,) = printed.slice(0.10).to_polygons()
    (second,) = printed.slice(0.30).to_polygons()
    (back,) = printed.slice(COVER_SKIN - 0.15).to_polygons()
    assert Polygon(first).symmetric_difference(Polygon(second)).area < 1e-4
    probe = Point(0, -90.55)
    assert Polygon(first).contains(probe) and not Polygon(back).contains(probe)
    for side, _ in SIDE:
        assert Polygon(back).contains(Point(2.2 * side, probe.y))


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
    (face,) = body.rotate((0, 90, 0)).slice(outside - 0.10).to_polygons()
    assert all(Polygon(face).buffer(-2).contains(p) for p in islands)
    area = ink.volume() / depth
    assert area > 2 * trigger.logo_inlay().volume() / trigger.LOGO_DEPTH
    return area


def check(quick=False):
    front, back, cap = grip.wing(True), grip.wing(False), grip.cover()
    for obj in [
        grip.printable(True),
        grip.printable(False),
        grip.cover_print(cap),
    ]:
        assert np.isclose(mesh_of(obj).bounds[0, 2], 0)
        assert obj.slice(0.1).area() > 80
    assert back.bounding_box()[5] - front.bounding_box()[5] > 6
    for key in (grip.SHOULDER, grip.CAP):
        _key(key)
    _plain_cap(cap)
    area = _logo()
    chassis = frame.frame(frame.REINFORCED)
    pins = [
        yz(trigger.pivot_pin()).translate((RAIL_X, PIVOT_Y, side * RADIUS))
        for side, _ in SIDE
    ]
    bolt, nut = grip.hardware()
    for a, b in combinations((front, back, cap, chassis, bolt, nut, *pins), 2):
        clear(a, b, "assembled trigger")
    # A rigid tooth cannot simply slide free. Remove just the tooth bulges
    # for the insertion sweep to isolate contact outside the four catches.
    assert (back ^ front.translate((0.90, 0, 0))).volume() > 0.20
    assert (front ^ cap.translate((0.90, 0, 0))).volume() > 0.10
    core, badge = grip.wing(False, grip=False), grip.cover(grip=False)
    driver = yz(post(3.30, SHORT_SEAT + screw.HEAD_HEIGHT, SHORT_SEAT + 32)).translate(
        (RAIL_X, BOLT_Y, 0)
    )
    for d in np.linspace(0, 14, 5 if quick else 29):
        # The back starts flat on the bench, the frame drops onto pin ends,
        # then the front slides straight over both pins and both shoulder keys.
        clear(back.translate((-d, 0, 0)), chassis, ("rear approach", d))
        moved = front.translate((d, 0, 0))
        for obj in (*pins, chassis, core):
            clear(moved, obj, ("keeper approach", d))
        # The nut moves along +Y from the thumb side. A full rear skin
        # prevents insertion through the back and conceals the thread end.
        for obj in (front, back, chassis):
            clear(nut.translate((0, -d, 0)), obj, ("nut access", d))
            clear(bolt.translate((d, 0, 0)), obj, ("screw access", d))
            clear(driver.translate((d, 0, 0)), obj, ("driver access", d))
        cap_in = badge.translate((d, 0, 0))
        for obj in (front, bolt):
            clear(cap_in, obj, ("cap approach", d))
    assert (nut.translate((0.5, 0, 0)) ^ back).volume() > 5
    assert (nut.translate((-2, 0, 0)) ^ back).volume() > 5
    thread = TRIGGER_SCREW - 2 * SHORT_SEAT - screw.NUT_H
    assert 0.2 < thread < grip.BLIND_DEPTH - SHORT_SEAT - screw.NUT_H - 0.2
    assert FACE_DEPTH - grip.BLIND_DEPTH >= 1.2
    print(
        f"Single-screw trigger · {2 * grip.KEEPER_HALF:.1f} mm keeper, "
        f"{thread:.3f} mm beyond the nut, {area:.2f} mm² of white rear inlay.",
        flush=True,
    )


if __name__ == "__main__":
    check()
