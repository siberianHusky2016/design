"""Dimensions shared by the three Toytem sizes. +Y up, +Z toward the axle screw, +X toward the trigger screw."""

import numpy as np

from design.components.hardware import screw

BLACK, WHITE, STEEL = "#27282c", "#e0e1df", "#979da3"
STROKE = 18.0
TOP, BOTTOM = -77.15, -92.48
GUIDE, EXIT = -32.0, -37.4
EYE_Y = -162.6
PULL_Y = -82.35
RETURN_Y = -84.10
TROUGH_Y = -91.05
TURN_Y = -91.55
PULL_X = 3.45
BED = -6.4
RAIL_X = 0.0
RAIL_BED = 4.2
SLOT_Z = RADIUS = 12.50
TRACK_R = 3.65
MAX_TILT = 11.5
PIVOT_Y = -89.35
BOLT_Z = 4.95
LEAD_X = 6.5
# The slot and the two pin sockets move with the common pin diameter.
PIN_R = 1.8
PIN_SOCKET_R = PIN_R + 0.24
SLOT_HALF = PIN_R + 0.53
BASE = 4.2
THICK = 6.6
RING = 4.2
# Four running gaps on each side share the space between the flanges.
GAP = 0.10
FACE = round(BASE + 2 * THICK + RING + 4 * GAP, 4)
SEAT = FACE + 1.6
SLEEVE_R = 3.5
BEARING_R = SLEEVE_R + 0.26
SCREW_BORE_R = 2.05
HEAD_POCKET_R = screw.HEAD_DIAMETER / 2 + 0.30
NUT_POCKET_AF = round(screw.NUT_AF, 2) + 0.42
TRIGGER_SCREW = round(3 * screw.INCH / 8, 3)
SHORT_SEAT = 3.1
BOLT_Y = -86.2
ANCHOR_LANES = (12.9, 23.4)
LANES = (12.9, 22.55)
PULL = np.array([-16.2, 2.65])
PITCH = 4.0
# Two legs pass through a single crimp. The end points of the straight
# segments sit 0.15 mm outside a 2.60 mm formed tube.
WIRE_SPACING = 0.64
CRIMP_OFFSET = 1.45
UPPER_MARK = 9.0
LOWER_MARK = 12.5
LEAD_Z, RETURN_Z = 11.85, 15.6
SIDE = ((1, "Front"), (-1, "Rear"))
ROWS = ((-1, "inner"), (1, "outer"))
TRIM_LAYERS = 2
TRIM_LOW, TRIM_HIGH = -84.6, -37.8
FACE_DEPTH = 9.0
# The existing 02/03 recesses are the sockets. Use short, localized friction
# ribs, with a clear pilot around the remaining circumference. The screw seats,
# mating faces, cap stop faces and the two pivot-pin sockets do not change.
COVER_SKIN = 1.2
COVER_SEAT = FACE_DEPTH - COVER_SKIN
LOGO_DEPTH = 0.40  # Two white layers, flush with the bed-facing black skin.
PILOT_DEPTH = (1.40, 1.6)  # nut / screw side
RIB_PRESS = 0.07
FLANGE_R = 6.5
HEAD_RIM = 5.2
NUT_RIM = 5.9
HEAD_END = 26.8
NUT_END = 27.8
