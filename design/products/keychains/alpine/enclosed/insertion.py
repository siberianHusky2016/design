"""Check the assembly sequence and one centered split ring. Dimensions in mm."""

from itertools import combinations, pairwise

import manifold3d as md
import numpy as np

from design.components.hardware import screw
from design.core.geometry import post
from design.products.keychains.poppy_square import pivot

from .. import model
from ..compact.check import disjoint
from . import mechanism as m
from . import spiral

SIDES = (("R", 1), ("L", -1))
ENTRY = 1.0  # Center each relaxed lug between the sides of its slot.
HOLD = 1.0  # Carry the posts past the released stops during insertion.


def axial_sweep(part, sign):
    """Extend each constant-section layer toward its assembly side.

    The printed components have vertical walls. Check the swept volume
    contains the whole original part before using it for collision tests.
    """
    part = part.scale((1, 1, sign))
    levels = np.unique(part.to_mesh64().vert_properties[:, 2].round(8))
    layers = []
    for lo, hi in pairwise(levels):
        section = part.slice((lo + hi) / 2)
        layers.append(section.extrude(20 - lo).translate((0, 0, lo)))
    path = md.Manifold.batch_boolean(layers, md.OpType.Add)
    assert path.status() == md.Error.NoError
    assert abs((part - path).volume()) < 1e-5
    return path.scale((1, 1, sign))


def check_install():
    """Load the nuts and wind the cups before installing either drive post."""
    held = m.assembly(HOLD, HOLD)
    stack = {"Core": m.core()}

    def insert(name, part, path):
        for other, body in stack.items():
            disjoint(path, body, ("insert", name, other))
        stack[name] = part

    for side, sign in SIDES:
        key = "Nut " + side
        nut = held[key]
        center = nut.translate((0, 0, -sign * (pivot.SLOT - screw.NUT_H) / 2))
        slide = md.Manifold.batch_hull([center, center.translate((0, 14, 0))])
        assert slide.min_gap(m.core(), 1) > 0.15
        seat = md.Manifold.batch_hull([center, nut])
        insert(key, nut, slide + seat)
    for side, sign in SIDES:
        plate = m.plate().scale((1, 1, sign))
        insert("Plate " + side, plate, axial_sweep(plate, sign))

    fixed = set(stack)
    lug_gaps = []
    for side, sign in SIDES:
        spring = m.moving(sign, -spiral.PRELOAD)[2]
        insert("Spring " + side, spring, axial_sweep(spring, sign))
    for side, sign in SIDES:
        cup = m.moving(sign, -spiral.PRELOAD)[0].rotate((0, 0, sign * ENTRY))
        spring = stack["Spring " + side]
        path = axial_sweep(cup, sign)
        # Exclude the floor to measure the lateral fit at the drive lug.
        wall = path.trim_by_plane((0, 0, -sign), -m.SPRING_Z - spiral.DEPTH)
        lug_gaps.append(wall.min_gap(spring, 1))
        assert path.min_gap(spring, 1) > 0.16, ("cup entry", side)
        insert("Inner " + side, cup, path)
    assert min(lug_gaps) > 0.18
    print(f"Lateral clearance at lug entry {min(lug_gaps):.3f} mm")

    # Take up the assembly clearance, then twist both cups inwards.
    for angle in np.arange(-spiral.PRELOAD - ENTRY, HOLD + 0.01, 0.5):
        for side, sign in SIDES:
            cup, _, spring = m.moving(sign, max(angle, -spiral.PRELOAD))
            if angle < -spiral.PRELOAD:
                cup = cup.rotate((0, 0, sign * (-spiral.PRELOAD - angle)))
            stack["Inner " + side] = cup
            stack["Spring " + side] = spring
        for (name, part), (other, body) in combinations(stack.items(), 2):
            if name not in fixed or other not in fixed:
                disjoint(part, body, ("wind", angle, name, other))

    for kind in ("Outer", "Sleeve", "Screw"):
        for side, sign in SIDES:
            name = f"{kind} {side}"
            part = held[name]
            if kind == "Screw":
                # An envelope includes every rotation of the screw head.
                path = post(screw.THREAD, 20 - pivot.TIP, pivot.TIP)
                path += post(screw.HEAD_DIAMETER, 20 - pivot.HEAD, pivot.HEAD)
                path = path.scale((1, 1, sign))
            else:
                path = axial_sweep(part, sign)
            if kind == "Outer":
                other = "L" if side == "R" else "R"
                assert path.min_gap(held["Frame"], 1) > 0.25
                assert path.min_gap(held["Inner " + other], 1) > 0.17
            insert(name, part, path)
    assert len(stack) == len(held) + 1  # The frame has two separate plates.
    print(
        f"Nut entry, plate and spring seating, winding and axial assembly at {HOLD:g}° passed."
    )


def check_ring():
    """The upper wire crosses the eye at Z=0. Ring tilt and threading are excluded."""
    ring = (
        model.solid(model.ring())
        .rotate((0, 90, 0))
        .translate((0, m.EYE_Y - model.MAJOR - model.RING_CENTER, 0))
    )
    fixed = min(body.min_gap(ring, 3) for body in m.fixed().values())
    moving = min(
        body.min_gap(ring, 3)
        for _, sign in SIDES
        for angle in range(m.LIMIT + 1)
        for body in m.moving(sign, angle)
    )
    assert fixed > 0.5 and moving > 0.5
    print(
        f"Centered 20 mm ring clearance, fixed {fixed:.3f} mm, moving {moving:.3f} mm."
    )


def check():
    check_install()
    check_ring()


if __name__ == "__main__":
    check()
