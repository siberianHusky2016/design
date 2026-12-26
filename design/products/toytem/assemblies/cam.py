"""One Toytem assembly for printing, motion and fit checks."""

from dataclasses import dataclass
from functools import cached_property

import numpy as np

from design.components.hardware.screw import SCREW_LENGTH
from design.products.toytem.interfaces import (
    BASE,
    BLACK,
    BOLT_Y,
    BOLT_Z,
    GAP,
    MAX_TILT,
    PIVOT_Y,
    RADIUS,
    RAIL_X,
    RING,
    ROWS,
    SEAT,
    SHORT_SEAT,
    SIDE,
    STEEL,
    STROKE,
    THICK,
    TRIGGER_SCREW,
    WHITE,
)
from design.products.toytem.motion import (
    angles,
    rocker,
    tilt_limit,
)
from design.products.toytem.parts.axle import (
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
    cover,
    cover_print,
    pivot_pin,
    wing,
)

from ..parts import frame as chassis
from ..parts import lines, trigger
from ..parts import lobe as rotor
from ..parts import spring as springs
from ..specs import VERSION, Size


@dataclass(frozen=True)
class Toytem:
    spec: Size
    sized_ids = frozenset(range(8, 12))
    shared_ids = frozenset(range(1, 18)) - sized_ids

    @property
    def title(self):
        return f"Toytem {self.spec.name} {self.spec.size} V{VERSION}"

    @property
    def clock_deg(self):
        """Orientation of both keyed seats. Spring preload is independent."""
        return self.spec.clock_deg

    def lobe(self, hand):
        return rotor.lobe(self.spec, hand)

    def lobe_profile(self):
        return rotor.lobe_profile(self.spec)

    def spring(self, deg):
        shape = springs.spring(deg)
        return shape.rotate((0, 0, self.clock_deg)) if self.clock_deg else shape

    def crimp_spacing(self, lane):
        return lines.crimp_spacing(lane)

    def pair_span(self, t, tilt, side):
        pts = np.asarray(self.lobe_profile().exterior.coords)
        return sum(-np.min((pts @ rot(a).T)[:, 0]) for a in angles(t, tilt, side))

    frame = staticmethod(chassis.frame)
    stem_trim = staticmethod(chassis.stem_trim)
    stem_masks = staticmethod(chassis.stem_masks)
    cover_base = staticmethod(trigger.cover_base)
    logo_inlay = staticmethod(trigger.logo_inlay)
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
            ("Trigger face", wing(True).rotate((0, -90, 0))),
            ("Trigger back", wing(False).rotate((0, 90, 0))),
            ("Axle sleeve", sleeve().rotate((180, 0, 0))),
            ("Nut cap", nut_cap().rotate((180, 0, 0))),
        ]
        out = [
            (name, "black" if i < 3 else "white", level(solid), i == 0)
            for i, (name, solid) in enumerate(jobs)
        ]
        out.extend(
            (f"{label} spring", "white", printable(side), False) for side, label in SIDE
        )
        for side, label in SIDE:
            for hand, row in ROWS:
                blank = mirrored(self.lobe(hand), z=side)
                if side > 0:
                    blank = blank.rotate((180, 0, 0))
                out.append((f"{label} {row} lobe", "white", level(blank), False))
        out.extend(
            (f"Spare {label.lower()} spring", "white", printable(side), False)
            for side, label in SIDE
        )
        out.extend(
            (f"{label} pivot pin", "black", level(pivot_pin()), False)
            for _, label in SIDE
        )
        out.extend(
            (name, "black", cover_print(cover(front), front), False)
            for front, name in [
                (True, "Trigger logo cover"),
                (False, "Trigger nut cover"),
            ]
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
            ("Trigger face", BLACK, rocker(wing(True), t, tilt), (27, 0, 0)),
            ("Trigger back", BLACK, rocker(wing(False), t, tilt), (-27, 0, 0)),
            ("Axle sleeve", WHITE, sleeve().translate(shift), (0, 0, 88)),
            ("Nut cap", WHITE, nut_cap().translate(shift), (0, 0, -53)),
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
        bolt, nut = fastener(SCREW_LENGTH, SEAT)
        parts += [
            ("Axle screw", STEEL, bolt.translate(shift), (0, 0, 145)),
            ("Axle nut", STEEL, nut.translate(shift), (0, 0, -65)),
        ]
        for side, label in SIDE:
            bolt, nut = fastener(TRIGGER_SCREW, SHORT_SEAT)
            for name, solid, s in (("screw", bolt, 1), ("nut", nut, -1)):
                parts.append(
                    (
                        f"{label} trigger {name}",
                        STEEL,
                        rocker(
                            yz(solid).translate((RAIL_X, BOLT_Y, side * BOLT_Z)),
                            t,
                            tilt,
                        ),
                        (s * 46, 0, 0),
                    )
                )
            pin = yz(pivot_pin()).translate((RAIL_X, PIVOT_Y, side * RADIUS))
            parts.append(
                (label + " pivot pin", BLACK, rocker(pin, t, tilt), (16 * side, 0, 0))
            )
        for front, name in [(True, "Trigger logo cover"), (False, "Trigger nut cover")]:
            parts.append(
                (
                    name,
                    BLACK,
                    rocker(cover(front), t, tilt),
                    (58 if front else -58, 0, 0),
                )
            )
        return parts

    def assembly(self, t=0, tilt=0):
        from ..parts.lines import parts

        return self.rigid(t, tilt=tilt) + list(parts(t, tilt))
