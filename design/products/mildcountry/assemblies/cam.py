"""One silver-wire tabletop assembly for Red, Gold and Blue. Dimensions in mm."""

from dataclasses import dataclass
from functools import cached_property

from design.components.hardware import screw, wire
from design.components.joints.keyed import StemJoint
from design.components.joints.rail import DEFAULT_RAIL, RailFit
from design.core.geometry import pose
from design.products.mildcountry.parts import head, trigger, wires
from design.products.mildcountry.profiles import SIDES, WIDTH
from design.products.mildcountry.specs import HALF, Design

from .grip import grip_parts
from .head import head_parts

ACCENTS = {"Red": "#D52E43", "Gold": "#E7A41D", "Blue": "#008DC9"}
LANES = ((-1, "inner"), (1, "outer"))


@dataclass(frozen=True)
class MildCountry:
    """Select a size once and use it for geometry, motion, wires and print files."""

    spec: Design
    rail: RailFit = DEFAULT_RAIL

    @cached_property
    def joint(self):
        return StemJoint.for_spec(self.spec, center=WIDTH / 2)

    @property
    def title(self):
        # Preserve the existing project metadata of the Gold reference.
        version = " V2.3" if self.spec.size == 2 else ""
        return f"MildCountry{version} {self.spec.accent} {self.spec.size}"

    @property
    def colors(self):
        accent = self.spec.accent
        return {"Black": "#181A1D", "White": "#F7F7F4", accent: ACCENTS[accent]}

    @cached_property
    def grip(self):
        return grip_parts(self.spec, self.rail, self.colors)

    def build(self, gaps=head.NOMINAL):
        """Return the 13 printed parts. Part IDs are one-based throughout the kit."""
        return (
            *self.grip,
            *head_parts(self.spec, self.colors, gaps),
        )

    def hardware(self):
        return screw.fasteners(self.joint.head_seat, self.joint.nut_seat)

    def materials(self, number):
        if number == 3:
            return trigger.trigger_materials(self.rail)
        parts = self.build()
        if not 1 <= number <= len(parts):
            raise ValueError(f"Unknown print ID {number}")
        part = parts[number - 1]
        color = next(name for name, rgb in self.colors.items() if rgb == part.color)
        return [(part.name, color, part.solid)]

    def transforms(self, t, gaps=head.NOMINAL):
        """Apply trigger travel and lobe rotation to the same assembly used for print."""
        move = {"fixed": pose(), "slider": pose(y=self.spec.rest - self.spec.pull(t))}
        for h, group in LANES:
            move[group] = pose(x=-h * HALF, a=-h * t * self.spec.sweep) @ pose(
                x=h * HALF
            )
        return [move[p.group] @ p.matrix for p in self.build(gaps) + self.hardware()]

    def paths(self, t, frames=False, gaps=head.NOMINAL):
        inner, _, outer = head.stack(gaps)
        for sign, side in SIDES:
            for h, lane in LANES:
                route = wires.wire_path(
                    self.spec, t, sign, h, frames=frames, inner=inner, outer=outer
                )
                yield f"{side} {lane}", route

    def lines(self, t):
        paths = [(name + " wire", "#788995", wire.WIRE, p) for name, p in self.paths(t)]
        ring = head.ring_path(self.spec, t)
        for side, name in SIDES:
            for h, label in LANES:
                z = side * head.groove(h)
                path = [(h * (x - HALF), y, z) for x, y in ring]
                paths.append((f"{name} {label} return", "#963A1D", head.RING_D, path))
        return paths
