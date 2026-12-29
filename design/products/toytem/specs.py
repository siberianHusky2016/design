"""One entry per Toytem. Sizes are catalog labels, not geometric scale factors.

The tuples describe the left outline at rest. The cable interface, bearing
stack and spring blanks are invariant. Span values are visual references.
"""

from dataclasses import dataclass

VERSION = "5.4.3"

# Service numbers 12 and 13 identified duplicate springs in early kits.
# Keep the original numbers for the two pins and screw plug.
PRINT_IDS = (*range(1, 12), 14, 15, 16)
SPRING_IDS = (6, 7)

Point2 = tuple[float, float]


@dataclass(frozen=True)
class Size:
    size: str
    name: str
    color: str
    reference_mm: tuple[float, float]
    arc: tuple[Point2, ...]
    heel: tuple[Point2, ...]
    window: tuple[float, float, float, float]
    holes: tuple[tuple[float, float, float], ...]
    clock_deg: float = 0.0
    # (arc control index, Y increase in mm) for the wider V5 return spring.
    nose_rise: tuple[tuple[int, float], ...] = ()

    def __post_init__(self):
        if self.arc[-1] != self.heel[0] or self.heel[-1] != self.arc[0]:
            raise ValueError("The lobe curves must form one closed outline.")
        if not 0 < self.reference_mm[0] < self.reference_mm[1]:
            raise ValueError("Expected a positive, increasing reference span.")
        if self.window[-1] <= 0 or any(r <= 0 for _, _, r in self.holes):
            raise ValueError("The lightening holes need positive radii.")


# Define each working arc from its widest point to the heel.
# On Red the two curves meet 2.2 mm below the axle, between Blue and
# Orange. The upper arc keeps the original closed span and spring inset.
RED = Size(
    "1.50",
    "Red",
    "#D92E34",
    (31.6, 52.2),
    (
        (-26.1, -2.20),
        (-25.95, -0.60),
        (-25.40, 1.72),
        (-24.0, 4.45),
        (-21.65, 6.90),
        (-18.20, 9.05),
        (-13.1, 11.57),
        (-7.45, 13.93),
        (-2.5, 14.15),
        (1.7, 13.28),
    ),
    (
        (1.7, 13.28),
        (7.0, 11.85),
        (12.3, 10.15),
        (14.3, 8.8),
        (16.7, 3.5),
        (17, -3.6),
        (15.2, -8.0),
        (10, -11.15),
        (4.5, -12.15),
        (-2.0, -10.55),
        (-10, -10.6),
        (-17.4, -10.45),
        (-20.6, -9.75),
        (-23.4, -8.16),
        (-25.25, -5.55),
        (-25.95, -3.70),
        (-26.1, -2.20),
    ),
    (-16.6, -13.5, -4.0, 3.05),
    ((-7.7, 6.65, 3.22), (9.7, 4.1, 2.54)),
    # Add material over the spring pocket beside the final groove.
    nose_rise=((-2, 0.40), (-1, 0.40)),
)

# The 1.25 uses a custom blue accent in place of the commercial green.
# Blue has space for the same pull holes by bringing the nose forward.
# Clock the spring on the lobes, not on the plate, to keep it inside the head.
BLUE = Size(
    "1.25",
    "Blue",
    "#1854CC",
    (25.7, 42.3),
    (
        (-21.15, -2.65),
        (-21.105, -0.55),
        (-21.02, 0.7),
        (-20.840, 2.55),
        (-20.38, 4.30),
        (-19.43, 5.48),
        (-17.5, 6.67),
        (-13.95, 8.65),
        (-9.80, 10.21),
        (-5.0, 10.98),
        (0.0, 11.46),
    ),
    (
        (0.0, 11.46),
        (5.5, 11.25),
        (9.6, 10.30),
        (12.9, 8.45),
        (14.16, 3.2),
        (13.9, -3.7),
        (11.8, -7.25),
        (6.0, -9.3),
        (-1.0, -9.45),
        (-8.0, -9.1),
        (-17.5, -8.85),
        (-20.05, -7.45),
        (-21.15, -2.65),
    ),
    (-16.6, -15.35, -3.7, 1.92),
    ((-7.25, 5.05, 2.05), (7.55, 2.0, 1.97)),
    251.5,
    # Keep the expanded spiral inside the working nose at maximum tilt.
    nose_rise=((-4, 0.48), (-3, 0.48)),
)

# Round the Orange nose away from the common guide at the end of the stroke.
ORANGE = Size(
    "1.80",
    "Orange",
    "#F47823",
    (39.7, 64.2),
    (
        (-32.1, -1.75),
        (-31.58, 1.20),
        (-29.7, 5.25),
        (-26.9, 8.5),
        (-22.7, 11.15),
        (-17.5, 13.9),
        (-11.1, 16.55),
        (-5.0, 17.30),
        (2.0, 16.27),
    ),
    (
        (2.0, 16.27),
        (8.5, 14.65),
        (15.08, 12.0),
        (18.0, 9.92),
        (20.17, 4.1),
        (20.61, -4.2),
        (18.50, -9.7),
        (12.0, -13.5),
        (5.0, -14.9),
        (-3.0, -13.0),
        (-11.0, -12.9),
        (-21.25, -12.75),
        (-25.0, -11.98),
        (-28.0, -9.1),
        (-31.1, -4.5),
        (-32.1, -1.75),
    ),
    (-21.2, -13.6, -4.15, 3.40),
    ((-8.15, 7.80, 3.66), (11.2, 4.4, 3.62), (-24.4, 3.7, 2.33)),
)

SIZES = {s.size: s for s in (BLUE, RED, ORANGE)}
