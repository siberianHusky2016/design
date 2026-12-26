"""Unloaded tests for the working lobe edges, both wire loops and both spring keys."""

from concurrent.futures import ProcessPoolExecutor

import numpy as np
from shapely import LineString, Polygon, affinity

from cams.Toytem.src.v3 import check as red_check
from cams.Toytem.src.v3 import model as red
from design.products.toytem.parts import spring
from design.products.toytem.parts.lobe import TURN_RADIUS

from .springs import screen


def _web(solid, z, tool):
    """Measure the web to the rim and to every other aperture on this face."""
    rings = [Polygon(r) for r in solid.slice(z).to_polygons()]
    pocket = min(rings, key=lambda p: abs(p.area - tool.area))
    assert (pocket ^ tool).area < 1e-4, ("Pocket breaks out or has moved", z)
    return min(pocket.boundary.distance(p.boundary) for p in rings if p is not pocket)


def keys(cam):
    """Use the installed spring phase, while all sizes use the same free print."""
    screen(cam.spring_spec)
    red_check.spring_fit(cam)
    seat = affinity.rotate(
        spring.tip_socket(cam.spring_spec), cam.spec.clock_deg, origin=(0, 0)
    )
    rim = _web(cam.lobe(-1), red.THICK - 0.05, seat)
    eyes = []
    for j, (hand, _) in enumerate(red.ROWS):
        wire = cam.route(0, j)["wire"]
        # These two samples are the straight legs of the upper cable loop.
        pocket = LineString(wire[[2, 16], :2]).buffer(TURN_RADIUS)
        eyes.append(_web(cam.lobe(hand), 0.05, pocket))
    # Regression floors below the three measured face webs, in millimeters.
    wall = 1.15 if cam.spring_spec.reinforced else 0.90
    assert rim > wall and min(eyes) > 1.0, (cam.title, rim, eyes)
    print(
        f"{cam.title} · nearest web at the spring pocket {rim:.3f} mm, at a cable U-turn {min(eyes):.3f} mm.",
        flush=True,
    )


def motion(cam, quick):
    """Follow one wing with both signs of tilt. Verify the opposite motion by symmetry."""
    rest = np.array([red_check.cable(0, 0, 1, j, cam) for j in range(2)])
    max_error = max_twist = 0.0
    min_arm = np.inf
    assert np.isclose(
        cam.pair_span(0, 0, 1), cam.spec.reference_mm[1], atol=0.05, rtol=0
    )
    n_angles, n_travel = (3, 7) if quick else (13, 41)
    for tilt in np.linspace(-red.MAX_TILT, red.MAX_TILT, n_angles):
        stop = abs(red.differential(tilt)) / red.STROKE
        spans = []
        for t in np.linspace(stop, 1 - stop, n_travel):
            a = cam.angles(t, tilt, 1)
            assert np.allclose(a, cam.angles(t, -tilt, -1), atol=1e-7, rtol=0)
            max_twist = max(max_twist, sum(a))
            spans.append(cam.pair_span(t, tilt, 1))
            for j, (hand, _) in enumerate(red.ROWS):
                lengths = red_check.cable(t, tilt, 1, j, cam)
                max_error = max(max_error, abs(lengths - rest[j]).max())
                # Signed moment arm of the cable about the axle. A zero or
                # reversed moment would stop closing the lobe before the stop.
                line = cam.route(t, j, 1, tilt=tilt)["wire"]
                eye = line[[2, 16], :2].mean(axis=0)
                guide = line[19, :2]
                arm = hand * np.linalg.det([eye, guide]) / np.linalg.norm(guide - eye)
                min_arm = min(min_arm, arm)
        assert np.all(np.diff(spans) < 0), (cam.title, tilt, spans)
    assert max_error < 1e-6 and min_arm > 0, (cam.title, max_error, min_arm)
    assert max_twist <= spring.SCREEN_TWIST, (cam.title, max_twist)
    print(
        f"{cam.title} · {n_angles * n_travel} motions, {cam.pair_span(0, 0, 1):.2f}–{cam.pair_span(1, 0, 1):.2f} mm open–closed. "
        f"Crimp spacing {rest[0, 1]:.2f}/{rest[1, 1]:.2f} mm, maximum cable segment variation {max_error:.2g} mm, "
        f"minimum closing arm {min_arm:.2f} mm, maximum pair rotation {max_twist:.2f}°.",
        flush=True,
    )


def _poses(quick):
    if not quick:
        return red_check.collision_poses()
    # Both stops and midstroke at each tilt. Move the 0.8 mm stack play
    # onto each individual interface in turn at the end of a level pull.
    poses = []
    for tilt in (-red.MAX_TILT, 0, red.MAX_TILT):
        d = abs(red.differential(tilt)) / red.STROKE
        poses.extend((t, tilt, (0.1,) * 8) for t in (d, 0.5, 1 - d))
    poses.extend((1.0, 0.0, tuple(row)) for row in 0.8 * np.eye(8))
    return poses


def _batch(cls, spec, legacy, axle_spec, poses):
    # Rebuild from the small immutable spec, never pickle kernel handles.
    cam = cls(spec, legacy=legacy, axle_spec=axle_spec)
    guide_gap = spring_margin = np.inf
    for t, tilt, gaps in poses:
        parts = cam.rigid(t, gaps, tilt)
        bodies = red_check.check_assembly((t, tilt, gaps), parts, cam)
        for side, label in red.SIDE:
            inner = bodies[label + " inner lobe"].bounding_box()
            outer = bodies[label + " outer lobe"].bounding_box()
            coil = bodies["Spring · " + label].bounding_box()
            # Ensure the real tread, not a tail or an unwinding spring, defines
            # the span. Check both sides independently including at full tilt.
            lo, hi = outer[0], inner[3]
            span = cam.pair_span(t, tilt, side)
            assert lo <= inner[0] and hi >= outer[3], (cam.title, t, tilt, label)
            assert np.isclose(hi - lo, span, atol=1e-4, rtol=0), (
                cam.title,
                t,
                tilt,
                span,
                hi - lo,
            )
            spring_margin = min(spring_margin, coil[0] - lo, hi - coil[3])
            guide_gap = min(guide_gap, inner[1] - red.GUIDE, outer[1] - red.GUIDE)
    return guide_gap, spring_margin


def solids(cam, quick):
    poses = _poses(quick)
    with ProcessPoolExecutor(6) as pool:
        jobs = [
            pool.submit(
                _batch, type(cam), cam.spec, cam.legacy, cam.axle_spec, poses[i::6]
            )
            for i in range(6)
        ]
        guide, coil = np.min([job.result() for job in jobs], axis=0)
    assert guide > 1.0 and coil > 0.5, (cam.title, guide, coil)
    print(
        f"{cam.title} · {len(poses)} collision poses. Minimum guide gap {guide:.3f} mm, spring inset from lobe edge {coil:.3f} mm.",
        flush=True,
    )
