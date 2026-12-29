"""Common Study 11 axle stack for the three compact BlockDiamond heads.

Dimensions in mm. Z = 0 is the midplane, +Z faces the screw heads.
Bushing printing coordinates start at the broad end of the flange.
The 2 in option changes only the outer bars and the screw lengths.
"""

from functools import lru_cache
from math import cos, hypot, pi, sin

import manifold3d as md
import numpy as np

from design.components.hardware import screw
from design.core.geometry import hexagon, mesh_of, post, turn

from .. import assembly as a
from .. import model as m

HALF = 5.20
PITCH = 2 * HALF
BRIDGE = 2.35
THICK = 2.80
PLAY = 0.12
PLANE = 9.10
CAP = 15.85
LAYERS = {-1: (4.75, PLANE), 1: (10.65, PLANE)}
SEAT = 1.10
GROOVES = {-1: LAYERS[-1][0] - SEAT, 1: LAYERS[1][0] + THICK + SEAT}
INNER_END = LAYERS[-1][0] + THICK + PLAY
OUTER_START = LAYERS[1][0] - PLAY
BORE = 4.10
AXLE_R = 3.00
FLANGE_R = 3.50
GROOVE_D = 5.40
GROOVE_HALF = 0.42
RAMP = 0.96
TIP = 0.80
HEAD_D = 7.60
NUT_AF = 8.36
HEAD_DEPTH = 3.10
NUT_DEPTH = 4.15
BAR_R = 5.95


def length(long=False):
    """Screw length, measured from the underside of the head."""
    return (2.0 if long else 1.5) * screw.INCH


def head_seat(long=False):
    """Positive station of under-head face. The nut face is opposite it."""
    return (length(long) - screw.NUT_H - TIP) / 2


def main_holes(g):
    """Through passages in the bridge and outer bars."""
    for sign in m.SIDES:
        g -= post(BORE, 60.0, -30.0).translate((sign * HALF, 0.0, 0.0))
    return g


@lru_cache(None)
def bushing(sign):
    """Both locations use one grooved design, with opposite axial orientations."""
    extent, flange, center = (
        (INNER_END - BRIDGE, LAYERS[-1][0] - PLAY - BRIDGE, GROOVES[-1] - BRIDGE)
        if sign == -1
        else (CAP - OUTER_START, CAP - LAYERS[1][0] - THICK - PLAY, CAP - GROOVES[1])
    )
    ri = BORE / 2
    # Use the last 0.54 mm of each shoulder for the taper. The whole groove
    # is inside the 2.28 mm flange, including at the 0.12 mm play limits.
    assert center - RAMP > 0 and center + RAMP < flange
    return turn(
        [
            (ri, 0),
            (FLANGE_R, 0),
            (FLANGE_R, center - RAMP),
            (GROOVE_D / 2, center - GROOVE_HALF),
            (GROOVE_D / 2, center + GROOVE_HALF),
            (FLANGE_R, center + RAMP),
            (FLANGE_R, flange),
            (AXLE_R, flange),
            (AXLE_R, extent),
            (ri, extent),
        ]
    )


@lru_cache(None)
def cap(nut, long=False):
    """Caps print inner face down. The extra 6.35 mm per side stays outboard."""
    floor = head_seat(long) - CAP
    height = floor + (NUT_DEPTH if nut else HEAD_DEPTH)
    # Both shoulders are fully round in plan. The nut bar has a smaller
    # edge radius to preserve two walls around the six pocket corners.
    radius = 0.20 if nut else 0.65
    arc = [
        (BAR_R - radius + radius * cos(t), height - radius + radius * sin(t))
        for t in np.linspace(0, pi / 2, 9)
    ]
    boss = turn([(0, 0), (BAR_R, 0), *arc, (0, height)])
    ends = [boss.translate((sign * HALF, 0, 0)) for sign in m.SIDES]
    body = main_holes(md.Manifold.batch_hull(ends))
    pocket = (
        hexagon(NUT_AF, NUT_DEPTH + 1, floor).rotate((0, 0, 30))
        if nut
        else post(HEAD_D, HEAD_DEPTH + 1, floor)
    )
    for sign in m.SIDES:
        body -= pocket.translate((sign * HALF, 0, 0))
    return body


@lru_cache(None)
def designs(long=False):
    return {
        "08_inner_bush": m.Part(bushing(-1), 4, "white"),
        "09_axle_spacer": m.Part(
            post(2 * FLANGE_R, OUTER_START - INNER_END, hole=BORE), 4, "white"
        ),
        "10_outer_bush": m.Part(bushing(1), 4, "white"),
        "11_head_cap": m.Part(cap(False, long), 1, "black"),
        "12_nut_cap": m.Part(cap(True, long), 1, "black"),
    }


@lru_cache(None)
def hardware(long=False):
    """Retain the established round head, square drive, thread envelope and nut."""
    seat = head_seat(long)
    shank, nut = screw.fasteners(-seat, seat)
    bolt = shank.solid.transform(shank.matrix[:3]).rotate((90, 0, 0))
    if not long:
        bolt = bolt.trim_by_plane((0, 0, 1), seat - length(long))
    return bolt, nut.solid.transform(nut.matrix[:3]).rotate((90, 0, 30))


def build(long=False):
    """Mount four flanges per side, two spacers per side and both fasteners."""
    parts = []
    stock = designs(long)
    for side in m.SIDES:
        for x in (-HALF, HALF):
            for key, z in [
                ("08_inner_bush", BRIDGE),
                ("09_axle_spacer", INNER_END),
                ("10_outer_bush", CAP),
            ]:
                obj = stock[key].solid
                if (key == "10_outer_bush") != (side < 0):
                    obj = obj.rotate((0, 180, 0))
                parts.append(
                    a.Item(key, obj.translate((x, 0, side * z)), m.WHITE, "fixed", side)
                )
        key = "11_head_cap" if side > 0 else "12_nut_cap"
        obj = stock[key].solid
        if side < 0:
            obj = obj.rotate((0, 180, 0))
        parts.append(
            a.Item(key, obj.translate((0, 0, side * CAP)), m.BLACK, "fixed", side)
        )
    for x in (-HALF, HALF):
        for key, obj in zip(
            ("14_axle_screw", "15_axle_nut"), hardware(long), strict=True
        ):
            parts.append(a.Item(key, obj.translate((x, 0, 0)), m.STEEL))
    return parts


def checks(long=False):
    """Check the stack without lobe solids. The assembly sweep checks the lobes."""
    stock = designs(long)
    parts = build(long)
    assert len(parts) == 18 and not a.overlaps(parts)
    for p in stock.values():
        assert mesh_of(p.solid).is_volume
    assert np.isclose(INNER_END - BRIDGE, CAP - OUTER_START)
    floor = head_seat(long) - CAP
    screw_body, nut = hardware(long)
    bolt_z = np.array(screw_body.bounding_box())[[2, 5]]
    nut_z = np.array(nut.bounding_box())[[2, 5]]
    assert np.allclose(
        bolt_z, [head_seat(long) - length(long), head_seat(long) + screw.HEAD_HEIGHT]
    )
    assert np.allclose(nut_z, [-head_seat(long) - screw.NUT_H, -head_seat(long)])
    assert np.isclose(nut_z[0] - bolt_z[0], TIP)
    assert floor >= 1.35 - 1.0e-6
    for nut_side, depth in [(False, HEAD_DEPTH), (True, NUT_DEPTH)]:
        obj = cap(nut_side, long)
        assert np.isclose(obj.bounding_box()[5], floor + depth)
        assert len(obj.slice(floor - 0.01).to_polygons()) == 3
        assert len(obj.slice(floor + 0.01).to_polygons()) == 3
    # Clearance to a 1 mm ring cross section with its center displaced
    # by the entire allowed lobe play at the grooved bushing.
    dr = FLANGE_R - GROOVE_D / 2
    dz = RAMP - GROOVE_HALF
    gap = (0.5 * dz + (GROOVE_HALF - PLAY) * dr) / hypot(dr, dz) - 0.5
    assert gap > 0
    return {
        "screw_length_mm": length(long),
        "clamp_mm": 2 * head_seat(long),
        "floor_mm": floor,
        "width_mm": 2 * head_seat(long) + HEAD_DEPTH + NUT_DEPTH,
        "tip_past_nut_mm": TIP,
        "ring_ramp_gap_with_play_mm": gap,
    }


if __name__ == "__main__":
    for long_option in (False, True):
        print(checks(long_option))
