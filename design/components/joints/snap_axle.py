"""Printed two-ended snap axle and the matching bearing and cap cutters.

Local Z follows the axle, measured from the center of the assembled bridge.
All dimensions are in millimeters. These parts are for tabletop models only.
"""

from dataclasses import dataclass
from math import sqrt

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
    bridge_clearance: float = 0.20  # radial, including the bed-facing flat
    bed_cut: float = 0.40
    entry: float = 0.25
    # Snap dimensions relative to the cap. Axle B also uses the outward
    # travel to locate its ring grooves at the far limit of cap movement.
    catch_clearance: float = 0.25  # axial travel past the cap's ledge
    hook_overlap: float = 0.33  # radial engagement after springback
    hook_land: float = 0.46
    tip_recess: float = 0.15
    split_width: float = 1.40
    squeeze_clearance: float = 0.10

    @property
    def shoulder(self):
        return self.face + self.plate - self.well_depth + self.catch_clearance

    @property
    def tip_end(self):
        return self.face + self.plate - self.tip_recess

    @property
    def squeeze(self):
        """Inward travel per hook to pass through the bore with clearance."""
        return self.hook_overlap + self.squeeze_clearance

    def split_root(self, h):
        stop = self.face + (self.seat if h == -1 else 0)
        return stop + self.split_width / 2 + 0.10

    @property
    def bed_radius(self):
        """Local -Y rests on the bed and points toward the thumb loop in use."""
        return self.shaft / 2 - self.bed_cut

    @property
    def bridge_bore(self):
        return self.shaft + 2 * self.bridge_clearance

    def _flat(self, body, allowance=0.0):
        return body.trim_by_plane((0, 1, 0), -self.bed_radius - allowance)

    def bridge_tool(self, h):
        """D-shaped shaft guide with a keyed, chamfered collar pocket.

        In these coordinates the lip of the collar recess is at Z=0 and
        +Z goes into the bridge. Match the entry slope on the flat too.
        """
        r = self.bridge_bore / 2
        t = self.collar / 2 + self.bridge_clearance
        e = self.entry
        d = self.collar_depth
        length = 2 * self.bridge_half + 1
        core = turn(
            [
                (0, -1),
                (t + e, -1),
                (t + e, 0),
                (t, e),
                (t, d),
                (r + e, d),
                (r, d + e),
                (r, length),
                (0, length),
            ]
        )
        tool = self._flat(core, self.bridge_clearance)
        # The outer chamfer catches a small misalignment at insertion.
        ramp = core.trim_by_plane((0, 0, -1), -e)
        ramp = ramp.trim_by_plane(
            (0, 1, -1), -(self.bed_radius + self.bridge_clearance + e) / sqrt(2)
        )
        return (tool + ramp).transform(pose(side=-h)[:3])

    def groove(self, h):
        """A (-1) returns the inner lobe. B (+1) returns the outer lobe."""
        if h not in (-1, 1):
            raise ValueError("Axle must be A (-1) or B (+1)")
        if h == -1:
            return self.bridge_half + self.groove_offset
        # The outer lobe can follow the cap out to the snap shoulder.
        # Mirror the inner stud's working range at that extreme.
        return self.face + self.catch_clearance - self.groove_offset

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
        # Ease both shaft-to-collar transitions and bevel the leading rim.
        # The square portion on the leading face still seats in the bridge.
        z = floor - self.collar_depth
        outer = self.collar / 2
        collar = turn(
            [
                (0, z - 0.20),
                (radius - 0.03, z - 0.20),
                (radius + 0.035, z - 0.09),
                (radius + 0.10, z - 0.03),
                (radius + 0.18, z),
                (outer - 0.20, z),
                (outer, z + 0.20),
                (outer, floor - 0.10),
                (radius + 0.15, floor - 0.10),
                (radius + 0.04, floor - 0.06),
                (radius - 0.03, floor + 0.04),
                (0, floor + 0.04),
            ]
        )
        rod += collar.transform(pose(side=h)[:3])
        # A single continuous land runs through *both* grooves and collar.
        # The collar key keeps the flat clear of the wrap on each return.
        rod = self._flat(rod)

        lip = self.shoulder
        end = self.tip_end
        stem_radius = self.cap_hole / 2 - 0.2
        lip_radius = self.cap_hole / 2 + self.hook_overlap
        # Square trailing face for retention, short cylindrical land for
        # printing, then a 23.2 degree ramp toward the recess opening.
        tip = turn(
            [
                (0, stop - 0.04),
                (stem_radius, stop - 0.04),
                (stem_radius, lip),
                (lip_radius, lip),
                (lip_radius, lip + self.hook_land),
                (self.cap_hole / 2 - 0.33, end),
                (0, end),
            ]
        )
        # Each relaxed hook is an offset circular segment. When squeezed,
        # both centers line up with the bore, including the transverse edges.
        relief = post(self.cap_hole - 2 * self.squeeze_clearance, 10, stop - 0.1)
        tip ^= relief.translate((self.squeeze, 0, 0)) + relief.translate(
            (-self.squeeze, 0, 0)
        )
        root_z = self.split_root(h)
        split = md.Manifold.cube((self.split_width, 7, 11), True).translate(
            (0, 0, root_z + 5.5)
        )
        root = post(self.split_width, 7, -3.5).rotate((90, 0, 0))
        split += root.translate((0, 0, root_z))
        half = self.split_width / 2
        flare = Polygon(
            [(-half, lip), (half, lip), (1.10, end + 0.10), (-1.10, end + 0.10)]
        )
        split += prism(flare, 8, -4).rotate((90, 0, 0))
        for side in (-1, 1):
            rod += (tip - split).transform(pose(side=side)[:3])
        return rod
