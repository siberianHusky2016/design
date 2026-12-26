"""Common keyed pilot, socket and captive #6-32 fastener. Dimensions in mm.

Stations increase down the stem from the axle centerline, opposite local +Y.
The socket uses bridge coordinates. The pilot uses stem coordinates.
"""

from dataclasses import dataclass

import manifold3d as md
import numpy as np
from shapely import Polygon, affinity

from design.components.hardware.screw import NUT_H, SCREW_LENGTH
from design.core.geometry import circle, prism


def along_y(profile, top, bottom, center):
    """Extrude an XZ section from top to bottom, centered on Z = center."""
    return prism(profile, top - bottom).rotate((90, 0, 0)).translate((0, top, center))


def _key(radius):
    """One clipped corner keeps the engraving and trigger faces aligned."""
    core = Polygon(
        [(-2.55, -2.0), (-2.55, 2.0), (1.25, 2.0), (2.55, 0.7), (2.55, -2.0)]
    )
    return np.asarray(core.buffer(radius, quad_segs=16).exterior.coords[:-1])


def _blend(radius):
    """Quarter circle, tangent to both the shoulder and the long shank."""
    for t in np.linspace(0, np.pi / 2, 11):
        yield radius * (1 - np.cos(t)), radius * (1 - np.sin(t))


@dataclass(frozen=True)
class StemJoint:
    """Locate both mating solids and the fastener from the two trigger stops."""

    stop: float
    shoulder: float
    head_seat: float
    length: float
    center: float
    fit: float = 0.15
    tip_gap: float = 0.40
    root: float = 0.50
    passage: float = 4.10
    tunnel: float = 7.50
    nut_slot: float = 8.35
    slot_height: float = 3.30

    # A seated screw extends 0.8 mm past the nut. Leave another 2.6 mm
    # behind its tip for variation in the length of the uncut screw.
    seat_span = SCREW_LENGTH - NUT_H - 0.8
    tip_relief = 2.6

    @classmethod
    def for_spec(cls, spec, center=5.2):
        # Start with the full 5.1 mm pilot and a 1.9 mm seat web. Longer
        # travel may put the nut in the slider's path. Move both seats by
        # the same amount, shortening only the end of the pilot and socket.
        seat = spec.upper_stop - 7.4
        shift = max(0.0, spec.lower_stop + 0.6 - (seat + cls.seat_span))
        length = 5.1 - shift
        if length <= 0.5 + 0.4:
            raise ValueError(
                "The pilot needs a straight section between root and bevel"
            )
        return cls(spec.upper_stop, spec.lower_stop, seat + shift, length, center)

    @property
    def nut_seat(self):
        return self.head_seat + self.seat_span

    @property
    def tip_depth(self):
        return self.head_seat + (SCREW_LENGTH + self.tip_relief)

    def _loft(self, levels):
        """Loft clockwise XZ contours along +Y, matching indices between rings."""
        rings = []
        for height, radius in levels:
            x, z = _key(radius).T
            rings.append(
                np.column_stack(
                    [x, np.full(len(x), height - self.stop), z + self.center]
                )
            )
        indices = np.arange(len(rings) * len(x)).reshape(len(rings), -1)
        following = np.roll(indices, -1, axis=1)
        p, q, r, s = indices[:-1], following[:-1], following[1:], indices[1:]
        walls = np.stack([p, q, r, p, r, s], axis=-1).reshape(-1, 3)
        fan = np.arange(1, len(x) - 1)
        caps = np.c_[fan * 0, fan, fan + 1]
        faces = np.vstack([walls, caps[:, ::-1], caps + indices[-1, 0]])
        solid = md.Manifold(md.Mesh64(np.vstack(rings), faces.astype("u8")))
        assert solid.status() == md.Error.NoError and solid.volume() > 0
        return solid

    def tongue(self):
        levels = [(-0.25, 1 + self.root)]
        levels.extend((y, 1 + r) for y, r in _blend(self.root))
        levels.extend([(self.length - 0.4, 1), (self.length, 0.6)])
        return self._loft(levels) - self.rail_bore()

    def socket(self):
        relief = self.root + 0.10
        levels = [(-1, 1 + self.fit + relief)]
        levels.extend((y, 1 + self.fit + r) for y, r in _blend(relief))
        levels.append((self.length + self.tip_gap, 1 + self.fit))
        # Transform from the stem bed pose to the bridge bed pose.
        mat = np.array([[0, 0, -1, self.center], [0, 1, 0, 0], [1, 0, 0, 0]])
        return self._loft(levels).transform(mat).translate((0, 0, self.center))

    def bore(self, diameter, start, end, *, edge=False):
        """Shorten the unsupported roof of a horizontal hole with 45° tangents."""
        r = diameter / 2
        top = r + 0.27
        flat = 2**0.5 * r - top
        roof = Polygon(
            [
                (-r / 2**0.5, r / 2**0.5),
                (-flat, top),
                (flat, top),
                (r / 2**0.5, r / 2**0.5),
            ]
        )
        profile = roof | circle(diameter)
        if edge:  # Local -X faces up when the grip prints on its long edge.
            profile = affinity.rotate(profile, 90, origin=(0, 0))
        return along_y(profile, -start, -end, self.center)

    def rail_bore(self):
        return self.bore(
            self.passage, self.stop - self.length - 1, self.tip_depth, edge=True
        )

    def nut_trap(self):
        """Provide a rear entrance and a closed hexagonal seat."""
        half = self.nut_slot / 2
        tip = self.nut_slot / np.sqrt(3)
        outline = Polygon(
            [(-half, -8), (-half, tip / 2), (0, tip), (half, tip / 2), (half, -8)]
        )
        return along_y(
            outline, -self.nut_seat, -self.nut_seat - self.slot_height, self.center
        )
