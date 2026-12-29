"""Right Alpine rocker, drawn at rest in the XY plane. Dimensions are mm.

The hub and the follower take printed bearings. The sculpted tread is a
visual detail on an unloaded keychain, not a surface for climbing or loads.
"""

from functools import lru_cache
from itertools import combinations
from math import atan, cos, exp, radians, sin

import numpy as np
from shapely import LineString, Polygon
from shapely.affinity import rotate
from shapely.ops import unary_union

from design.core.geometry import circle, mesh_of, prism
from design.products.keychains.alpine.shared import pivot
from design.products.toytem.parts.geometry import smooth

FOLLOWER = (11.50, -9.50)
PORT = 2.66
BOSS = 2.65
TRAVEL = 30.0


def _tread():
    # A logarithmic sweep keeps the crown tall while the spread decreases.
    k = 0.228
    a = np.linspace(radians(-18.5), radians(105), 134)
    r0 = 14.20 / cos(atan(k)) * exp(-k * atan(k))
    r = r0 * np.exp(-k * a)
    return np.c_[r * np.cos(a), r * np.sin(a)]


@lru_cache(None)
def profile():
    """Right rocker at zero pull. Reflect X for the opposite rocker."""
    arc = _tread()
    heel = smooth(
        [
            arc[-1],
            (-4.55, 7.50),
            (-5.37, 3.92),
            (-5.55, 0.0),
            (-4.40, -3.60),
            (-1.0, -5.25),
            (3.20, -5.10),
            (9.70, -5.12),
            (13.42, -5.30),
            arc[0],
        ],
        75,
    )
    blank = Polygon(np.vstack([arc, heel[1:-1]]))
    # Keep a continuous rim and a separate web around each bore.
    inner = blank.buffer(-1.85) - circle(10.80)
    for a in (10, 34, 58):
        spoke = LineString([(0, 0), (18 * cos(radians(a)), 18 * sin(radians(a)))])
        inner -= spoke.buffer(0.69)
    windows = [
        p.buffer(-0.57, join_style="mitre").buffer(0.57, quad_segs=7)
        for p in inner.geoms
        if p.area > 4.0
    ]
    arm = LineString([(3.32, -3.30), (7.80, -6.48), FOLLOWER]).buffer(1.8)
    boss = circle(2 * BOSS, *FOLLOWER)
    outline = (blank | arm | boss).buffer(0.60).buffer(-0.60)
    rim = LineString(arc)
    teeth = [
        rim.interpolate(t, normalized=True).buffer(0.55, quad_segs=8)
        for t in np.linspace(0.095, 0.958, 11)
    ]
    return (
        (outline - unary_union(windows + teeth)).simplify(0.006)
        - circle(pivot.HUB)
        - circle(PORT, *FOLLOWER)
    )


def check():
    p = profile()
    assert p.is_valid and len(p.interiors) == 6
    fan = mesh_of(prism(p, pivot.FAN))
    bounds = fan.extents
    assert abs(bounds[2] - 1.80) < 1e-5
    web = min(
        [p.exterior.distance(h) for h in p.interiors]
        + [u.distance(v) for u, v in combinations(p.interiors, 2)]
    )
    assert web > 1.1
    angles = np.linspace(0, TRAVEL, 301)
    extents = [rotate(p, -a, origin=(0, 0)).bounds[2] for a in angles]
    assert np.max(np.diff(extents)) < 0
    # In the right lobe's frame the two independent rotations add. The
    # swept follower disk is a tube on an arc of twice the single stroke.
    x, y = FOLLOWER
    a = np.deg2rad(np.linspace(0, 2 * TRAVEL, 601))
    path = LineString(
        np.c_[-x * np.cos(a) - y * np.sin(a), -x * np.sin(a) + y * np.cos(a)]
    )
    gap = p.distance(path) - 1.80
    assert gap > 0.50
    print(
        f"Web {web:.3f}, opposite follower clearance {gap:.3f}, "
        f"span {2 * extents[0]:.3f} to {2 * extents[-1]:.3f} mm"
    )


if __name__ == "__main__":
    check()
