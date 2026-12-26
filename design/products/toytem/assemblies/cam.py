"""One Toytem assembly for printing, motion and fit checks."""

from dataclasses import dataclass
from functools import cached_property

import numpy as np

from design.components.hardware.screw import SCREW_LENGTH
from design.products.toytem.interfaces import (
    BASE,
    BLACK,
    GAP,
    MAX_TILT,
    PIVOT_Y,
    RADIUS,
    RAIL_X,
    RING,
    ROWS,
    SIDE,
    STEEL,
    STROKE,
    THICK,
    WHITE,
)
from design.products.toytem.motion import (
    angles,
    rocker,
    tilt_limit,
)
from design.products.toytem.parts.axle import (
    FLUSH,
    AxleSpec,
    fastener,
    nut_cap,
    sleeve,
)
from design.products.toytem.parts.geometry import (
    level,
    mirrored,
    rot,
    yz,
)
from design.products.toytem.parts.trigger import (
    pivot_pin,
)

from ..parts import frame as chassis
from ..parts import keyed_trigger, lines
from ..parts import lobe as rotor
from ..parts import spring as springs
from ..specs import VERSION, Size


@dataclass(frozen=True)
class Toytem:
    spec: Size
    axle_spec: AxleSpec = FLUSH
    sized_ids = frozenset(range(8, 12))

    spring_spec = springs.STRONG
    grip = keyed_trigger

    @property
    def shared_ids(self):
        return frozenset(range(1, len(self._print_parts) + 1)) - self.sized_ids

    covers = ((True, "Plain screw cover"),)
    logo_part = 3
    trigger_screw_count = 1
    version = VERSION

    @property
    def cap_color(self):
        return self.spec.color

    @property
    def title(self):
        return f"Toytem {self.spec.name} {self.spec.size} V{self.version}"

    @property
    def clock_deg(self):
        """Orientation of both keyed seats. Spring preload is independent."""
        return self.spec.clock_deg

    def lobe(self, hand):
        return rotor.lobe(self.spec, hand, self.spring_spec)

    def lobe_profile(self):
        return rotor.lobe_profile(self.spec, self.spring_spec)

    def spring(self, deg):
        shape = springs.spring(deg, self.spring_spec)
        return shape.rotate((0, 0, self.clock_deg)) if self.clock_deg else shape

    def crimp_spacing(self, lane):
        return lines.crimp_spacing(lane)

    def pair_span(self, t, tilt, side):
        pts = np.asarray(self.lobe_profile().exterior.coords)
        return sum(-np.min((pts @ rot(a).T)[:, 0]) for a in angles(t, tilt, side))

    frame_spec = chassis.REINFORCED

    def frame(self):
        return chassis.frame(self.frame_spec)

    def stem_trim(self, layers=chassis.TRIM_LAYERS):
        return chassis.stem_trim(layers, profile=self.frame_spec)

    def logo_base(self):

        return self.grip.wing(False) - self.logo_inlay()

    def logo_inlay(self):

        return self.grip.rear_inlay()

    def printed_wing(self, front):

        return self.grip.printable(front)

    stem_masks = staticmethod(chassis.stem_masks)
    route = staticmethod(lines.route)
    angles = staticmethod(angles)
    STROKE = STROKE
    MAX_TILT = MAX_TILT
    RADIUS = RADIUS
    PIVOT_Y = PIVOT_Y

    def print_parts(self):
        """Provide an independent list and reuse the immutable print solids."""
        return list(self._print_parts)

    @cached_property
    def _print_parts(self):
        from ..parts.spring import printable

        jobs = [
            ("Frame", self.frame().rotate((0, -90, 0))),
            ("Trigger face", self.printed_wing(True)),
            (
                "Trigger back with logo",
                self.printed_wing(False),
            ),
            ("Axle sleeve", sleeve(self.axle_spec).rotate((180, 0, 0))),
            ("Nut cap", nut_cap(self.axle_spec).rotate((180, 0, 0))),
        ]
        out = [
            (name, "black" if i < 3 else "white", level(solid), i == 0)
            for i, (name, solid) in enumerate(jobs)
        ]
        out.extend(
            (f"{label} spring", "white", printable(side, self.spring_spec), False)
            for side, label in SIDE
        )
        for side, label in SIDE:
            for hand, row in ROWS:
                blank = mirrored(self.lobe(hand), z=side)
                if side > 0:
                    blank = blank.rotate((180, 0, 0))
                out.append((f"{label} {row} lobe", "white", level(blank), False))
        out.extend(
            (
                f"Spare {label.lower()} spring",
                "white",
                printable(side, self.spring_spec),
                False,
            )
            for side, label in SIDE
        )
        out.extend(
            (f"{label} pivot pin", "black", level(pivot_pin()), False)
            for _, label in SIDE
        )
        out.extend(
            (name, "black", self.grip.cover_print(self.grip.cover(front), front), False)
            for front, name in self.covers
        )
        return tuple(out)

    def rigid(self, t, gaps=(GAP,) * 8, tilt=0):
        from ..parts.spring import PRELOAD

        # Eight running gaps share 0.8 mm. The complete sleeve can float across
        # the frame when gravity collects all play at a single interface.
        assert len(gaps) == 8 and min(gaps) >= 0 and np.isclose(sum(gaps), 8 * GAP)
        shift = (0, 0, sum(gaps[:4]) - 4 * GAP)
        assert 0 <= t <= 1 and abs(tilt) <= tilt_limit(t) + 1e-6
        parts = [
            ("Frame", BLACK, self.frame(), (0, 0, 0)),
            ("Trigger face", BLACK, rocker(self.grip.wing(True), t, tilt), (27, 0, 0)),
            (
                "Trigger back",
                BLACK,
                rocker(self.grip.wing(False), t, tilt),
                (-27, 0, 0),
            ),
            ("Axle sleeve", WHITE, sleeve(self.axle_spec).translate(shift), (0, 0, 88)),
            ("Nut cap", WHITE, nut_cap(self.axle_spec).translate(shift), (0, 0, -53)),
        ]
        for idx, (side, label) in enumerate(SIDE):
            a, b, c, _ = gaps[4 * idx : 4 * idx + 4]
            v = BASE + a + THICK + b
            pair = angles(t, tilt, side)
            spiral = self.spring(PRELOAD + sum(pair)).rotate((0, 0, pair[1]))
            parts.append(
                (
                    "Spring · " + label,
                    WHITE,
                    mirrored(spiral, z=side).translate((0, 0, side * v)),
                    (0, 0, 25 * side),
                )
            )
            for j, (hand, row) in enumerate(ROWS):
                z = (BASE + a, v + RING + c)[j]
                shape = mirrored(self.lobe(hand), z=side).rotate((0, 0, hand * pair[j]))
                parts.append(
                    (
                        f"{label} {row} lobe",
                        WHITE,
                        shape.translate((0, 0, side * z)),
                        (0, 0, (12 + 26 * j) * side),
                    )
                )
        bolt, nut = fastener(
            SCREW_LENGTH, self.axle_spec.head_seat, self.axle_spec.nut_seat
        )
        parts += [
            ("Axle screw", STEEL, bolt.translate(shift), (0, 0, 145)),
            ("Axle nut", STEEL, nut.translate(shift), (0, 0, -65)),
        ]
        bolt, nut = self.grip.hardware()
        for name, solid, sign in (("screw", bolt, 1), ("nut", nut, -1)):
            parts.append(
                (f"trigger {name}", STEEL, rocker(solid, t, tilt), (sign * 46, 0, 0))
            )
        for side, label in SIDE:
            pin = yz(pivot_pin()).translate((RAIL_X, PIVOT_Y, side * RADIUS))
            parts.append(
                (label + " pivot pin", BLACK, rocker(pin, t, tilt), (16 * side, 0, 0))
            )
        for front, name in self.covers:
            parts.append(
                (
                    name,
                    self.cap_color,
                    rocker(self.grip.cover(front), t, tilt),
                    (58 if front else -58, 0, 0),
                )
            )
        return parts

    def assembly(self, t=0, tilt=0):
        from ..parts.lines import parts

        return self.rigid(t, tilt=tilt) + list(parts(t, tilt))
