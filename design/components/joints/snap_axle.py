"""Printed two-ended snap axle and the matching bearing and cap cutters.

Local Z follows the axle, measured from the center of the assembled bridge.
All dimensions are in millimeters. These parts are for tabletop models only.
"""

from dataclasses import dataclass

import manifold3d as md
from shapely import Polygon

from design.core.geometry import pose, post, prism, turn


@dataclass(frozen=True)
class SnapAxleFit:
    """Common dimensions used by the axle, cap, bridge, lobe and return ring."""

    bridge_half: float
    face: float
    plate: float
    seat: float = 1.2
    shaft: float = 5.8
    boss: float = 8.4
    radial_clearance: float = 0.15
    lobe_clearance: float = 0.20
    slot_clearance: float = 0.65
    collar: float = 7.6
    collar_depth: float = 1.15
    cap_hole: float = 4.5
    cap_well: float = 6.8
    well_depth: float = 2.4
    groove_depth: float = 0.2
    groove_offset: float = 3.0

    def groove(self, h):
        """A (-1) returns the inner lobe. B (+1) returns the outer lobe."""
        if h not in (-1, 1):
            raise ValueError("Axle must be A (-1) or B (+1)")
        return (
            self.bridge_half + self.groove_offset
            if h == -1
            else self.face - self.groove_offset
        )

    @property
    def lobe_bore(self):
        return round(self.shaft + 2 * self.lobe_clearance, 8)

    @property
    def slot_radius(self):
        return round(self.shaft / 2 + self.slot_clearance, 8)

    @property
    def groove_diameter(self):
        return round(self.shaft - 2 * self.groove_depth, 8)

    def bearing_pocket(self):
        """Subtract at the bridge or cap face, with the pocket running into +Z."""
        diameter = round(self.boss + 2 * self.radial_clearance, 8)
        return post(diameter, self.seat) + md.Manifold.cylinder(
            0.15, diameter / 2 + 0.15, diameter / 2, 64
        )

    def cut_cap(self, solid, x):
        """Cut the through hole and the catch ledge at the outside rim."""
        solid -= post(self.cap_hole, self.plate + 1, -0.5).translate((x, 0, 0))
        return solid - post(self.cap_well, self.well_depth + 1, -1).translate((x, 0, 0))

    def axle(self, h):
        groove = self.groove(h)
        stop = self.face + (self.seat if h == -1 else 0)
        radius = self.shaft / 2
        profile = [(0, -stop), (radius, -stop)]
        # Blend the two sides of each 1.4 mm groove into the straight shaft.
        for z in (-groove, groove):
            profile.extend(
                (radius - self.groove_depth * fraction, z + dz)
                for dz, fraction in (
                    (-0.70, 0),
                    (-0.61, 0.2),
                    (-0.49, 0.8),
                    (-0.37, 1),
                    (0.37, 1),
                    (0.49, 0.8),
                    (0.61, 0.2),
                    (0.70, 0),
                )
            )
        rod = turn([*profile, (radius, stop), (0, stop)])
        floor = self.bridge_half - (self.seat if h == 1 else 0)
        collar = post(self.collar, self.collar_depth - 0.1, floor - self.collar_depth)
        rod += collar.transform(pose(side=h)[:3])

        lip = self.face + self.plate - self.well_depth + 0.1
        end = self.face + self.plate - 0.3
        stem_radius = self.cap_hole / 2 - 0.2
        lip_radius = self.cap_hole / 2 + 0.25
        tip = turn(
            [
                (0, stop - 0.04),
                (stem_radius, stop - 0.04),
                (stem_radius, lip),
                (lip_radius, lip),
                (lip_radius, lip + 0.38),
                (1.96, end),
                (0, end),
            ]
        )
        relief = post(4.30, 10, stop - 0.1)
        tip ^= relief.translate((0.35, 0, 0)) + relief.translate((-0.35, 0, 0))
        split = md.Manifold.cube((1.25, 7, 11), True).translate((0, 0, stop + 6.25))
        root = post(1.25, 7, -3.5).rotate((90, 0, 0))
        split += root.translate((0, 0, stop + 0.75))
        flare = Polygon(
            [(-0.625, lip), (0.625, lip), (1.02, end + 0.10), (-1.02, end + 0.10)]
        )
        split += prism(flare, 8, -4).rotate((90, 0, 0))
        for side in (-1, 1):
            rod += (tip - split).transform(pose(side=side)[:3])
        return rod
