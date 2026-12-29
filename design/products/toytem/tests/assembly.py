"""Rigid collisions, cable routing, spring fit and finger clearance."""

from itertools import combinations

import manifold3d as md
import numpy as np
from shapely import LineString

from .. import interfaces as dims
from ..motion import differential
from ..parts import lines as l
from ..parts.frame import fork_center
from ..parts.trigger import rail_relief, wing_profile


def clear(a, b, label):
    ba, bb = np.array(a.bounding_box()), np.array(b.bounding_box())
    if np.any(ba[:3] >= bb[3:] - 1e-6) or np.any(bb[:3] >= ba[3:] - 1e-6):
        return
    common = a ^ b
    assert common.status() == md.Error.NoError
    assert common.volume() < 1e-5, (label, common.volume(), common.bounding_box())


def check_assembly(args, parts, leads):
    """Check solids and routed lines in the same pose, including axial float."""
    t, tilt, gaps = args
    bodies = {n: p for n, _, p, _ in parts}
    assert len(bodies) == len(parts) == 18
    for (a, sa), (b, sb) in combinations(bodies.items(), 2):
        clear(sa, sb, (t, tilt, gaps, a, b))
    routes = {}
    for side, label in dims.SIDE:
        for j, (_, row) in enumerate(dims.ROWS):
            key = f"{label} {row}"
            body = bodies[key + " lobe"]
            face = max(abs(v) for v in body.bounding_box()[2::3]) - dims.THICK
            paths = leads.route(t, j, side, face, tilt)
            for name, d in (
                ("wire", l.WIRE),
                ("upper crimp", l.CRIMP[0]),
                ("lower crimp", l.CRIMP[0]),
            ):
                sample = l.tube(paths[name], d, 16)
                assert sample.status() == md.Error.NoError and sample.volume() > 0
                for other, b in bodies.items():
                    clear(sample, b, (key, name, other, t, tilt, gaps))
                for (lane, kind), b in routes.items():
                    # Two passes of the cable occupy their own ferrule.
                    if key == lane and kind == "wire" and name.endswith("crimp"):
                        continue
                    clear(sample, b, (key, name, lane, kind, t, gaps))
                routes[key, name] = sample
    return bodies


def cable(t, tilt, side, j, cam):
    """Fixed lengths of the lobe eye, free run and trigger eye separately."""
    leads = cam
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


def grip_clearance(cam):
    """Check a rigid, transverse Ø18 mm gauge on the dimpled ledge.

    Projecting along the axle-normal X spans the two grip halves, rails
    and all four leads. The gauge rolls on the wing at a fixed Z as the
    trigger tilts. This is a geometry test, not an estimate of comfort.
    """
    from shapely import Point, Polygon, affinity, union_all

    def profile(part):
        rings = part.rotate((0, 90, 0)).project().to_polygons()
        return union_all([Polygon(r) for r in rings])

    leads = cam
    grip = cam.grip
    body = profile(cam.frame())
    pad = union_all(
        [profile(grip.wing(f)) for f in (True, False)] + [profile(grip.cover(True))]
    )
    # Measure the continuous pad from the point where the outer edge
    # of the through-slot meets the top of the curved wing.
    tip = max(grip.wing(f).bounding_box()[5] for f in (True, False))
    crossing = wing_profile().exterior.intersection(rail_relief(dims.RADIUS).boundary)
    mouth = max((p for p in crossing.geoms if p.x > dims.RADIUS), key=lambda p: p.y)
    assert mouth.x > dims.RETURN_Z + 1.2 and tip - mouth.x > 14
    # Verify the frame flares toward the eyes in the front projection.
    offsets = fork_center(-np.linspace(109.6, 151.5, 100))
    assert np.all(np.diff(offsets) > 0) and offsets[-1] - dims.SLOT_Z > 8
    assert dims.TRACK_R - dims.SLOT_HALF >= 1.3
    # The two halves and wire paths mirror across Z, so both signs of
    # roll on this wing also exercise the opposite wing.
    z, r = 26.0, 9.0
    probe = LineString([(z, -120), (z, -40)])
    gap = []
    for q in np.linspace(-dims.MAX_TILT, dims.MAX_TILT, 21):
        surface = affinity.rotate(pad, -q, origin=(0, dims.PIVOT_Y))
        y = surface.buffer(r, quad_segs=256).intersection(probe).bounds[3]
        assert np.isclose(surface.distance(Point(z, y)), r, atol=0.001)
        if np.isclose(q, 0):
            # The gauge must rest in the scoop, away from the tip.
            from shapely.ops import nearest_points

            contact, _ = nearest_points(surface, Point(z, y))
            assert 24 < contact.x < 28
        d = abs(differential(q)) / dims.STROKE
        for t in np.linspace(d, 1 - d, 17):
            center = Point(z, y - t * dims.STROKE)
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


def spring_fit(cam):
    """Verify both driving keys from insertion through the installed angle."""
    # Test insertion at zero preload. The inner lobe starts one preload angle
    # ahead of its open angle. Neither key should require a snap or force.
    for d in np.linspace(0, cam.spring_spec.preload, 14):
        spring = cam.spring(d)
        inner = (
            cam.lobe(-1)
            .rotate((0, 0, cam.spring_spec.preload - d))
            .translate((0, 0, -dims.THICK - 0.1))
        )
        outer = cam.lobe(1).translate((0, 0, dims.RING + 0.1))
        for c in np.linspace(0, 3, 16) if d == 0 else [0]:
            clear(spring, inner.translate((0, 0, -c)), ("inner key", c, d))
            clear(spring, outer.translate((0, 0, c)), ("hub key", c, d))
    # A small angular overrun in either working direction must engage the
    # key flanks. This catches models where the spring floats freely.
    assert (spring ^ inner.rotate((0, 0, -3))).volume() > 0.01
    assert (spring ^ outer.rotate((0, 0, 5))).volume() > 0.01


def collision_poses():
    """Nominal symmetric/tilted strokes and all eight limits of the axial stack."""
    poses = []
    for tilt in np.linspace(-dims.MAX_TILT, dims.MAX_TILT, 13):
        f = abs(differential(tilt)) / dims.STROKE
        poses.extend((t, tilt, (0.1,) * 8) for t in np.linspace(f, 1 - f, 13))
    for q in (-dims.MAX_TILT, 0, dims.MAX_TILT):
        f = abs(differential(q)) / dims.STROKE
        poses.extend(
            (t, q, tuple(row)) for row in 0.8 * np.eye(8) for t in (f, 0.5, 1 - f)
        )
    return poses
