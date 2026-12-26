"""MildCountry family inputs. All sizes use the same motion equations."""

from dataclasses import dataclass, replace
from math import cos, hypot, radians, sin, sqrt

from scipy.optimize import brentq

from design.components.joints.keyed import StemJoint

VERSION = "2.5"
UPPER_REACH = 5.6
LOWER_REACH = 7.0
REST = StemJoint.universal().stop + UPPER_REACH
HALF = 7.3  # Half the axle pitch
EYE_X = 5.0


def polar(r, degrees):
    a = radians(degrees)
    return r * cos(a), r * sin(a)


@dataclass(frozen=True)
class Design:
    size: int
    accent: str
    radius: float
    grooves: int
    eye: float
    angle: float
    sweep: float
    rest: float

    def anchor(self, t):
        x, y = polar(self.eye, self.angle - t * self.sweep)
        return x - HALF, y

    @property
    def length(self):
        x, y = self.anchor(0)
        return hypot(x - EYE_X, y + self.rest)

    def pull(self, t):
        x, y = self.anchor(t)
        return sqrt(self.length**2 - (x - EYE_X) ** 2) - y

    @property
    def travel(self):
        return self.pull(1) - self.rest

    @property
    def upper_stop(self):
        """Bridge contact, measured down from the axle centers."""
        return self.rest - UPPER_REACH

    @property
    def lower_stop(self):
        """Stem contact with the trigger at full pull."""
        return self.pull(1) + LOWER_REACH

    @property
    def saddle(self):
        return self.pull(1) + 67.0


REFERENCE_SIZES = {
    1: Design(1, "Red", 32.65, 16, 23.5, 19, 52, 56),
    2: Design(2, "Gold", 39.05, 19, 25, 24, 56, 62),
    3: Design(3, "Blue", 48.55, 23, 28, 26, 56, 70),
}


def on_shared_bridge(reference):
    """Recover the original stroke at the new rest position.

    The radii, tread, pivot pitch, slot and sweep stay fixed. A small radial
    adjustment of the wire eye preserves the distance between trigger stops.
    Gold already uses this trigger position, so keep its eye exactly as drawn.
    """
    if reference.rest == REST:
        return reference
    cam = replace(reference, rest=REST)

    def error(eye):
        return replace(cam, eye=eye).travel - reference.travel

    radius = brentq(error, reference.eye - 0.1, reference.eye + 0.1)
    return replace(cam, eye=radius)


SIZES = {n: on_shared_bridge(reference) for n, reference in REFERENCE_SIZES.items()}
