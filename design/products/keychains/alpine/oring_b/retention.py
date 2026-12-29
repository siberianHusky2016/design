"""Axial retention of Alpine O-ring B with parallel parts and seated sleeves.

The centered split ring follows the eye during axial play. Ring tilt, print
variation and out-of-plane ring distortion are outside this check.
"""

from itertools import product

import numpy as np
from shapely import LinearRing, LineString, Polygon

from design.core.geometry import post, prism
from design.products.toytem.parts.geometry import rot
from design.products.toytem.parts.spring import sector

from .. import model
from ..enclosed.insertion import axial_sweep
from ..single.retention import bearing_height
from . import band
from . import mechanism as m


def stack_limits():
    """Return the total end play and the translation limits of each part."""
    parts = m.assembly()
    rear, front = m.FLANGE - m.HALF, m.HALF - m.FLANGE
    stack = [
        ("Outer L", m.OUTER_L, m.FAN),
        ("Frame", m.FRAME_Z, m.FAN),
        ("Inner L", m.INNER_L, m.FAN),
        ("Thrust lands", None, 2 * m.LAND_H),
        ("Inner R", m.INNER_R, m.FAN),
        ("Outer R", m.OUTER_R, m.FAN),
    ]
    play = front - rear - sum(thickness for _, _, thickness in stack)
    assert 0 < play < m.FAN
    # Full annuli guarantee that the members cannot pass one another at
    # any rotation. Both outer lobes also bear on their sleeve flanges.
    limits = {}
    for name, z, thickness in stack:
        if z is None:
            rear += thickness
            continue
        annulus = post(14.7, thickness, z, 14.36)
        assert abs((annulus - parts[name]).volume()) < 1e-6, name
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


def check_lands():
    # A common sector remains under both bearing faces throughout their
    # relative motion. It sets the minimum distance between inner lobes.
    track = sector(7.45, 8.70, 203, 337)
    assert 337 - 203 - 2 * m.LIMIT > 75
    for front, z in [(True, m.INNER_R - m.LAND_H), (False, m.INNER_L + m.FAN)]:
        land = prism(track, m.LAND_H, z)
        assert abs((land - m.lobe(True, front)).volume()) < 1e-6


def check_pegs(play, limits):
    # The two peg angles add in a lobe's own frame. A symmetric pose
    # rotated back into that frame covers each independent grip pair.
    poses = [band.pose(total / 2, total / 2) for total in range(2 * m.LIMIT + 1)]
    radii = [p.radius for p in poses]
    for front, name in [(True, "Inner R"), (False, "Inner L")]:
        sign = 1 if front else -1
        # Read the tip radius and peg axis directly from the CAD.
        body = m.lobe(True, front).trim_by_plane((0, 1, 0), 3)
        z_tip = body.bounding_box()[2 if front else 5]
        tip = body.slice(z_tip + (0.05 if front else -0.05))
        x0, y0, x1, y1 = tip.bounds()
        center = np.array([(x0 + x1) / 2, (y0 + y1) / 2])
        tip_radius = (x1 - x0) / 2
        np.testing.assert_allclose(center, band.peg(sign, 0), atol=1e-6)
        assert abs(tip_radius - m.LIP_R) < 1e-6
        height = m.INNER_R - z_tip if front else z_tip - m.INNER_L - m.FAN
        mouth = 2 * m.LAND_H + play - height
        assert 0 <= round(2 * m.LAND_H - height, 6)
        assert mouth < 2 * min(radii)
        # Shift the flare toward the cord until the outer lobe reaches
        # its flange. Test the actual flare and the thrust land separately.
        z = m.INNER_R if front else m.INNER_L + m.FAN
        flare = body.trim_by_plane((0, 0, -sign), 2.2 - sign * z)
        flare = flare.translate((0, 0, limits[name][int(front)]))
        flare_gap = min(
            m.shared(i / 2, i / 2).rotate((0, 0, sign * i / 2)).min_gap(flare, 1)
            for i in range(len(poses))
        )
        assert flare_gap > 0.10
        for i, pose in enumerate(poses):
            loop = LinearRing(pose.points @ rot(sign * i / 2).T)
            assert loop.distance(m.rail()) - pose.radius > 1.0
        # In the opposite lobe's coordinates the peg sweeps the sum of
        # the grip rotations. Verify its whole end stays over solid material.
        angles = np.linspace(0, 2 * m.LIMIT, 225)
        line = LineString([rot(-sign * a) @ center for a in angles])
        z = m.INNER_L + m.FAN - 0.05 if front else m.INNER_R + 0.05
        face = Polygon()
        for contour in m.lobe(True, not front).slice(z).to_polygons():
            face ^= Polygon(contour)
        edge = line.distance(face.boundary) - tip_radius
        assert face.covers(line) and edge > 0.01, (name, edge)
        print(
            f"{name} peg, minimum landing margin {edge:.3f} mm, maximum tip gap {mouth:.3f} mm, flare clearance {flare_gap:.3f} mm."
        )
    print(f"Installed cord diameter {2 * min(radii):.3f} to {2 * max(radii):.3f} mm.")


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
    # The rubber loop stays near the axle, beyond the split ring.
    assert ring.bounding_box()[4] + band.ARM + band.PEG_R + band.CORD < -3
    nominal, swept = 3.0, 3.0
    eyes = {}
    for sign, angle in product((1, -1), range(m.LIMIT + 1)):
        inner, outer = m.moving(sign, angle)
        nominal = min(nominal, inner.min_gap(ring, 3), outer.min_gap(ring, 3))
        # Collapse the stack between the eye and each grip. Sweep the grip
        # away from the eye, including every possible relative axial offset.
        z = m.INNER_R if sign > 0 else m.OUTER_R
        gap = 2 * m.LAND_H + (1 if sign > 0 else 2) * m.FAN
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


def groove_fit(limits):
    """Check the revised sleeve wall and the shortest rear bearing contact."""
    sleeve = m.sleeve(False)
    # The pilot bore overlaps the last 0.30 mm of the groove floor.
    cross = sleeve.slice(band.Z + 0.30)
    rims = sorted(max(np.linalg.norm(ring, axis=1)) for ring in cross.to_polygons())
    np.testing.assert_allclose(rims, [3.50, band.AXLE_R], atol=1e-6)
    # At maximum forward float only the straight part of the axle counts.
    back = m.INNER_L + limits["Inner L"][1]
    end = band.Z - band.CORD / 2 - (m.D / 2 - band.AXLE_R)
    contact = min(end - back, m.FAN)
    assert contact >= 1.0 - 1e-6 and rims[1] - rims[0] > 1.09
    wall = post(m.D - 0.01, contact, back, m.D - 0.25)
    assert abs((wall - sleeve).volume()) < 1e-6
    print(
        f"Groove wall {rims[1] - rims[0]:.3f} mm, minimum rear bearing contact {contact:.3f} mm."
    )


def check():
    play, limits = stack_limits()
    groove_fit(limits)
    print(f"Total axial play {play:.3f} mm.")
    check_lands()
    check_pegs(play, limits)
    check_posts(limits)
    check_ring()


if __name__ == "__main__":
    check()
