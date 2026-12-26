"""Section, fit and motion checks for the common Toytem frame."""

import numpy as np
from shapely import LineString, Polygon

from design.products.toytem.interfaces import (
    BED,
    MAX_TILT,
    PIVOT_Y,
    RADIUS,
    RAIL_BED,
    RAIL_X,
    SIDE,
    SLEEVE_R,
    STROKE,
)
from design.products.toytem.motion import differential, pin_travel, rocker
from design.products.toytem.parts import frame as chassis
from design.products.toytem.parts.axle import FLUSH, sleeve
from design.products.toytem.parts.geometry import yz
from design.products.toytem.parts.keyed_trigger import wing
from design.products.toytem.parts.trigger import pivot_pin


def _section(frame, distance):
    # Normal to the stems at a fixed distance below the axle.
    return frame.rotate((90, 0, 0)).slice(-distance)


def _landing(frame):
    strips = _section(frame, 56).to_polygons()
    x = BED + RAIL_BED + 0.10  # middle of the first supported 0.20 mm layer
    scan = LineString([(x, -30), (x, 30)])
    assert len(strips) == 2
    return min(Polygon(s).intersection(scan).length for s in strips)


def check_frame(quick=False, wing_factory=wing):
    """Check both slot stops, including asymmetric pulls and trigger offset."""
    original = chassis.frame()
    body = chassis.frame(chassis.REINFORCED)
    leg = chassis.fork(chassis.REINFORCED)
    assert len(body.decompose()) == 1
    assert (leg - leg.mirror((1, 0, 0))).volume() < 1e-5
    assert len(chassis.stem_trim(profile=chassis.REINFORCED).decompose()) == 4
    # Keep the widened shoulder clear of the pin. Compare the continuous
    # neck and the supported landing, independently of the outer silhouette.
    stations = np.linspace(110, 116, 13 if quick else 61)
    areas = []
    for part in (original, body):
        cuts = [_section(part, d) for d in stations]
        assert all(len(s.to_polygons()) == 2 for s in cuts)
        areas.append(min(s.area() / 2 for s in cuts))
    assert areas[1] > areas[0] * 1.2, areas
    assert _landing(body) > 1.3 * _landing(original)
    assert len(_section(body, 117).to_polygons()) == 2
    assert len(_section(body, 125).to_polygons()) == 4
    expected = chassis.REINFORCED.bore_radius - SLEEVE_R
    actual = body.min_gap(sleeve(FLUSH), 1)
    assert 0.15 < actual < original.min_gap(sleeve(FLUSH), 1)
    assert np.isclose(actual, expected, atol=0.001)
    pins = [
        yz(pivot_pin()).translate((RAIL_X, PIVOT_Y, side * RADIUS)) for side, _ in SIDE
    ]
    min_gap = np.inf
    for angle in np.linspace(-MAX_TILT, MAX_TILT, 3 if quick else 13):
        lower = abs(differential(angle)) / STROKE
        for t in (lower, 0.5, 1 - lower):
            for (side, _), pin in zip(SIDE, pins, strict=True):
                moved = rocker(pin, t, angle)
                assert (moved ^ body).volume() < 1e-5
                d = pin_travel(t, angle, side)
                if np.isclose(d, 0) or np.isclose(d, STROKE):
                    overrun = 0.15 if d < STROKE / 2 else -0.15
                    assert (moved.translate((0, overrun, 0)) ^ body).volume() > 0.01
            for front in (True, False):
                cheek = rocker(wing_factory(front), t, angle)
                for dz in (-0.15, 0, 0.15):
                    gap = body.min_gap(cheek.translate((0, 0, dz)), 0.5)
                    assert gap > 0.25, (t, angle, front, dz, gap)
                    min_gap = min(min_gap, gap)
    print(
        f"Minimum neck area per leg {areas[0]:.2f} → {areas[1]:.2f} mm², "
        f"frame-to-sleeve gap {actual:.3f} mm, rocker gap {min_gap:.3f} mm.",
        flush=True,
    )
