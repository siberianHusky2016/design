"""Unloaded spring geometry, release force and key engagement checks."""

from functools import lru_cache

import numpy as np
from scipy.spatial.distance import cdist
from shapely import LineString, Polygon

from ..interfaces import GAP, STROKE
from ..parts import spring as sp
from ..parts.geometry import rot


def _pilot(spec):
    # Slice the manufactured key. At the open angle it shares the socket axes.
    key = sp.spring(sp.PRELOAD, spec)
    socket = sp.tip_socket(spec)
    straight = spec.projection - spec.lead_height
    assert straight - 8 * GAP >= 0.40 - 1e-6, "Key can disengage at full stack play"
    assert sp.POCKET_DEPTH - spec.projection > 0.40, "Key can bottom in the pocket"

    def section(z):
        (ring,) = key.slice(z).to_polygons()
        shape = Polygon(ring)
        assert socket.contains(shape)
        return shape

    land = section(-straight / 2)
    assert (land ^ sp.tip_key(spec)).area < 1e-4
    assert socket.boundary.distance(land) > spec.key_clearance - 0.005
    if spec.lead:
        sections = [
            section(z) for z in np.linspace(0.01 - spec.projection, -straight, 5)
        ]
        assert np.all(np.diff([s.area for s in sections]) > 0)
        assert socket.boundary.distance(sections[0]) > spec.key_clearance + 0.20
        assert sp.POCKET_DEPTH - spec.projection >= 0.60


@lru_cache(None)
def screen(spec):
    """Evaluate one shared profile once, regardless of lobe size or seat clock."""
    _pilot(spec)
    rotations, energy = sp.energy_curve(spec)
    assert np.all(np.diff(energy) > 0)
    length = np.trapezoid(sp.speed(spec), sp.Q)
    far = np.abs(sp.Q[None, :] - sp.Q[:, None]) >= np.pi
    gap = rim = root_gap = np.inf
    strain = 0.0
    root = sp.root_rim(spec)
    for deg in rotations:
        state = sp.profile(deg, spec)
        p = sp.centerline(deg, spec)
        assert np.isclose(
            np.linalg.norm(np.diff(p, axis=0), axis=1).sum(), length, atol=0.03
        )
        assert np.allclose(
            p[-1], rot(sp.TIP + sp.PRELOAD - deg) @ [spec.r1, 0], atol=1e-5
        )
        assert np.isclose(state[2, -1], -np.radians(deg))
        gap = min(gap, cdist(p, p)[far].min() - spec.width)
        rim = min(
            rim,
            sp.end_rim(deg, spec).distance(LineString(p[:-26])) - spec.width / 2,
        )
        root_gap = min(root_gap, root.distance(LineString(p[26:])) - spec.width / 2)
        strain = max(strain, spec.width / 2 * np.max(np.abs(state[3])))
    # Keep the original limits on every profile. These are design checks only.
    assert gap > 0.60 and rim > 0.30 and root_gap > 0.50, (gap, rim, root_gap)
    assert strain < 0.012, strain
    assert sp.HUB_DEPTH - spec.depth >= 0.20 - 1e-6
    pulls = np.linspace(0, STROKE, 121)
    force = sp.ideal_trigger_force(spec, pulls)
    assert np.all(force > 0)
    if spec == sp.STRONG:
        reference = sp.ideal_trigger_force(sp.BASE, pulls)
        assert np.min(force / reference) > 1.50
    print(
        f"Spiral {spec.width:.2f} × {spec.depth:.2f} mm · {len(rotations)} positions. "
        f"Turn gap {gap:.3f} mm, tab gap {rim:.3f} mm, peak strain {strain:.4%}. "
        f"Ideal centered force at 1.7 GPa (N), open/half/full {force[::60].round(3)}.",
        flush=True,
    )
