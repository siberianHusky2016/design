"""MildCountry family inputs. All sizes use the same motion equations."""

from dataclasses import dataclass
from math import cos, hypot, radians, sin, sqrt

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
        return self.rest - 7.6

    @property
    def lower_stop(self):
        """Stem contact with the trigger at full pull."""
        return self.pull(1) + 7.0

    @property
    def saddle(self):
        return self.pull(1) + 67.0


SIZES = {
    1: Design(1, "Red", 32.65, 16, 23.5, 19, 52, 56),
    2: Design(2, "Gold", 39.05, 19, 25, 24, 56, 62),
    3: Design(3, "Blue", 48.55, 23, 28, 26, 56, 70),
}
