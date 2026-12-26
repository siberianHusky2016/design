"""Measure the two full-depth axle seats and the narrower connecting web."""

import numpy as np
from shapely import Polygon

from design.products.mildcountry.parts import head


def check(cam):
    """Use the finished solid, including the axle A bearing pocket."""
    parts = cam.build()
    cap = parts[6].solid
    assert cap is parts[10].solid
    # Probe around the entire rim so a waist cut cannot nick either ledge.
    for axis in (-head.HALF, head.HALF):
        for angle in np.linspace(0, 2 * np.pi, 32, endpoint=False):
            for radius, floor in ((3.0, 2.4), (3.8, 0.0), (5.0, 0.5)):
                x, y = axis + radius * np.cos(angle), radius * np.sin(angle)
                hits = cap.ray_cast((x, y, -1), (x, y, 9))
                top = 6.8 if axis < 0 and radius < 4.35 else 8.0
                assert np.allclose(
                    [p.position[2] for p in hits], (floor, top), atol=0.01
                )

    # V2.4 had a 12.4 x 6.8 mm connecting section. Keep the new waist
    # centered in the 8 mm thickness and blend it into both ends.
    across = cap.rotate((0, -90, 0))
    (center,) = map(Polygon, across.slice(0).to_polygons())
    assert np.allclose(center.bounds, (-5.6, -2.9, -2.4, 2.9))
    assert center.area > 18.0
    for sign in (-1, 1):
        areas = [across.slice(sign * x).area() for x in np.linspace(0, 2.6, 27)]
        assert np.all(np.diff(areas) > 0)
    assert cap.volume() < 0.75 * 2051.20
    print(
        f"End plate: 5.8 × 3.2 mm waist, {center.area:.2f} mm² center, {cap.volume():.1f} mm³ total."
    )
