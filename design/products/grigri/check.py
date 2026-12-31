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


def stroke(kit=None, hardware=None):
    if kit is None:
        kit = m.kit()
    items = [*kit, *(m.hardware() if hardware is None else hardware)]
    bounds = np.array([mesh_of(p.body).bounds for p in items])
    np.testing.assert_allclose(
        bounds[:, 1].max(axis=0) - bounds[:, 0].min(axis=0), [60, 103, 44], atol=0.01
    )
    for p, q in combinations(items, 2):
        clear(p.body, q.body, (p.name, q.name))
    fixed = [p for p in items if p.group == "fixed"]
    carried = [p for p in items if p.group == "rotor"]
    chassis, grip, _, carrier, _, cam, _, cover, _ = kit[:9]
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


def cam_text(kit=None, window=m.KIDNEY, letters=None):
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
    margin = window.boundary.distance(art)
    assert window.contains(art) and margin > 0.55
    if kit is None:
        kit = m.kit()
    cam, cover = kit[5].body, kit[7].body
    fill = (m.cam_letters() if letters is None else letters).body
    assert len(fill.decompose()) == 1
    assert np.isclose(fill.volume(), art.area * 0.60, rtol=0.001)
    clear(cam, fill, "cam recesses")
    fused = mesh_of(cam + fill)
    np.testing.assert_allclose(fused.bounds, mesh_of(cam).bounds, atol=1e-5)
    # Project the actual inlay past the entire cover, including the rolled
    # rim. Check the front elevation and the default angled desk view.
    front = fill.bounding_box()[5]
    sight = m.slab(art, front, 45)
    assert cover.min_gap(sight, 1) > 0.45
    dx = np.tan(np.deg2rad(5))
    dy = -np.tan(np.deg2rad(3)) / np.cos(np.deg2rad(5))
    angled = sight.transform(
        [[1, 0, dx, -front * dx], [0, 1, dy, -front * dy], [0, 0, 1, 0]]
    )
    assert cover.min_gap(angled, 1) > 0.40
    print(f"PRETZL on part 06, {margin:.2f} mm minimum front-view margin.")


def miniature():
    """Test the complete print, its color boundaries and its engraved surfaces."""
    for projecting in (False, True):
        parts = m.miniature(projecting=projecting)
        for p, q in combinations(parts, 2):
            clear(p.body, q.body, (p.name, q.name))
        assert [len(p.body.decompose()) for p in parts] == [1, 4, 1]
        solid = m.md.Manifold.batch_boolean([p.body for p in parts], m.md.OpType.Add)
        geo = mesh_of(solid)
        expected = np.array([60, 103, 44]) * m.S
        if not projecting:
            expected[2] = 13.4
        np.testing.assert_allclose(geo.extents, expected, atol=0.005)
        clearance = solid.min_gap(m.split_ring(), 3.0)
        assert clearance > 1.0, clearance
        bottom, top = geo.bounds[:, 2]
        clear(
            solid, m.cylinder(m.E * m.S, 6.6, bottom - 1, top + 1), "centered eye gauge"
        )
        if projecting:
            raised_handle(solid, parts)
        engraving(solid, projecting)
        label = "Projecting" if projecting else "Compact"
        print(f"{label} grip, {clearance:.2f} mm centered split ring clearance.")


def engraving(solid, projecting):
    from . import markings, mini

    seat = mini.SCALE_SEAT if projecting else mini.SEAT
    plate = mini.SCALE_PLATE if projecting else mini.PLATE
    art = {k: m.small(v) for k, v in markings.artwork("mini").items()}
    letters = art["name"].geoms
    assert len(letters) == 6 and sum(len(p.interiors) for p in letters) == 2
    assert min(p.distance(q) for p, q in combinations(letters, 2)) > 0.37
    assert all(art["rope"].distance(art[k]) > 0.5 for k in ("name", "hand", "climber"))
    # Leave a printable perimeter at both ends of the word. The last fine
    # layer engages the radius at the outer edge of the thumb rest.
    bridge, slot = mini._bridge(seat, plate)
    assert slot.min_gap(m.slab(art["hand"], 7, 9), 1) > 0.5
    land_solid = bridge - slot
    for i in range(6):
        z = mini.BRIDGE - 0.55 + 0.1 * i
        (section,) = land_solid.slice(z).to_polygons()
        land = shapely.Polygon(section)
        assert land.contains(art["name"])
        assert land.exterior.distance(art["name"]) > (0.32 if i == 5 else 0.39)

    # Require both a recessed stroke and solid material directly under it.
    for label, drawing, top, depth in [
        ("hand", art["hand"], mini.FACE, 0.6),
        ("climber", art["climber"], mini.FACE, 0.6),
        ("GRIGRI", art["name"], mini.BRIDGE, 0.6),
        ("PRETZL", mini.badge(), seat, 0.4),
    ]:
        floor = top - depth
        clear(solid, m.slab(drawing, floor + 0.01, top + 0.01), label)
        assert (m.slab(drawing, floor - 0.2, floor - 0.01) - solid).volume() < 1e-5
    assert m.small(mini.WINDOW).contains(mini.badge())


def raised_handle(solid, parts):
    """Check the colored stack against the reference from the back of the grip."""
    from . import mini, rear

    # Sample through the exposed cam and plain cover, away from the artwork.
    # The scaled reference puts the two plate faces at 12.6 and 31.9 mm,
    # with the casting between 15.3 and 29.15 mm in the full-size frame.
    depth = rear.PROJECTION
    np.testing.assert_allclose(
        [depth, depth + mini.SCALE_BASE, depth + mini.SCALE_SEAT, depth + mini.FACE],
        np.array([12.6, 15.3, 29.15, 31.9]) * m.S,
        atol=0.20,
    )
    for part, point, low, high in [
        (parts[0], (8, 16), 0, mini.SCALE_BASE),
        (parts[1], (6, 16), mini.SCALE_BASE, mini.SCALE_SEAT),
        (parts[1], (13, 37), mini.SCALE_BASE, mini.SCALE_SEAT),
        (parts[2], (20, 13), mini.SCALE_SEAT, mini.FACE),
    ]:
        gauge = m.cylinder(point, 0.3, low + 0.01, high - 0.01)
        assert (gauge - part.body).volume() < 1e-5, (part.name, point)
    # Check the two grip rails beside the channel and the stepped rear bosses.
    for point, level in [
        (m.H * m.S, -rear.PROJECTION),
        ((1.0, 19.8), -rear.PROJECTION),
        ((4.0, 19.8), -rear.PROJECTION),
        (m.C * m.S + (1, 0), -rear.FAIRING_HEIGHT),
        (m.P * m.S, 0),
    ]:
        gauge = m.cylinder(point, 0.3, level, level + 0.4)
        assert (gauge - solid).volume() < 1e-5, point
        clear(solid, m.cylinder(point, 0.3, -depth - 1, level - 0.01), point)


if __name__ == "__main__":
    miniature()
    cam_text()
    clip.check()
    spring.check()
    pin_path()
    stroke()
