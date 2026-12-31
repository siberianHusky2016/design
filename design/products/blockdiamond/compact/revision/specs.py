"""Study 12 head sizes. Distances in mm and rotations in degrees.

The common trigger stop is the measured Blue CAD stroke. Keep the four
ports in the frame and the two marking gauges fixed. For each smaller head
choose a bore X and angle that leave room for its tread and slot, then solve
for the bore Y, upper crimp distance and sweep. The three targets are Blue's
A and B marks and its full cable payout. C follows from the same blank.
The extra precision below keeps that agreement testable in the motion sweep.
"""

from dataclasses import asdict, dataclass, replace

from .. import cam


@dataclass(frozen=True)
class Size(cam.Spec):
    """The two span limits, working profile and wire entry belong to the lobe."""

    closed_span: float
    contact_power: float | None = None  # None retains the original logarithmic profile.
    straight_ports: bool = False


BLUE = Size(**asdict(cam.SIZES["blue"]), closed_span=27.387)
STROKE = 11.935980896194529
SIZES = {
    "red": replace(
        Size(
            **asdict(cam.SIZES["red"]),
            closed_span=21.658,
            contact_power=2.30,
            straight_ports=True,
        ),
        eye_x=10.74,
        eye_y=1.3621537480472834,
        port=68.5,
        upper=9.009637098524147,
        sweep=46.550794836515735,
        arm=13.25,
        clock=-53.70724219191212,
    ),
    "orange": replace(
        Size(**asdict(cam.SIZES["orange"]), closed_span=24.388, contact_power=2.00),
        eye_x=11.80,
        eye_y=1.0855301513682432,
        port=57.0,
        upper=9.003852946383933,
        sweep=43.402612145206454,
        arm=12.65,
        clock=-55.880163579019644,
    ),
    "blue": BLUE,
}
