"""Red #2 model. Fasteners are visual models, dimensions in millimetres."""

from dataclasses import replace
from functools import lru_cache
from math import atan2, degrees, sqrt

import manifold3d as md
import numpy as np
from shapely.geometry import Point, Polygon

from shared.cams import model as m

# The first Oxide build uses the full #2 profile on both triggers. Keep the
# shared split-size specification intact for the earlier demonstration kit.
spec = replace(m.SIZES[2], rear=m.SIZES[2].front)
AXLE = 23.2
THICK = 5.2
PILOT = 3.3
NUT_AF = 5.50
HEX_AF = 5.85
POCKET = 3.20


def hexagon(af, h, z=0.0, top=None):
    return md.Manifold.cylinder(
        h, af / sqrt(3), (af if top is None else top) / sqrt(3), 6
    ).translate((0, 0, z))


def bridge_roof(bore, profile):
    """Clear two 0.2 mm layers at a downward pocket's roof.

    Two flats bridge the first layer. The next layer bridges across those
    flats, leaving a small square that transitions to the round pilot.
    The axial seat is unchanged. Local origin is the roof, print Z up.
    """

    def cut(width, height):
        return md.Manifold.cube((width, bore, height + 0.05)).translate(
            (-width / 2, -bore / 2, -0.05)
        )

    return (profile ^ cut(9, 0.20)) + cut(bore, 0.40)


def nut_recess():
    lead = hexagon(6.25, 0.25, -0.075, HEX_AF)
    seat = hexagon(HEX_AF, POCKET + 0.1, -0.1)
    relief = bridge_roof(PILOT, hexagon(HEX_AF, 0.6, -0.1))
    return seat + lead + relief.translate((0, 0, POCKET))


def turn(profile, n=72):
    return md.Manifold.revolve(md.CrossSection([np.array(profile, dtype=float)]), n)


def locate(solid, x=0.0, y=0.0, z=0.0, a=0.0, side=1, mirror=1):
    return solid.transform(m.pose(x, y, z, a, side, mirror)[:3])


@lru_cache(None)
def screw(length):
    """M3 flange buttons and a DIN 912 cap screw. Seat Z=0, tip Z=-length.
    Conventional turned thread representation at the terminal 7 pitches.
    """
    profile = [(0, -length), (1.13, -length)]
    for i in range(7):
        z = -length + 0.5 * i
        profile.extend(
            [
                (1.22, z + 0.035),
                (1.49, z + 0.19),
                (1.49, z + 0.27),
                (1.22, z + 0.43),
                (1.22, z + 0.48),
            ]
        )
    profile.extend(
        [
            (1.49, -length + 3.66),
            (1.49, -0.11),
            (1.51, -0.055),
            (1.57, -0.012),
            (1.64, 0),
        ]
    )
    if length == 50:
        # DIN 912 M3x50, 2.5 mm hex. Both ends sit below the white rim.
        profile.extend(
            [
                (2.64, 0),
                (2.75, 0.11),
                (2.75, 2.82),
                (2.57, 3.0),
                (0, 3.0),
            ]
        )
        return turn(profile, 60) - (
            hexagon(2.5, 1.6, 1.55) + hexagon(2.5, 0.16, 2.86, 2.8)
        )
    else:
        profile.extend(
            [
                (3.205, 0),
                (3.27, 0.025),
                (3.305, 0.105),
                (3.305, 0.47),
                (3.284, 0.54),
                (3.21, 0.59),
                (2.73, 0.59),
                (2.66, 0.62),
            ]
        )
    # Smooth toroidal button blending the collar into the drive land.
    for t in np.linspace(0, 1, 14):
        u = 1 - t
        profile.append(
            (
                u**3 * 2.63 + 3 * u * u * t * 2.31 + 3 * u * t * t * 1.92 + t**3 * 1.36,
                u**3 * 0.66 + 3 * u * u * t * 1.18 + 3 * u * t * t * 1.53 + t**3 * 1.53,
            )
        )
    profile.append((0, 1.53))
    steel = turn(profile, 60)
    socket = (
        hexagon(2.0, 1.4, 0.42)
        + hexagon(2.0, 0.14, 1.415, 2.28)
        + md.Manifold.cylinder(0.32, 0.01, 0.985, 36).translate((0, 0, 0.105))
    )
    return steel - socket


@lru_cache(None)
def nut():
    """Hex nut, 2.4 thick. Axis is +Z, start at 0 and end at +2.4."""
    outer = turn(
        [
            (0, 0),
            (2.53, 0),
            (2.78, 0.055),
            (3.25, 0.33),
            (3.25, 2.07),
            (2.78, 2.345),
            (2.53, 2.4),
            (0, 2.4),
        ],
        60,
    )
    throat = turn(
        [
            (0, -0.12),
            (1.84, -0.12),
            (1.84, 0),
            (1.51, 0.22),
            (1.51, 2.18),
            (1.84, 2.4),
            (1.84, 2.52),
            (0, 2.52),
        ],
        48,
    )
    return (outer ^ hexagon(NUT_AF, 2.6, -0.1)) - throat


@lru_cache(None)
def axle_kit():
    """Single flanged Ø8 sleeve and rear keyed cap, clamped by M3×50.
    Cap overhangs both outer lobe faces by 0.40 axially. Under-head seat
    at +23.60; nut seat at -23.85. The nut receives 2.55 mm of shank.
    """
    tube = turn(
        [
            (1.75, -23.2),
            (3.84, -23.2),
            (4.0, -23.04),
            (4.0, 23.2),
            (5.56, 23.2),
            (5.73, 23.31),
            (5.80, 23.51),
            (5.80, 25.96),
            (5.73, 26.28),
            (5.53, 26.56),
            (5.27, 26.76),
            (4.91, 26.85),
            (3.60, 26.85),
            (3.30, 26.55),
            (3.30, 23.60),
            (1.75, 23.60),
        ]
    )
    # Print the tall axle on its flange. Preserve head clearance at the bed.
    roof = bridge_roof(3.5, m.post(6.60, 0.6, -0.1))
    tube -= roof.mirror((0, 0, 1)).translate((0, 0, 23.6))
    cap = turn(
        [
            (1.65, 23.2),
            (5.62, 23.2),
            (5.77, 23.30),
            (5.80, 23.45),
            (5.8, 25.96),
            (5.73, 26.28),
            (5.53, 26.56),
            (5.27, 26.76),
            (4.91, 26.85),
            (1.65, 26.85),
        ]
    )
    cap = cap - hexagon(HEX_AF, 3.5, 23.85) - hexagon(HEX_AF, 0.34, 26.66, 6.38)
    return [
        ("Front axle sleeve", "white", tube),
        ("Front axle screw M3x50", "steel", locate(screw(50), z=23.60)),
        ("Rear axle cap", "white", locate(cap, side=-1)),
        ("Rear axle nut", "nut", locate(nut(), z=-23.85, side=-1)),
    ]


@lru_cache(None)
def lobe(inner):
    """Bearing side up. The pivot grows out of the solid white web.
    The captive nut pocket is entered through the back face. The inner
    lobe carries the old hub spacer as an integral 5.4 mm extension.
    """
    x, y = spec.follower
    face = m.lobe_face("large", spec)
    windows = [
        ring
        for ring in face.interiors
        if not any(Polygon(ring).contains(Point(pt)) for pt in ((0, 0), (x, y)))
    ]
    shape = (Polygon(face.exterior, windows) | m.circle(10.0, x, y)).simplify(0.015)
    assert len(shape.interiors) == 2
    blank = m.rounded_plate(shape, THICK, 0.50, 0.48)
    if inner:
        hub = turn(
            [
                (0, 5.12),
                (6.22, 5.12),
                (6.22, 5.20),
                (6.07, 5.26),
                (6.0, 5.40),
                (6.0, 10.39),
                (5.93, 10.54),
                (5.8, 10.60),
                (0, 10.60),
            ]
        )
        blank += hub
    # The shoulder length exceeds the 2.8 mm recessed eye web by 0.6.
    journal = turn(
        [
            (0, 5.12),
            (2.68, 5.12),
            (2.68, 5.2),
            (2.55, 5.25),
            (2.50, 5.38),
            (2.50, 8.49),
            (2.39, 8.60),
            (0, 8.60),
        ]
    )
    blank += journal.translate((x, y, 0))
    blank -= m.post(8.6, 11.0, -0.15)
    return blank - (nut_recess() + m.post(PILOT, 9.0, -0.1)).translate((x, y, 0))


def head(front=64.0, back=64.0):
    parts = list(axle_kit())
    for face, dist, label in [(1, front, "Front"), (-1, back, "Rear")]:
        a = m.angle_at(dist, spec)
        fx, fy = m.crank(a, spec)
        tilt = degrees(atan2(m.EYE_X - fx, dist + fy))
        for hand in (-1, 1):
            inner = hand < 0
            prefix = label + (" left " if inner else " right ")
            base = 6.8 if inner else 22.8
            direction = -hand  # from lobe back to the link

            def put(
                name,
                mat,
                solid,
                x,
                y,
                z,
                angle=0.0,
                orient=1,
                mirror=1,
                prefix=prefix,
                face=face,
            ):
                parts.append(
                    (
                        prefix + name,
                        mat,
                        locate(solid, x, y, z * face, angle, orient * face, mirror),
                    )
                )

            put(
                "inner lobe" if inner else "outer lobe",
                "white",
                lobe(inner),
                0,
                0,
                base,
                a,
                direction,
                hand,
            )
            put(
                "link",
                "red",
                m.link(spec),
                hand * m.EYE_X,
                -dist,
                12.4 if inner else 17.2,
                tilt,
                direction,
                hand,
            )
            put(
                "upper screw M3x8",
                "steel",
                screw(8),
                hand * fx,
                fy,
                base + direction * (THICK + 3.4),
                a + 11,
                direction,
                hand,
            )
            put(
                "upper nut",
                "nut",
                nut(),
                hand * fx,
                fy,
                base + direction * (POCKET - 2.4),
                a,
                direction,
                hand,
            )
            put(
                "lower screw M3x10",
                "steel",
                screw(10),
                hand * m.EYE_X,
                -dist,
                17.4,
                16 * hand,
            )
            put("lower nut", "nut", nut(), hand * m.EYE_X, -dist, 6.8 + POCKET - 2.4)
    return parts
