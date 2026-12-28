"""Opposing #6-32 × 3/8 in screws and flanged sleeves. Dimensions in mm."""

from math import sqrt

from shapely import Polygon, box

from design.components.hardware import screw
from design.core.geometry import circle, hexagon, post, prism
from design.products.toytem.interfaces import TRIGGER_SCREW
from design.products.toytem.parts.axle import fastener

BORE = 4.1
FLANGE, FAN, PLAY = 1.2, 1.8, 0.4
BARREL = 2 * FAN + PLAY
SHOULDER, SLOT, WEB = 1.2, 3.4, 1.6
HALF = WEB / 2 + SLOT + SHOULDER
SEAT = HALF - SHOULDER
HEAD = HALF + BARREL + FLANGE
TIP = HEAD - TRIGGER_SCREW
PAST = SEAT - screw.NUT_H - TIP
WIDTH = 2 * (HEAD + screw.HEAD_HEIGHT)
AF, DEPTH = round(screw.NUT_AF + 0.42, 2), 6.2
D, HUB = 6.5, 6.9


def center():
    # +X faces up on the bed. Sketch the handle in (-Z, Y).
    crown = box(-HALF, -5.9, HALF, 5.9).buffer(-0.85).buffer(0.85)
    neck = box(-3.3, -18, 3.3, -3.9)
    outline = (crown | neck | circle(10.6, 0, -18)).buffer(1.6).buffer(-1.6)
    solid = prism(outline - circle(5.4, 0, -18), 2 * DEPTH, -DEPTH).rotate((0, 90, 0))
    # Each nut loads from +X, with one corner down into the V at the bottom.
    # Solid shoulders separate the nut faces from the moving parts.
    for z in (WEB / 2, -SEAT):
        pocket = hexagon(AF, SLOT, z) + prism(
            box(0, -AF / 2, DEPTH + 1, AF / 2), SLOT, z
        )
        solid -= pocket
    # Short horizontal holes. Cut a 45 degree roof with a short flat bridge.
    r = 2.1
    roof = Polygon(
        [
            (0, 0),
            (r / sqrt(2), r / sqrt(2)),
            (r * sqrt(2), 0),
            (r / sqrt(2), -r / sqrt(2)),
        ]
    )
    hole = (circle(2 * r) | roof) & box(-3, -3, 2.60, 3)
    return solid - prism(hole, 2 * HALF + 2, -HALF - 1)


def hardware():
    sleeve = (post(10.0, FLANGE) + post(D, BARREL + 0.2, FLANGE - 0.2)) - post(
        BORE, FLANGE + BARREL + 2, -1
    )
    bolt, nut = fastener(TRIGGER_SCREW, HEAD, SEAT)
    nut = nut.rotate((0, 0, 30)).translate((0, 0, 2 * SEAT))
    collar = sleeve.mirror((0, 0, 1)).translate((0, 0, HEAD))
    result = {}
    for name, solid in [("Nut", nut), ("Screw", bolt), ("Sleeve", collar)]:
        result[name + " R"] = solid
        result[name + " L"] = solid.mirror((0, 0, 1))
    return result
