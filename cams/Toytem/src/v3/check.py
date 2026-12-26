"""Unloaded geometry checks. Run with python -m cams.Toytem.src.v3.check."""

from concurrent.futures import ProcessPoolExecutor
from itertools import combinations

import numpy as np
from scipy.spatial.distance import cdist
from shapely import LineString

from . import lines as l
from . import model as m
from . import spring as sp

# Fully pulling the lower wing at 11.5° twists its spring 133.97° beyond
# preload. Screen the spring through the next whole degree.
SCREEN_TWIST = 134.0


def clear(a, b, label):
    ba, bb = np.array(a.bounding_box()), np.array(b.bounding_box())
    if np.any(ba[:3] >= bb[3:] - 1e-6) or np.any(bb[:3] >= ba[3:] - 1e-6):
        return
    common = a ^ b
    assert common.status() == m.md.Error.NoError
    assert common.volume() < 1e-5, (label, common.volume(), common.bounding_box())


def check_pose(args):
    t, tilt, gaps = args
    check_assembly(args, m.rigid(t, gaps, tilt))


def check_assembly(args, parts, leads=l):
    """Check solids and routed lines in the same pose, including axial float."""
    t, tilt, gaps = args
    bodies = {n: p for n, _, p, _ in parts}
    original = getattr(leads, "legacy", True)
    assert len(bodies) == len(parts) == (21 if original else 18)
    for (a, sa), (b, sb) in combinations(bodies.items(), 2):
        # The six narrow friction ribs are the only deliberate press fit.
        # Check their envelope here and test the pilots separately below.
        if original and (a, b) in (
            ("Trigger face", "Trigger logo cover"),
            ("Trigger back", "Trigger nut cover"),
        ):
            assert 0.1 < (sa ^ sb).volume() < 0.35
        else:
            clear(sa, sb, (t, tilt, gaps, a, b))
    routes = {}
    for side, label in m.SIDE:
        for j, (_, row) in enumerate(m.ROWS):
            key = f"{label} {row}"
            body = bodies[key + " lobe"]
            face = max(abs(v) for v in body.bounding_box()[2::3]) - m.THICK
            paths = leads.route(t, j, side, face, tilt)
            for name, d in (
                ("wire", l.WIRE),
                ("upper crimp", l.CRIMP[0]),
                ("lower crimp", l.CRIMP[0]),
            ):
                sample = l.tube(paths[name], d, 16)
                assert sample.status() == m.md.Error.NoError and sample.volume() > 0
                for other, b in bodies.items():
                    clear(sample, b, (key, name, other, t, tilt, gaps))
                for (lane, kind), b in routes.items():
                    # Two passes of the cable occupy their own ferrule.
                    if key == lane and kind == "wire" and name.endswith("crimp"):
                        continue
                    clear(sample, b, (key, name, lane, kind, t, gaps))
                routes[key, name] = sample
    return bodies


def cable(t, tilt, side, j, cam=None):
    """Fixed lengths of the lobe eye, free run and trigger eye separately."""
    leads = l if cam is None else cam
    path = leads.route(t, j, side, tilt=tilt)
    wire = path["wire"]
    for crimp, legs in (
        ("upper crimp", [(0, 1), (17, 18)]),
        ("lower crimp", [(21, 22), (38, 39)]),
    ):
        start, end = path[crimp]
        axis = l.unit(end - start)
        strands = []
        for i, k in legs:
            v = wire[[i, k]] - (start + end) / 2
            u = v @ axis
            assert min(u) < -l.CRIMP[1] / 2 and max(u) > l.CRIMP[1] / 2
            strand = v - u[:, None] * axis
            assert np.allclose(strand[0], strand[1])
            strands.append(strand[0])
        assert np.allclose(strands[0], -strands[1])
        assert np.isclose(np.linalg.norm(strands[0] - strands[1]), 0.64)
    dist = np.linalg.norm(np.diff(wire, axis=0), axis=1)
    return np.array(
        [dist[:17].sum() + 1.45, dist[18:21].sum() + 2.90, dist[21:].sum() - 1.45]
    )


def mechanics():
    profile = np.array(m.lobe_profile().exterior.coords)
    cable0 = np.array([cable(0, 0, 1, j) for j in (0, 1)])
    travel, arms, spans, base = [], [], [], []
    lengths = []
    for tilt in np.linspace(-m.MAX_TILT, m.MAX_TILT, 13):
        d = abs(m.differential(tilt))
        widths = []
        for t in np.linspace(d / m.STROKE, 1 - d / m.STROKE, 41):
            widths.append(m.pair_span(t, tilt, 1))
            assert np.isclose(widths[-1], m.pair_span(t, -tilt, -1))
            for side, _ in m.SIDE:
                a = m.angles(t, tilt, side)
                travel.append(a)
                for j, num in enumerate(a):
                    mat = m.rot(num)
                    base.append((profile @ mat.T)[:, 1].min() - m.GUIDE)
                    origin = mat @ m.PULL
                    dest = np.array([-m.PULL_X, m.GUIDE])
                    arms.append(
                        np.linalg.det([origin, dest]) / np.linalg.norm(origin - dest)
                    )
                    lengths.append(cable(t, tilt, side, j) - cable0[j])
            spans.append(widths[-1])
        assert np.all(np.diff(widths) < 0)
    assert min(base) > 3.8 and min(arms) > 11
    assert np.max(np.abs(lengths)) < 1e-6
    assert max(np.sum(travel, axis=1)) < SCREEN_TWIST
    print(
        f"Stroke {m.STROKE:.1f} mm. Parallel span {m.pair_span(0, 0, 1):.3f} to {m.pair_span(1, 0, 1):.3f} mm."
    )
    print(
        "Crimp centers (inner, outer)",
        np.round(cable0[:, 1], 3),
        "mm. Largest segment variation",
        np.abs(lengths).max(),
    )
    print(
        "Minimum cable moment arm",
        np.round(min(arms), 2),
        "mm. Minimum guide clearance",
        round(min(base), 2),
        "mm.",
    )
    # Hold the right pin at its upper stop and work the left wing alone.
    offsets = np.linspace(0, m.MAX_TILT, 41)
    partial = np.array(
        [
            [m.pair_span(m.differential(q) / m.STROKE, q, s) for s in (1, -1)]
            for q in offsets
        ]
    )
    assert np.all(np.diff(partial[:, 0]) < 0)
    assert np.ptp(partial[:, 1]) < 0.20
    for t in (m.differential(m.MAX_TILT) / m.STROKE, 0.5):
        print(
            "Tilt",
            m.MAX_TILT,
            "° · left/right pin travel",
            np.round([m.pin_travel(t, m.MAX_TILT, s) for s in (1, -1)], 2),
            "mm, spans",
            np.round([m.pair_span(t, m.MAX_TILT, s) for s in (1, -1)], 2),
            "mm.",
            flush=True,
        )


def rocker_fit():
    body = m.frame()
    # The end flats are real stops. With both pins centered, verify the
    # upper and lower contact and the absence of interference up to the design limits.
    for q in np.linspace(-m.MAX_TILT, m.MAX_TILT, 13):
        e = abs(m.differential(q))
        for s in (e, 9.0, 18 - e):
            t = s / m.STROKE
            for side, _ in m.SIDE:
                center = m.rocker_point((m.RAIL_X, m.PIVOT_Y, side * m.RADIUS), t, q)
                pin = m.yz(m.pivot_pin()).translate(tuple(center))
                clear(pin, body, (q, t, side))
                d = m.pin_travel(t, q, side)
                if np.isclose(d, 0) or np.isclose(d, m.STROKE):
                    move = 0.15 if d < 9 else -0.15
                    assert (pin.translate((0, move, 0)) ^ body).volume() > 0.01
            for front in (True, False):
                half = m.rocker(m.wing(front), t, q)
                for dz in (-0.15, 0, 0.15):
                    clear(half.translate((0, 0, dz)), body, ("offset", q, t, dz))
    # Dry assembly: the rear half moves along X over the two pin ends
    # while both pins sit in the marked face and pass through the rails.
    for shift in np.linspace(0, 10, 11):
        moving = m.wing(False).translate((-shift, 0, 0))
        clear(moving, body, ("rail entry", shift))
        for side, _ in m.SIDE:
            pin = m.yz(m.pivot_pin()).translate((m.RAIL_X, m.PIVOT_Y, side * m.RADIUS))
            clear(pin, moving, ("pin entry", shift))


def frame_features():
    """Exercise both eye apertures parallel to the axle, plus all guide lands."""
    frame = m.frame()
    fork = m.fork()
    assert (
        m.RAIL_X == 0
        and (fork - fork.mirror((1, 0, 0))).volume() / fork.volume() < 1e-8
    )
    # Sample across the two windows and the rounded eye. Both legs of
    # each frame must remain separate and equidistant from the axle plane.
    for y, radius in ((-125, 1.25), (-139, 2.45), (m.EYE_Y, 3.4)):
        rings = frame.rotate((90, 0, 0)).slice(y).to_polygons()
        assert len(rings) == 4
        for side, _ in m.SIDE:
            pair = sorted(
                (r[:, 0].min(), r[:, 0].max())
                for r in rings
                if r[:, 1].mean() * side > 0
            )
            assert len(pair) == 2
            assert np.allclose(pair[0], -np.asarray(pair[1])[::-1], atol=0.001)
            assert np.isclose(pair[1][0], radius, atol=0.001)
    for side, _ in m.SIDE:
        gauge = m.M.cube((1, 10, 14), True).translate((0, m.EYE_Y, 23 * side))
        assert frame.min_gap(gauge, 2) > 1.4
        # Straight gauge from well outside each lead-in through the narrow
        # bore. A guide must retain material all around its four passages.
        for j, (hand, _) in enumerate(m.ROWS):
            plug = m.along_y(
                1.0, m.EXIT - 1, m.GUIDE + 1, -hand * m.PULL_X, side * m.LANES[j]
            )
            assert frame.min_gap(plug, 1) > 0.12
    # Both round bridge ends should blend continuously into the shallow pad.
    bridge = m.thumb_bridge()
    assert len(bridge.decompose()) == 1
    for z in (-18, 18):
        (ring,) = bridge.slice(z).to_polygons()
        radii = np.linalg.norm(ring - [0, m.thumb_y(z)], axis=1)
        assert np.max(abs(radii - 2.23)) < 0.005
    sections = [bridge.slice(z).to_polygons()[0] for z in np.linspace(0, 18, 37)]
    widths = [np.ptp(sec[:, 0]) for sec in sections]
    assert 9 < widths[0] < 9.15 and np.all(np.diff(widths) < 0.002)
    assert np.isclose(sections[0][:, 1].min(), -146.80, atol=0.01)
    print(f"Thumb rest {widths[0]:.2f} mm, round ends {widths[-1]:.2f} mm.")
    guide = m.cable_guide()
    assert len(guide.decompose()) == 1
    middle = (m.GUIDE + m.EXIT) / 2
    for y in (middle - 1, middle, middle + 1):
        assert len(guide.rotate((90, 0, 0)).slice(y).to_polygons()) == 5
    bounds = np.array(guide.bounding_box()).reshape(2, 3)
    assert np.allclose(np.ptp(bounds, axis=0)[1:], [5.4, 51.0], atol=0.02)
    print(
        f"Guide {guide.volume() / 1000:.2f} cm³. Both eyes pass the 10 × 1 mm gauge along the axle."
    )


def grip_clearance(cam=None):
    """Check a rigid, transverse Ø18 mm gauge on the dimpled ledge.

    Projecting along the axle-normal X spans the two grip halves, rails
    and all four leads. The gauge rolls on the wing at a fixed Z as the
    trigger tilts. This is a geometry test, not an estimate of comfort.
    """
    from shapely import Point, Polygon, affinity, union_all

    def profile(part):
        rings = part.rotate((0, 90, 0)).project().to_polygons()
        return union_all([Polygon(r) for r in rings])

    leads = l if cam is None else cam
    grip = m if cam is None else cam.grip
    body = profile(m.frame() if cam is None else cam.frame())
    pad = union_all(
        [profile(grip.wing(f)) for f in (True, False)] + [profile(grip.cover(True))]
    )
    # Measure the continuous pad from the point where the outer edge
    # of the through-slot meets the top of the curved wing.
    tip = max(grip.wing(f).bounding_box()[5] for f in (True, False))
    crossing = m.wing_profile().exterior.intersection(m.rail_relief(m.RADIUS).boundary)
    mouth = max((p for p in crossing.geoms if p.x > m.RADIUS), key=lambda p: p.y)
    assert mouth.x > m.RETURN_Z + 1.2 and tip - mouth.x > 14
    # Verify the frame flares toward the eyes in the front projection.
    offsets = m.fork_center(-np.linspace(109.6, 151.5, 100))
    assert np.all(np.diff(offsets) > 0) and offsets[-1] - m.SLOT_Z > 8
    assert m.TRACK_R - m.SLOT_HALF >= 1.3
    # The two halves and wire paths mirror across Z, so both signs of
    # roll on this wing also exercise the opposite wing.
    z, r = 26.0, 9.0
    probe = LineString([(z, -120), (z, -40)])
    gap = []
    for q in np.linspace(-m.MAX_TILT, m.MAX_TILT, 21):
        surface = affinity.rotate(pad, -q, origin=(0, m.PIVOT_Y))
        y = surface.buffer(r, quad_segs=256).intersection(probe).bounds[3]
        assert np.isclose(surface.distance(Point(z, y)), r, atol=0.001)
        if np.isclose(q, 0):
            # The gauge must rest in the scoop, away from the tip.
            from shapely.ops import nearest_points

            contact, _ = nearest_points(surface, Point(z, y))
            assert 24 < contact.x < 28
        d = abs(m.differential(q)) / m.STROKE
        for t in np.linspace(d, 1 - d, 17):
            center = Point(z, y - t * m.STROKE)
            clearance = [body.distance(center) - r]
            for j in (0, 1):
                route = leads.route(t, j, 1, tilt=q)
                for k, w in (
                    ("wire", l.WIRE),
                    ("upper crimp", l.CRIMP[0]),
                    ("lower crimp", l.CRIMP[0]),
                ):
                    axis = LineString(route[k][:, [2, 1]])
                    clearance.append(axis.distance(center) - r - w / 2)
            gap.append(clearance)
    assert np.min(gap) > 0.40
    print(
        f"Ledge {tip - mouth.x:.2f} mm per wing. Ø18 mm gauge at 26 mm, {len(gap)} poses. "
        f"Minimum frame gap {np.min(np.array(gap)[:, 0]):.2f} mm, wire or crimp gap {np.min(np.array(gap)[:, 1:]):.2f} mm."
    )


def inlay_fit(depth):
    """Check the black and white volumes share a plane and fill the entire cover."""
    base, logo = m.cover_base(depth), m.logo_inlay(depth)
    cap = m.cover(True)
    assert len(logo.decompose()) == 3 and len(base.decompose()) == 1
    clear(logo, base, "white inlay / black backing")
    joined = base + logo
    assert len(joined.decompose()) == 1
    assert (joined - cap).volume() < 1e-6 and (cap - joined).volume() < 1e-6
    # Every detail begins on the plate. Inspect the whole thickness of the
    # skin below the inlay, including the region beside the removal notch.
    for piece in logo.decompose():
        print_face = m.cover_print(piece, True)
        assert np.allclose(print_face.bounding_box()[2::3], [0, depth])
        backing = (
            piece.translate((-m.FACE_DEPTH, 0, 0))
            .scale(((m.COVER_SKIN - depth) / depth, 1, 1))
            .translate((m.FACE_DEPTH - depth, 0, 0))
        )
        assert (backing - base).volume() < 1e-6
    print(
        f"Part 16: {logo.volume():.2f} mm³ of white PETG, "
        f"{depth:.2f} mm deep on {m.COVER_SKIN - depth:.2f} mm of black."
    )


def finish():
    """Test cover seating, prescribed rib contacts, pick and driver access."""
    assert m.LOGO_DEPTH == 0.40
    for depth in (0.20, m.LOGO_DEPTH):
        inlay_fit(depth)
    assert m.HEAD_END - m.SEAT - 2.65 >= 0.54
    assert m.NUT_END - (50.8 - m.SEAT) >= 0.59
    for front, half, side in ((True, "Trigger face", 1), (False, "Trigger back", -1)):
        covered = m.cover(front)
        plain = m.cover(front, False)
        host = m.wing(front)
        patches = [x for x in (host ^ covered).decompose() if x.volume() > 1e-5]
        assert len(patches) == 6 and all(patch.volume() < 0.06 for patch in patches)
        for depth in np.linspace(0, 4, 17):
            move = (side * depth, 0, 0)
            clear(plain.translate(move), host, ("Insertion", half, depth))
            if depth >= m.PILOT_DEPTH[front] - 0.5:
                clear(covered.translate(move), host, ("Start", half, depth))
        # A thin pick can enter from the thumb side without touching cables.
        pick = m.M.cube((0.4, 4, 3), True).translate(
            (m.RAIL_X + side * (m.COVER_SEAT + 0.275), -92.52, 0)
        )
        gap = 10.0
        for name, _, obj, _ in m.assembly(0):
            clear(pick, obj, ("Pick access", half, name))
            if "trigger screw" in name or "trigger nut" in name:
                gap = min(gap, covered.min_gap(obj, 2))
        # On the rear the screw tip projects through the nut. Its nearest
        # edge is diagonally offset from the annular, hollow pilot.
        # The inset cover stops on a shoulder 1.20 mm inside the cheek.
        # Keep at least two 0.20 mm layers of axial space above the nut.
        assert gap >= (0.65 if front else 0.4) - 1e-6
        assert np.isclose(
            side * covered.bounding_box()[3 if front else 0], m.FACE_DEPTH
        )
        assert m.COVER_SEAT + m.COVER_SKIN == m.FACE_DEPTH
        print(f"{half}: six localized rib contacts. Minimum metal gap {gap:.2f} mm.")
    # The face tapers must not reduce the lobe support radius.
    for part, sign in [(m.sleeve(), 1), (m.nut_cap(), -1)]:
        section = part.slice(sign * (m.FACE + 0.1))
        assert np.isclose(
            max(np.linalg.norm(p, axis=1).max() for p in section.to_polygons()), 6.5
        )


def fit():
    jobs = m.print_parts()
    assert len(jobs) == 17
    for name, _, solid, _ in jobs:
        assert solid.status() == m.md.Error.NoError and len(solid.decompose()) == 1
        assert solid.volume() > 0 and abs(solid.bounding_box()[2]) < 1e-5, name
    # Real head, nut and driver envelopes must fit on their insertion paths.
    for length, seat, stop in [(50.8, m.SEAT, 27.8), (9.525, m.SHORT_SEAT, 9.0)]:
        assert length - 2 * seat >= 2.9 and seat - length > -stop
        bolt, nut = m.fastener(length, seat)
        head, back = (
            (m.sleeve(), m.nut_cap())
            if length == 50.8
            else (m.wing(True), m.wing(False))
        )
        for depth in np.linspace(0, 10, 11):
            tool = m.post(3.3, seat + 2.65, seat + 35)
            for part, housing, d in ((bolt, head, 1), (nut, back, -1), (tool, head, 1)):
                test = part.translate((0, 0, d * depth))
                if length < 10:
                    test = m.yz(test).translate((m.RAIL_X, m.BOLT_Y, m.BOLT_Z))
                clear(test, housing, ("insertion", length, depth))
    # Two Ø0.61 passes at 0.64 pitch fit inside one plain #2 tube.
    assert 2 * l.WIRE < 1.30 and 2 * 0.32 + l.WIRE < 1.30


def spring_fit(cam=None):
    """Verify both driving keys from insertion through the installed angle."""
    head = m if cam is None else cam
    springs = sp if cam is None else cam
    # Test insertion at zero preload. The inner lobe starts 26 degrees
    # ahead of its open angle. Neither key should require a snap or force.
    for d in np.linspace(0, sp.PRELOAD, 14):
        spring = springs.spring(d)
        inner = (
            head.lobe(-1)
            .rotate((0, 0, sp.PRELOAD - d))
            .translate((0, 0, -m.THICK - 0.1))
        )
        outer = head.lobe(1).translate((0, 0, m.RING + 0.1))
        for c in np.linspace(0, 3, 16) if d == 0 else [0]:
            clear(spring, inner.translate((0, 0, -c)), ("inner key", c, d))
            clear(spring, outer.translate((0, 0, c)), ("hub key", c, d))
    # A small angular overrun in either working direction must engage the
    # key flanks. This catches models where the spring floats freely.
    assert (spring ^ inner.rotate((0, 0, -3))).volume() > 0.01
    assert (spring ^ outer.rotate((0, 0, 5))).volume() > 0.01


def spring_screen():
    """Check motion, changing strain energy and clearance in the spring plane.

    Use E as a sensitivity parameter only. The model ignores hub play, print
    tolerances, creep, key compliance, cable hysteresis and friction.
    """
    rotations = np.linspace(0, sp.PRELOAD + SCREEN_TWIST, 81)
    energy, strain, gap, tip_clearance = [], [], [], []
    mask = np.abs(sp.Q[None, :] - sp.Q[:, None]) < np.pi
    for d in rotations:
        z = sp.profile(d)
        p = sp.centerline(d)
        assert np.isclose(
            np.linalg.norm(np.diff(p, axis=0), axis=1).sum(), sp.LENGTH, atol=0.03
        )
        assert np.allclose(
            p[-1], m.rot(sp.TIP + sp.PRELOAD - d) @ [sp.R1, 0], atol=1e-5
        )
        assert np.isclose(z[2, -1], -np.radians(d))
        dist = cdist(p, p)
        gap.append(dist[~mask].min() - sp.WIDTH)
        tip = sp.TIP + sp.PRELOAD - d
        tab = sp.sector(sp.R1 - 0.45, 12.42, tip - 0.55, tip + 28.5)
        tip_clearance.append(tab.distance(LineString(p[:-26])) - sp.WIDTH / 2)
        root = sp.sector(5.35, sp.R0 + 0.45, sp.ROOT - 32, sp.ROOT + 0.5)
        assert root.distance(LineString(p[26:])) - sp.WIDTH / 2 > 0.5
        # Peak outer fibre strain from the *change* in curvature.
        strain.append(sp.WIDTH / 2 * np.max(np.abs(z[3])))
        energy.append(np.trapezoid(z[3] ** 2 * sp.SPEED, sp.Q) / 2)
    assert np.all(np.diff(energy) > 0)
    assert min(gap) > 0.6 and min(tip_clearance) > 0.3
    assert max(strain) < 0.012  # Regression limit, not a material rating.
    print(
        f"Minimum strip edge gap {min(gap):.3f} mm, tab gap {min(tip_clearance):.3f} mm. Peak beam strain {max(strain):.2%}."
    )
    spring_fit()
    torque = np.gradient(energy, np.radians(rotations), edge_order=2)
    t = np.linspace(0, 1, 121)
    angles = np.array([m.angle(x) for x in t])
    bend = sp.PRELOAD + 2 * angles
    # Two springs, and both ends turn when the shared trigger moves.
    factor = (
        2
        * np.interp(bend, rotations, torque)
        * np.gradient(np.radians(bend), t * m.STROKE, edge_order=2)
    )
    assert min(factor) > 0
    for e in (1000, 1700, 2000):
        force = factor * e * sp.DEPTH * sp.WIDTH**3 / 12
        print(
            f"Assumed E = {e} MPa. Ideal trigger force at open / half / closed (N)",
            np.round(force[::60], 2),
            flush=True,
        )


def collision_poses():
    """Nominal symmetric/tilted strokes and all eight limits of the axial stack."""
    poses = []
    for tilt in np.linspace(-m.MAX_TILT, m.MAX_TILT, 13):
        f = abs(m.differential(tilt)) / m.STROKE
        poses.extend((t, tilt, (0.1,) * 8) for t in np.linspace(f, 1 - f, 13))
    for q in (-m.MAX_TILT, 0, m.MAX_TILT):
        f = abs(m.differential(q)) / m.STROKE
        poses.extend(
            (t, q, tuple(row)) for row in 0.8 * np.eye(8) for t in (f, 0.5, 1 - f)
        )
    return poses


def run():
    fit()
    frame_features()
    grip_clearance()
    finish()
    mechanics()
    spring_screen()
    rocker_fit()
    poses = collision_poses()
    with ProcessPoolExecutor(6) as pool:
        list(pool.map(check_pose, poses))
    print(
        f"{len(poses)} poses passed, including both tilt directions and eight axial play extremes."
    )


if __name__ == "__main__":
    run()
