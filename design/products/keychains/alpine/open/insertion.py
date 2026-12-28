"""Check the assembly sequence and one centered split ring. Dimensions in mm."""

from itertools import combinations

import manifold3d as md
import numpy as np

from design.components.hardware import screw
from design.core.geometry import post, prism
from design.products.keychains.poppy_square import pivot

from .. import model
from ..compact.check import disjoint
from ..enclosed import spiral
from ..enclosed.insertion import axial_sweep
from . import mechanism as m

SIDES = (("R", 1), ("L", -1))
ENTRY = 1.0  # Center each relaxed lug between the sides of its slot.
HOLD = 1.0  # Carry the posts past the released stops during insertion.


def check_install():
    """Load the nuts and wind the inner lobes before installing either drive post."""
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
    insert("Frame", m.frame(), axial_sweep(m.frame(), 1))

    fixed = set(stack)
    lug_gaps = []
    for side, sign in SIDES:
        spring = m.moving(sign, -spiral.PRELOAD)[2]
        insert("Spring " + side, spring, axial_sweep(spring, sign))
    for side, sign in SIDES:
        inner = m.moving(sign, -spiral.PRELOAD)[0].rotate((0, 0, sign * ENTRY))
        spring = stack["Spring " + side]
        path = axial_sweep(inner, sign)
        # Exclude the lobe face to measure the lateral fit inside the fork.
        wall = path.trim_by_plane((0, 0, -sign), -m.SPRING_Z - spiral.DEPTH)
        lug_gaps.append(wall.min_gap(spring, 1))
        assert path.min_gap(spring, 1) > 0.16, ("fork entry", side)
        insert("Inner " + side, inner, path)
    assert min(lug_gaps) > 0.18
    print(f"Lateral clearance at lug entry {min(lug_gaps):.3f} mm")

    # Take up the assembly clearance, then twist both inner lobes inwards.
    for angle in np.arange(-spiral.PRELOAD - ENTRY, HOLD + 0.01, 0.5):
        for side, sign in SIDES:
            inner, _, spring = m.moving(sign, max(angle, -spiral.PRELOAD))
            if angle < -spiral.PRELOAD:
                inner = inner.rotate((0, 0, sign * (-spiral.PRELOAD - angle)))
            stack["Inner " + side] = inner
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
                path = post(screw.THREAD, 20 - m.TIP, m.TIP)
                path += post(screw.HEAD_DIAMETER, 20 - m.HEAD, m.HEAD)
                path = path.scale((1, 1, sign))
            else:
                path = axial_sweep(part, sign)
            if kind == "Outer":
                other = "L" if side == "R" else "R"
                assert path.min_gap(held["Frame"], 1) > 0.25
                assert path.min_gap(held["Inner " + other], 1) > 0.17
            insert(name, part, path)
    assert stack.keys() == held.keys()
    print(
        f"Nut entry, frame and spring seating, winding and axial assembly at {HOLD:g}° passed."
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


def check_retention():
    """Bound axial motion with seated sleeves, parallel lobes and flat springs."""
    installed = m.assembly()
    # Read the inside face of the flange outside the cylindrical barrel.
    sleeve = installed["Sleeve R"]
    flange = sleeve.trim_by_plane((1, 0, 0), pivot.D / 2 + 0.1).bounding_box()[2]
    inner_limit = flange - 2 * m.FAN
    outer_limit = flange - m.FAN
    slack = 2 * (inner_limit - spiral.DEPTH - m.FRAME_Z)
    assert 0 < slack < spiral.DEPTH
    assert installed["Screw R"].min_gap(installed["Screw L"], 2) > 0.8

    # This annulus stays inside the spring hub for every angle. The frame
    # and both inner lobe faces must block it from sliding straight through.
    hub = post(14.2, spiral.DEPTH, 0, 12.6)
    assert abs((hub - prism(spiral.hub(), spiral.DEPTH)).volume()) < 1e-6
    frame_contact = hub.translate((0, 0, m.FRAME_Z - 0.05))
    assert (frame_contact ^ m.frame()).volume() > 0.1
    hub_overlap = m.core().bounding_box()[5] - (inner_limit - spiral.DEPTH)
    assert hub_overlap > 2.5
    face_contact = hub.translate((0, 0, m.INNER - spiral.DEPTH + 0.05))
    peg_overlap = m.PEG_LENGTH - (outer_limit - m.OUTER) - (inner_limit - m.INNER)
    assert peg_overlap > 0.8
    # A spring hub always lies between the frame and the front inner lobe.
    # At the outer grip the stack includes the inner lobe thickness too.
    inner_gap = m.pad_back(True) + spiral.DEPTH - m.INNER
    outer_gap = m.pad_back(False) + spiral.DEPTH + m.FAN - m.OUTER
    assert min(inner_gap, outer_gap) > 0.19

    # Move the lug as far from its own lobe as the full stack allows.
    # Turn it 1 degree into the loaded prong to measure the axial length
    # of the bearing surface, independent of the common lobe rotation.
    lug_z = m.INNER - slack - spiral.DEPTH
    lug = prism(spiral.lug(), spiral.DEPTH, lug_z).rotate((0, 0, 1))
    engagement = m.INNER - m.FORK_Z - slack
    assert engagement > 1.5
    for front in (True, False):
        inner = m.lobe(True, front)
        assert (face_contact ^ inner).volume() > 0.1
        bearing = lug ^ inner
        bounds = bearing.bounding_box()
        assert bearing.volume() > 0.05
        assert abs(bounds[5] - bounds[2] - engagement) < 1e-5
    print(
        f"Max axial play {slack:.3f} mm, minimum fork contact {engagement:.3f} mm, "
        f"hub overlap {hub_overlap:.3f} mm, peg overlap {peg_overlap:.3f} mm, "
        f"minimum grip clearance above eye {min(inner_gap, outer_gap):.3f} mm."
    )


def check():
    check_install()
    check_retention()
    check_ring()


if __name__ == "__main__":
    check()
