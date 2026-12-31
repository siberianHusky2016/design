"""Check the moving pivot, contact sequence, spring seats and miniature."""

from itertools import combinations

import numpy as np
import shapely

from design.core.geometry import mesh_of

from . import clip, spring
from . import model as m


def turn(solid, pivot, angle):
    return solid.translate((*-pivot, 0)).rotate((0, 0, angle)).translate((*pivot, 0))


def clear(a, b, names):
    u, v = a.bounding_box(), b.bounding_box()
    if any(u[d + 3] <= v[d] or v[d + 3] <= u[d] for d in range(3)):
        return
    volume = (a ^ b).volume()
    assert volume < 1e-5, (names, volume)


def pin_path():
    """Test the full set of independent poses, including the contact boundary."""
    frame = m.frame_plan()
    handles = np.linspace(0, m.UNFOLD, 697)
    limits = np.array([m.cam_limit(b) for b in handles])
    assert np.all(np.diff(limits) <= 0)
    assert 13 < limits[-1] < 14 and limits[0] == m.THROW
    # Grid from unloaded to first contact or the cam stop, at each handle angle.
    x, y = m.LUG - m.H
    angles = np.radians(handles)
    px = m.H[0] - m.C[0] + x * np.cos(angles) - y * np.sin(angles)
    py = m.H[1] - m.C[1] + x * np.sin(angles) + y * np.cos(angles)
    a = -np.radians(limits) * np.linspace(0, 1, 81)[:, None]
    positions = shapely.points(
        m.C[0] + px * np.cos(a) - py * np.sin(a),
        m.C[1] + px * np.sin(a) + py * np.cos(a),
    )
    gap = shapely.distance(positions, frame) - m.LUG_R
    assert gap.min() > -1e-6, (gap.min(), np.unravel_index(gap.argmin(), gap.shape))
    # The cam stops at the circular shoulder, not an unrelated cutout edge.
    contact = limits < m.THROW
    assert np.all(gap[-1, contact] < 0.004)
    assert np.allclose(
        shapely.distance(positions[-1, contact], shapely.Point(m.SHOULDER)),
        m.SHOULDER_R + m.LUG_R,
        atol=1e-7,
    )
    assert gap[0].min() > 0.25
    print(
        f"{positions.size:,} pin positions. First contact by {handles[contact][0]:.2f}°, "
        f"direct drive from {limits[-1]:.2f}° cam deflection."
    )


def stroke():
    items = [*m.kit(), *m.hardware()]
    bounds = np.array([mesh_of(p.body).bounds for p in items])
    np.testing.assert_allclose(
        bounds[:, 1].max(axis=0) - bounds[:, 0].min(axis=0), [60, 103, 44], atol=0.01
    )
    for p, q in combinations(items, 2):
        clear(p.body, q.body, (p.name, q.name))
    fixed = [p for p in items if p.group == "fixed"]
    carried = [p for p in items if p.group == "rotor"]
    chassis, grip, _, carrier, _, cam, _, cover, _ = m.kit()
    # Cover motion is independent of the cam and grip throughout their strokes.
    assert cover.body.bounding_box()[2] > max(
        p.body.bounding_box()[5]
        for p in items
        if p.group in ("rotor", "handle", "spring")
    )
    for f in np.linspace(0, 1, 101):
        a = m.THROW * f
        moving_cover = turn(cover.body, m.P, -m.SWING * f)
        for p in fixed:
            clear(moving_cover, p.body, ("cover", p.name, f))
        for p in carried:
            body = turn(p.body, m.C, -a)
            for q in fixed:
                clear(body, q.body, (p.name, q.name, a))
        loop = m.band.ring(0, a).translate((*m.C, m.RING_Z - m.band.Z))
        for body in [chassis.body, turn(cam.body, m.C, -a)]:
            clear(body, loop, ("O-ring", a))
    # In the cam's frame only the spring and lever move. The only point of
    # the grip that reaches the stationary frame is the heel pin.
    for b in np.linspace(0, m.UNFOLD, 59):
        arm = turn(grip.body, m.H, b)
        spiral = spring.solid(float(b)).translate((*m.H, m.SPRING_Z))
        clear(arm, spiral, ("handle", "spring", b))
        for p in carried:
            clear(arm, p.body, ("handle", p.name, b))
            clear(spiral, p.body, ("spring", p.name, b))
        for a in (0, m.cam_limit(b) / 2, m.cam_limit(b)):
            posed = turn(arm, m.C, -a)
            for p in fixed:
                clear(posed, p.body, ("handle", p.name, a, b))
    # Positive stops must reject deliberate overshoot, in both directions.
    for body, center, travel, stop in [
        (grip.body, m.H, m.UNFOLD, carrier.body),
        (cam.body, m.C, -m.THROW, chassis.body),
        (cover.body, m.P, -m.SWING, chassis.body),
    ]:
        for a in [-0.5 * np.sign(travel), travel + 0.5 * np.sign(travel)]:
            assert (turn(body, center, a) ^ stop).volume() > 0.001, (center, a)
    for b in (140, 155, 170, 174):
        arm = turn(grip.body, m.H, b)
        assert (turn(arm, m.C, -m.cam_limit(b) - 0.5) ^ chassis.body).volume() > 0.001
    strain = [m.band.pose(0, a).strain for a in np.linspace(0, m.THROW, 101)]
    assert np.all(np.diff(strain) > 0)
    print(
        f"101 cam and cover positions, 59 handle positions. O-ring elongation {strain[0]:.2%} to {strain[-1]:.2%}."
    )
    # Fit 06 before installing the rear handle group. The short peg displaces
    # tool 10 by 2 mm while the loop transfers onto the peg.
    tool = m.guide_pin().body
    for z in np.linspace(0, 2, 11):
        pin = tool.translate((0, 0, -z))
        for body in (chassis.body, cam.body.translate((0, 0, 2 - z))):
            clear(pin, body, ("pin", z))
    print("All six end stops, shoulder contact and fitting pin passed.")


def cam_text():
    """The oval and all six glyphs clear the window at the cam rest stop."""
    from .markings import pretzl, pretzl_word

    # Require a continuous letter chain even before the border is joined.
    # The counters of P and R and the triangular opening between Z and L
    # must stay open. The frame leaves four more spaces around the word.
    word = pretzl_word()
    assert word.geom_type == "Polygon" and len(word.interiors) == 3
    # A nozzle-width stroke must still be able to follow the entire chain.
    strokes = shapely.affinity.scale(word, 10.8 / 138, 5.28 / 58, origin=(0, 0))
    assert strokes.buffer(-0.20).geom_type == "Polygon"
    art = pretzl()
    assert art.geom_type == "Polygon" and len(art.interiors) == 7
    assert min(shapely.Polygon(h).area for h in art.interiors) > 0.49
    margin = m.KIDNEY.boundary.distance(art)
    assert m.KIDNEY.contains(art) and margin > 0.55 and art.distance(m.LIP) > 0.45
    cam = m.kit()[5].body
    fill = m.cam_letters().body
    assert len(fill.decompose()) == 1
    assert np.isclose(fill.volume(), art.area * 0.60, rtol=0.001)
    clear(cam, fill, "cam recesses")
    fused = mesh_of(cam + fill)
    np.testing.assert_allclose(fused.bounds, mesh_of(cam).bounds, atol=1e-5)
    # Confirm that the bed-facing text has no overlap with the cover lip,
    # including at the opening's edge in the default desk camera view.
    for z in (29.2, 32.8):
        dz = z - 25.4
        offset = shapely.affinity.translate(
            art,
            dz * np.tan(np.deg2rad(5)),
            -dz * np.tan(np.deg2rad(3)) / np.cos(np.deg2rad(5)),
        )
        assert m.KIDNEY.contains(offset) and m.KIDNEY.boundary.distance(offset) > 0.40
    print(f"PRETZL on part 06, {margin:.2f} mm minimum front-view margin.")


def miniature():
    parts = m.miniature()
    solid = m.md.Manifold.batch_boolean([p.body for p in parts], m.md.OpType.Add)
    geo = mesh_of(solid)
    np.testing.assert_allclose(geo.extents, [25.8, 44.29, 9.8], atol=0.01)
    clearance = solid.min_gap(m.split_ring(), 3.0)
    assert clearance > 1.0, clearance
    print(f"One fused keychain, {clearance:.2f} mm centered split ring clearance.")


if __name__ == "__main__":
    miniature()
    cam_text()
    clip.check()
    spring.check()
    pin_path()
    stroke()
