"""Axial retention of Alpine Single with parallel parts and seated sleeves.

The centered split ring follows the eye during axial play. Ring tilt, print
variation and out-of-plane spring buckling are outside this check.
"""

from itertools import product

import numpy as np

from design.core.geometry import post, prism

from .. import model
from ..enclosed.insertion import axial_sweep
from . import mechanism as m
from . import spiral


def stack_limits():
    """Return the total end play and the translation limits of each part."""
    parts = m.assembly()
    rear, front = m.FLANGE - m.HALF, m.HALF - m.FLANGE
    stack = [
        ("Outer L", m.OUTER_L, m.FAN),
        ("Frame", m.FRAME_Z, m.FAN),
        ("Inner L", m.INNER_L, m.FAN),
        ("Spring", m.SPRING_Z, spiral.DEPTH),
        ("Inner R", m.INNER_R, m.FAN),
        ("Outer R", m.OUTER_R, m.FAN),
    ]
    play = front - rear - sum(thickness for _, _, thickness in stack)
    assert 0 < play < m.FAN
    # Full annuli guarantee that the members cannot pass one another at
    # any rotation. Both outer lobes also bear on their sleeve flanges.
    limits = {}
    for name, z, thickness in stack:
        band = post(14.7, thickness, z, 14.36)
        assert abs((band - parts[name]).volume()) < 1e-6, name
        limits[name] = (rear - z, rear + play - z)
        assert limits[name][0] < 0 < limits[name][1]
        rear += thickness
    for name, z in (
        ("Outer L", m.OUTER_L),
        ("Outer R", m.OUTER_R),
        ("Sleeve L", -m.HALF),
        ("Sleeve R", front),
    ):
        h = m.FLANGE if name.startswith("Sleeve") else m.FAN
        assert abs((post(14.2, h, z, 12.2) - parts[name]).volume()) < 1e-6
    return play, limits


def bearing_height(bearing):
    assert bearing.volume() > 0.01
    bounds = bearing.bounding_box()
    return bounds[5] - bounds[2]


def check_keys(play):
    # Accumulate all free play at each coupling in turn. Rotate a copy
    # one degree into the load face to measure its actual contact height.
    hub_z = m.INNER_L + m.FAN + play
    hub = prism(spiral.hub(), spiral.DEPTH, hub_z).rotate((0, 0, -1))
    dogs = (hub ^ m.lobe(True, False)).decompose()
    assert len(dogs) == 2
    lug_z = m.INNER_R - play - spiral.DEPTH
    lug = prism(spiral.lug(), spiral.DEPTH, lug_z).rotate((0, 0, 1))
    fork = lug ^ m.lobe(True, True)
    heights = [bearing_height(p) for p in (*dogs, fork)]
    assert min(heights) > 0.99
    np.testing.assert_allclose(heights, [m.DOG_H - play] * 2 + [m.FORK_H - play])
    print(
        f"Total axial play {play:.3f} mm, minimum key engagement {min(heights):.3f} mm."
    )


def check_posts(limits):
    for sign, outer, inner in [(1, "Outer L", "Inner R"), (-1, "Outer R", "Inner L")]:
        # Pull the pair away from each other, then turn the post slightly
        # into the wall of its drive hole. Its usual running gap is 0.2 mm.
        dz = limits[outer][int(sign < 0)]
        opposite = int(sign > 0)
        bore, post_body = m.moving(sign, 0)
        post_body = post_body.translate((0, 0, dz))
        bore = bore.translate((0, 0, limits[inner][opposite]))
        drive = bearing_height(post_body.rotate((0, 0, 1)) ^ bore)
        # At either stop a one-degree overtravel must encounter the frame
        # even if the post and the frame are at opposite axial limits.
        frame = m.frame().translate((0, 0, limits["Frame"][opposite]))
        stops = [
            bearing_height(post_body.rotate((0, 0, -sign * angle)) ^ frame)
            for angle in (-1, m.LIMIT + 1)
        ]
        assert min(drive, *stops) > 0.79
        print(
            f"{outer} post engagement in bore {drive:.3f} mm, "
            f"released and pressed stops {stops[0]:.3f} and {stops[1]:.3f} mm."
        )


def check_ring():
    ring = (
        model.solid(model.ring())
        .rotate((0, 90, 0))
        .translate(
            (0, m.EYE_Y - model.MAJOR - model.RING_CENTER, m.FRAME_Z + m.FAN / 2)
        )
    )
    fixed = min(p.min_gap(ring, 3) for p in m.fixed().values())
    # The spring is too near the axle to reach the ring for any grip pair.
    assert ring.bounding_box()[4] + spiral.TIP_R < -3
    nominal, swept = 3.0, 3.0
    eyes = {}
    for sign, angle in product((1, -1), range(m.LIMIT + 1)):
        inner, outer = m.moving(sign, angle)
        nominal = min(nominal, inner.min_gap(ring, 3), outer.min_gap(ring, 3))
        # Collapse the stack between the eye and each grip. Sweep the grip
        # away from the eye, including every possible relative axial offset.
        z = m.INNER_R if sign > 0 else m.OUTER_R
        gap = spiral.DEPTH + (1 if sign > 0 else 2) * m.FAN
        shift = m.FRAME_Z + m.FAN + gap - z
        body = inner if sign > 0 else outer
        grip = body.trim_by_plane((0, -1, 0), 18)
        path = axial_sweep(grip.translate((0, 0, shift)), 1)
        swept = min(swept, path.min_gap(ring, 3))
        eyes[sign] = min(eyes.get(sign, 3), path.min_gap(m.frame(), 3))
    assert min(fixed, swept, nominal, *eyes.values()) > 0.70
    print(
        f"Centered 20 mm ring clearance to frame {fixed:.3f} mm, moving parts "
        f"{nominal:.3f} mm, with grip end play {swept:.3f} mm."
    )
    print(f"Grip clearance above eye, right {eyes[1]:.3f} mm, left {eyes[-1]:.3f} mm.")


def check():
    play, limits = stack_limits()
    check_keys(play)
    check_posts(limits)
    check_ring()


if __name__ == "__main__":
    check()
