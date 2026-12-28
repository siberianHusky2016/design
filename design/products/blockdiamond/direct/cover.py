"""Larger-bore, four-turn cable protector for the direct-lead B4. Lengths in mm.

The guide and trigger move together, so the installed length is constant.
Local Z runs from the trigger to the upper land. Print only the free pose.
"""

from functools import lru_cache
from math import cos, pi, sqrt

import manifold3d as md
import numpy as np
from shapely.geometry import Point, Polygon

from design.core.geometry import mesh_of, prism

from .. import spring

FREE = spring.FREE
INSTALLED = 27.60
OD = spring.OD
ID = 12.60
GUIDE = 11.60
BED_FLAT = spring.BED_FLAT
ROOF = 6.60
INNER = ID / 2 / cos(pi / spring.SECTION_COUNT)
BRIDGE = INNER * sqrt(2) - ROOF


@lru_cache(maxsize=1)
def _bore():
    # 45-degree shoulders tangent to the circular bore, with a short flat roof.
    shoulder = INNER / sqrt(2)
    roof = Polygon(
        [(-shoulder, shoulder), (-BRIDGE, ROOF), (BRIDGE, ROOF), (shoulder, shoulder)]
    )
    return Point(0, 0).buffer(INNER, quad_segs=spring.SECTION_COUNT // 4).union(roof)


@lru_cache(maxsize=16)
def sleeve(length: float = FREE) -> md.Manifold:
    """Preserve the original slit, end seats and bed flat. Clear the new liner."""
    return spring.sleeve(length) - prism(_bore(), length + 2, -1)


def mesh(length: float = FREE):
    return mesh_of(sleeve(length))


def bed_mesh():
    """Local −Y on the plate, with the bore running along bed X."""
    return mesh().apply_transform(
        np.array(
            [[0, 0, 1, -FREE / 2], [1, 0, 0, 0], [0, 1, 0, BED_FLAT], [0, 0, 0, 1]]
        )
    )


def checks():
    """Test the rigid liner during installation. The cover moves as one unit in use."""
    gauge = md.Manifold.cylinder(FREE + 2, GUIDE / 2, GUIDE / 2, 144).translate(
        (0, 0, -1)
    )
    poses = np.linspace(INSTALLED, FREE, 9)
    for h in poses:
        assert (sleeve(h) ^ gauge).is_empty()
        assert np.allclose(mesh(h).bounds[:, 2], [0.0, h])
    section = sleeve().slice(0.4).to_polygons()
    assert len(section) == 2
    wall = Polygon(section[0]).boundary.distance(Polygon(section[1]).boundary)
    assert wall > 1.35
    return {
        "free_mm": FREE,
        "installed_mm": INSTALLED,
        "preload_mm": round(FREE - INSTALLED, 3),
        "axial_travel_mm": 0.0,
        "od_mm": OD,
        "bore_mm": ID,
        "guide_diameter_checked_mm": GUIDE,
        "minimum_nominal_radial_gap_mm": round((ID - GUIDE) / 2, 4),
        "minimum_section_wall_mm": round(wall, 4),
        "flat_wall_mm": round(BED_FLAT - INNER, 4),
        "roof_span_mm": round(BRIDGE * 2, 4),
        "ideal_regular_gap_mm": [round(spring.gap(h), 4) for h in [FREE, INSTALLED]],
        "poses_checked": len(poses),
        "use": "Unprinted souvenir. The sleeve covers the liner. O-rings reopen the lobes.",
    }


if __name__ == "__main__":
    from .cover_print import main

    main()
