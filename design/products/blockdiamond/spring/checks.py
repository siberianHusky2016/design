"""Geometric checks and idealized spring-rate estimates, in mm and N."""

from math import hypot, pi

import manifold3d as md
import numpy as np

from . import (
    BAND,
    CLOSED,
    FREE,
    GAP_FREE,
    GUIDE,
    ID,
    INSTALLED,
    OD,
    SOLID,
    TURNS,
    gap,
    mesh,
    sleeve,
)


def rate(n=3.5, radial=(OD - ID) / 2, axial=BAND, elastic=1700.0, nu=0.39):
    """Close-coiled torsion estimate. The real thickness varies around the axis."""
    a, b = max(radial, axial), min(radial, axial)
    g = elastic / (2 * (1 + nu))
    j = a * b**3 * (1 / 3 - 0.21 * b / a * (1 - b**4 / (12 * a**4)))
    return 4 * g * j / (pi * ((OD + ID) / 2) ** 3 * n)


def estimates():
    """Round guide contains the proposed r1.9 rounded 6.6 × 6.2 mm guide."""
    radius = 1.9 + hypot(3.3 - 1.9, 3.1 - 1.9)
    assert radius < GUIDE / 2
    guide = md.Manifold.cylinder(FREE + 2.0, GUIDE / 2, GUIDE / 2, 96).translate(
        (0, 0, -1)
    )
    poses = np.linspace(CLOSED, INSTALLED, 17).tolist() + [FREE]
    for height in poses:
        obj = sleeve(height)
        assert (obj ^ guide).is_empty()
        m = mesh(height)
        assert m.is_volume and m.is_watertight and m.body_count == 1
        assert np.allclose(m.bounds[:, 2], [0.0, height], atol=1e-5)
    k = rate()
    assert gap(CLOSED) > 1.0 and GAP_FREE - (FREE - CLOSED) / (TURNS - 1) > 0.6
    assert abs(gap(FREE) - GAP_FREE) < 1.0e-6
    assert abs(FREE - INSTALLED - 1.4) < 1.0e-5
    return {
        "free_mm": FREE,
        "installed_mm": INSTALLED,
        "compressed_mm": CLOSED,
        "preload_mm": round(FREE - INSTALLED, 5),
        "axial_travel_mm": round(INSTALLED - CLOSED, 5),
        "ideal_regular_gap_mm": [round(gap(h), 5) for h in (FREE, INSTALLED, CLOSED)],
        "uniform_closure_solid_height_mm": round(SOLID, 5),
        "three_turn_closure_gap_mm": round(GAP_FREE - (FREE - CLOSED) / (TURNS - 1), 5),
        "poses_checked": len(poses),
        "guide_diameter_checked_mm": GUIDE,
        "minimum_nominal_radial_gap_mm": round((ID - GUIDE) / 2, 4),
        "ideal_model": {
            "E_MPa": 1700,
            "poisson": 0.39,
            "assumed_turns": 3.5,
            "spring_rate_N_per_mm": k,
            "axial_open_N": k * (FREE - INSTALLED),
            "axial_pulled_N": k * (FREE - CLOSED),
            "estimated_rate_sensitivity_N_per_mm": [rate(n=4, radial=3), rate(n=3)],
        },
    }
