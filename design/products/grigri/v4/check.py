"""Regression checks on the printed solids, fasteners and installation paths."""

from dataclasses import replace
from itertools import combinations

import numpy as np
import shapely

from design.components.hardware import screw
from design.core.geometry import mesh_of

from .. import clip
from .. import model as m
from ..check import clear, turn
from . import coupon, large_logo
from .model import (
    BORE,
    CAM_BAND,
    CAM_DECK,
    HANDLE_BAND,
    HANDLE_DECK,
    LUG,
    NUT_AF,
    PEG,
    SEATS,
    UNFOLD,
    cam_limit,
    hardware,
    kit,
)
from .stopper import CAM_ENTRY, HANDLE_ENTRY, HEAD, HEIGHT, LIP


def elastic(band):
    steps = np.linspace(0, band.travel, 401)
    radii, strain = np.array([band.section(a) for a in steps]).T
    assert np.all(np.diff(strain) > 0) and 0.15 < strain[0] < strain[-1] < 0.40
    assert 0.4 < radii.min() < radii.max() < 0.5
    gap = min(np.linalg.norm(band.fixed - band.moving(a)) for a in steps) - PEG
    head_gap = gap - 2 * LIP
    assert head_gap > 0.55
    assert LIP > radii.max()
    print(
        f"{band.travel:g}° loop, {strain[0]:.1%} to {strain[-1]:.1%} extension, "
        f"{gap:.2f} mm neck gap and {head_gap:.2f} mm between lips."
    )


def shoulder():
    steps = np.linspace(0, UNFOLD, 481)
    limits = np.array([cam_limit(b) for b in steps])
    assert np.all(np.diff(limits) <= 0) and 13 < limits[-1] < 14
    # The old cutout contains the new stroke. Only the restored round
    # shoulder should touch. Check the actual CAD below as well.
    x, y = LUG - m.H
    c, s = np.cos(np.radians(steps)), np.sin(np.radians(steps))
    px = m.H[0] - m.C[0] + x * c - y * s
    py = m.H[1] - m.C[1] + y * c + x * s
    a = -np.radians(limits) * np.linspace(0, 1, 81)[:, None]
    positions = shapely.points(
        m.C[0] + px * np.cos(a) - py * np.sin(a),
        m.C[1] + py * np.cos(a) + px * np.sin(a),
    )
    gap = shapely.distance(positions, m.frame_plan()) - m.LUG_R
    assert gap.min() > -1e-6
    contact = limits < m.THROW
    assert gap[-1, contact].max() < 0.004
    print(
        f"{positions.size:,} heel positions, first contact by {steps[contact][0]:.2f}°, "
        f"direct drive from {limits[-1]:.2f}°."
    )


def motion(items):
    base, handle, _, carrier, _, cam, _, lid = items[:8]
    fixed = [p for p in items if p.group == "fixed"]
    rotor = [p for p in items if p.group == "rotor"]
    assert lid.body.bounding_box()[2] > max(p.body.bounding_box()[5] for p in rotor)
    for f in np.linspace(0, 1, 101):
        a = f * m.THROW
        swung = turn(lid.body, m.P, -f * m.SWING)
        rubber = CAM_BAND.solid(a)
        for p in fixed:
            clear(swung, p.body, ("cover", p.name, f))
            clear(rubber, p.body, ("cam band", p.name, a))
        for p in rotor:
            body = turn(p.body, m.C, -a)
            clear(rubber, body, ("cam band", p.name, a))
            for q in fixed:
                clear(body, q.body, (p.name, q.name, a))
    for b in np.linspace(0, UNFOLD, 121):
        arm = turn(handle.body, m.H, b)
        rubber = HANDLE_BAND.solid(b)
        clear(arm, rubber, ("grip", b))
        for p in rotor:
            clear(arm, p.body, ("handle", p.name, b))
            clear(rubber, p.body, ("handle band", p.name, b))
        for a in (0, cam_limit(b) / 2, cam_limit(b)):
            placed = turn(arm, m.C, -a)
            for p in fixed:
                clear(placed, p.body, ("grip", p.name, a, b))
                clear(turn(rubber, m.C, -a), p.body, ("handle band", p.name, a, b))
    for part, center, extent, stop in [
        (handle, m.H, UNFOLD, carrier),
        (cam, m.C, -m.THROW, base),
        (lid, m.P, -m.SWING, base),
    ]:
        for a in [-0.5 * np.sign(extent), extent + 0.5 * np.sign(extent)]:
            assert (turn(part.body, center, a) ^ stop.body).volume() > 0.001
    for b in (82, 91, 105, 120):
        grip = turn(handle.body, m.H, b)
        assert (turn(grip, m.C, -cam_limit(b) - 0.5) ^ base.body).volume() > 0.001
    print(
        "101 cover and cam positions, 121 handle positions, both ends of all three stops passed."
    )


def installation(parts):
    # Each subassembly approaches axially. Sweep the posts, pilots, housing
    # and loops through their mating parts, independent of fastener torque.
    one, two, three, four, five, six, seven, eight, nine, rear, saddle = parts
    cam_loop = m.Part("Cam loop", CAM_BAND.solid(0), "")
    handle_loop = m.Part("Handle loop", HANDLE_BAND.solid(0), "")
    insert_cam = replace(six, body=turn(six.body, m.C, -CAM_ENTRY))
    insert_grip = replace(two, body=turn(two.body, m.H, HANDLE_ENTRY))
    for moving, stationary, direction in [
        ([five], [one], 1),
        ([insert_cam], [one, five], 1),
        ([seven], [six, five], 1),
        ([rear], [one, five, six, cam_loop], -1),
        ([three], [two], -1),
        ([four], [insert_grip, three], 1),
        ([two, three, four, handle_loop], [one, rear, six, cam_loop], -1),
        ([saddle], [one, six], 1),
        ([eight, nine], [one, saddle, seven, six], 1),
    ]:
        for z in np.linspace(0, 21, 43):
            for p in moving:
                body = p.body.translate((0, 0, z * direction))
                for q in stationary:
                    clear(body, q.body, ("install", p.name, q.name, z))
    print("Nine axial installation paths clear in 0.5 mm steps.")


def retention(parts):
    """Geometric catch only. A deformed or twisted elastic can still come off."""
    paddles = coupon.parts()
    coupon._check(paddles)
    _, b, c, _ = paddles.values()
    for name, band, base, fixed, moving, entry, deck in (
        (
            "Cam",
            CAM_BAND,
            parts[0].body,
            parts[4].body,
            parts[5].body,
            CAM_ENTRY,
            CAM_DECK,
        ),
        (
            "Handle",
            HANDLE_BAND,
            parts[3].body,
            parts[3].body,
            parts[1].body,
            HANDLE_ENTRY,
            HANDLE_DECK,
        ),
        ("Test", coupon.BAND, c, c, b, HANDLE_ENTRY, coupon.DECK),
    ):
        pos = band.moving(entry)
        # Pass a cylinder larger than the actual head through the whole plate.
        z0, z1 = base.bounding_box()[2], base.bounding_box()[5]
        probe = m.cylinder(pos, 2 * (HEAD + 0.30), z0 - 1, z1 + 1)
        clear(probe, base, (name, "entry gauge"))
        if name == "Cam":
            clear(probe, fixed, (name, "anchor gauge"))
        side = band.sign
        # Check the real post at its entry station and through rotation to rest.
        inserted = turn(moving, band.center, side * entry)
        for height in np.linspace(0, 10, 51):
            obj = inserted.translate((0, 0, -side * height))
            clear(obj, base, (name, "insert", height))
            if fixed is not base:
                clear(obj, fixed, (name, "insert", height))
        for k in np.linspace(0, entry, 31):
            clear(
                turn(moving, band.center, side * k), base, (name, "return to rest", k)
            )
        # A pure axial lift of the unchanged loop must hit each
        # individual head. Test both posts through the entire working stroke.
        for angle in np.linspace(0, band.travel, 13):
            loop = band.solid(angle)
            arm = turn(moving, band.center, side * angle)
            lift = deck + side * (HEIGHT - 0.25) - band.z
            lifted = loop.translate((0, 0, lift))
            for center, body in ((band.fixed, fixed), (band.moving(angle), arm)):
                clear(loop, body, (name, "seated", angle))
                rim = m.cylinder(
                    center,
                    2 * HEAD + 0.01,
                    *sorted([deck + side * 1.7, deck + side * HEIGHT]),
                )
                overlap = (lifted ^ (rim ^ body)).volume()
                assert overlap > 0.2, (name, center, angle, overlap)
        print(
            f"{name} · {entry:g}° entry clear. Both lips obstruct straight lift in 13 poses."
        )


def check():
    parts = kit()
    items = [*parts, large_logo.letters(), *hardware()]
    bounds = np.array([mesh_of(p.body).bounds for p in items])
    np.testing.assert_allclose(
        bounds[:, 1].max(0) - bounds[:, 0].min(0), [60, 103, 44], atol=0.01
    )
    for p, q in combinations(items, 2):
        clear(p.body, q.body, (p.name, q.name))
    for name, _, seat, bearing, side in SEATS:
        stack = side * (seat - bearing)
        assert np.isclose(stack, 21.6)
        assert screw.INCH - stack - screw.NUT_H > 25.4 / 32
        assert BORE > screw.THREAD + 0.5 and NUT_AF > screw.NUT_AF + 0.4
        print(
            f"{name} · {stack:.1f} mm grip, {screw.INCH - stack - screw.NUT_H:.2f} mm past nominal nut."
        )
    large_logo.check()
    clip.check(parts, hardware(), unfold=UNFOLD, cam_limit=cam_limit)
    elastic(CAM_BAND)
    elastic(HANDLE_BAND)
    shoulder()
    installation(parts)
    retention(parts)
    motion(items)


if __name__ == "__main__":
    check()
