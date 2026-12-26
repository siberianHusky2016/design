"""Matching profiles for a round-corner rail and its keyed slider, in mm."""

from dataclasses import dataclass

from shapely import box


@dataclass(frozen=True)
class RailFit:
    """The guide projects into the keyway with clearance on three faces."""

    width: float = 9.0
    clearance: float = 0.25
    keyway_width: float = 3.0
    keyway_depth: float = 1.0
    key_clearance: float = 0.20
    corner_radius: float = 3.2

    def __post_init__(self):
        if not 0 < self.corner_radius < self.width / 2:
            raise ValueError(
                "The rail needs a positive straight section between corners"
            )
        if not 0 < self.clearance < self.keyway_depth < self.width / 2:
            raise ValueError("The slider rib must enter the keyway")
        if not 0 < self.key_clearance * 2 < self.keyway_width < self.width:
            raise ValueError("The rib must fit between both keyway walls")

    @property
    def opening_width(self):
        return self.width + 2 * self.clearance

    @property
    def rib_width(self):
        return self.keyway_width - 2 * self.key_clearance

    def _profile(self, offset, cut_width):
        # Grow the corners concentrically. A smaller notch in the subtractive
        # tool leaves a solid rib in the slider, opposite the rail's keyway.
        half = round(self.width / 2 - self.corner_radius, 8)
        profile = box(-half, -half, half, half).buffer(
            self.corner_radius + offset, quad_segs=18
        )
        back = -self.width / 2 - offset
        return profile - box(
            -cut_width / 2, back - 0.5, cut_width / 2, back + self.keyway_depth
        )

    def stem_outline(self):
        return self._profile(0, self.keyway_width)

    def trigger_opening(self):
        return self._profile(self.clearance, self.rib_width)


DEFAULT_RAIL = RailFit()
