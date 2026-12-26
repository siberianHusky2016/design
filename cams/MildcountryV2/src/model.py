"""MildCountry V2 tabletop model, millimetres. No climbing or load support.

Axles point along Z, Y points up. Look from -X to see the stem marking.
Each printed part has a bed-flat solid and a separate local-to-world transform.
"""

from functools import lru_cache
from math import atan2, cos, hypot, pi, sin

import numpy as np
from shapely import affinity as af
from shapely.geometry import box

from design.core.geometry import Item, circle, pose, post, prism, slot
from design.products.mildcountry.profiles import (  # noqa: F401
    AXLE,
    BORE,
    BOSS,
    GAP,
    LAYER,
    SIDES,
    STUD,
    TRIGGER,
    WIDTH,
    band_centres,
    front,
    label,
    lobe,
    marks,
    outline,
    race,
    sector,
    soften,
    stroke,
    trigger_profile,
)

# Keep the original public names for the cord-kit builders and study scripts.
from design.products.mildcountry.specs import (  # noqa: F401
    EYE_X,
    HALF,
    Design,
    polar,
)
from design.products.mildcountry.specs import (
    REFERENCE_SIZES as SIZES,
)
from shared.cams.contours import bezier, rounded_plate, symmetric

BLACK = "#282A2E"
SILVER = "#BBC3CB"
PALETTE = {"Black": BLACK, "Silver": SILVER, "Red": "#D52E43", "Gold": "#F5AC15", "Blue": "#008DC9"}
FIXED = 5.9
PLAY = 0.2  # four such allowances in each stack
INSIDE = WIDTH / 2 + BOSS + PLAY + LAYER
OUTSIDE = INSIDE + GAP + 2 * PLAY
END = OUTSIDE + LAYER + BOSS + PLAY
CAP = 3.2
FULL = 2 * (END + CAP + 0.4)
PIN = 4.0
SLOT = 4.6
DEPTH = 7.6  # rear guide depth, leaving a 2.8 mm face
PIN_LENGTH = 10.2  # insert flush with the rear trigger surface
CORD = 0.8


def lane(h):
    # Inboard lobe exits toward the outside, outboard exits toward the inside.
    return OUTSIDE - 0.65 if h == 1 else INSIDE + 0.65


def filament(item):
    return next(name for name, color in PALETTE.items() if color == item.color)


def bridge_profile():
    # The tongue is centered and bonded in the U. Both axle seats are through.
    bridge = stroke([(-HALF, 0), (HALF, 0)], 5.95) | box(-8.8, -17, 8.8, 0)
    bridge = soften(bridge.buffer(1).buffer(-1), 1.0)
    bridge -= box(-5.4, -19, 5.4, -5.6)
    return bridge - circle(FIXED, HALF) - circle(FIXED, -HALF)


def end_plate():
    p = stroke([(-HALF, 0), (HALF, 0)], 5.35)
    p -= stroke([(-1.2, 0), (1.2, 0)], 1.75)
    for x in (-HALF, HALF):
        p -= circle(FIXED, x)
    solid = rounded_plate(p, CAP, 0.48, 0.24)
    for x in (-HALF, HALF):
        solid -= post(8.55, 0.7, CAP - 0.6, hole=7.1).translate((x, 0, 0))
    return solid


def guide(spec):
    # The runner touches the two semicircular ends. Subtract diametral
    # running clearance so pin-centre travel equals the solved cord stroke.
    slack = (SLOT - PIN) / 2
    return slot(0, -spec.pull(1) + slack, -spec.rest - slack, SLOT)


def stem_outline(spec):
    d = spec.saddle
    p = [(0, -5.6), (5.2, -5.6), (5.2, -18)]
    p.extend(bezier(p[-1], (5.2, -36), (7.2, -spec.rest + 20), (7.2, -spec.rest + 12)))
    p.extend(bezier(p[-1], (7.2, -spec.rest + 10.2), (5.2, -spec.rest + 10.7), (5.2, -spec.rest + 9.3)))
    p.append((5.2, -d + 26))
    p.extend(bezier(p[-1], (5.2, -d + 17), (14.8, -d + 10), (18.3, -d - 2)))
    p.extend(bezier(p[-1], (22.6, -d - 17), (25.4, -d - 51), (0, -d - 51)))
    opening = af.scale(circle(2), 15.45, 20.15, origin=(0, 0))
    return symmetric(p) - af.translate(opening, yoff=-d - 21.6)


@lru_cache(None)
def spine(spec, *, include_toy=True):
    # Round the grip separately from the slot and retain long, flat rail lands.
    contour = stem_outline(spec)
    foot = soften(contour & box(-26, -230, 26, -spec.saddle + 29), 2.0)
    upper = contour & box(-11, -spec.saddle + 27, 11, 0)
    solid = rounded_plate(foot, WIDTH, 1.85, 1.85) + rounded_plate(upper, WIDTH, 0.72, 0.72)
    # The bed-facing track bridges 4.6 mm, keeping the front unbroken.
    solid -= prism(guide(spec), DEPTH + 0.5, -0.5)
    letters, number, toy = marks(spec)
    solid -= prism((letters | toy) if include_toy else letters, 1, WIDTH - 0.8)
    solid -= prism(number, 1.6, WIDTH - 1.4)
    # The back also carries a paint well. Mirror it so it reads from +X.
    solid -= prism(af.scale(number, xfact=-1, origin=(0, 0)), 1.6, -0.2)
    shield = soften(symmetric([(0, 22.8), (2.95, 22.8), (8.95, 9.5), (5.4, 3.8), (0, 3.8)]), 1.1)
    groove = af.translate(shield - shield.buffer(-0.92), yoff=-spec.saddle)
    solid -= prism(groove, 0.8, WIDTH - 0.6)
    return solid


@lru_cache(None)
def wing(h):
    # The shell lies on its show face with the open rail channel upward.
    # Two transverse cord bores run all the way through each finger wing.
    shell = rounded_plate(trigger_profile(), TRIGGER, 0, 0.8)
    shell -= prism(box(-5.5, -10, 5.5, 10), 6, TRIGGER - 5.5)
    if h == 1:
        shell -= post(4.3, TRIGGER + 1, -0.5)
    for side in (-1, 1):
        hole = post(2.2, 15).rotate((-90, 0, 0))
        shell -= hole.translate((lane(h) * side, -10, TRIGGER - EYE_X))
        # Small scallops interrupt the upper surface of each finger tip.
        for z, y in [(23.5, 0.27), (26.5, 0.86), (29.5, 2.12)]:
            shell -= post(1.6, TRIGGER + 1, -0.5).translate((side * z, y, 0))
    return shell


def slider(spec):
    return [
        Item("Trigger front", wing(-1), front(-TRIGGER, -spec.rest, -1), BLACK, "slider"),
        Item("Trigger back", wing(1), front(TRIGGER, -spec.rest), BLACK, "slider"),
        Item("Stop pin", post(PIN, PIN_LENGTH), front(TRIGGER, -spec.rest), SILVER, "slider"),
    ]


@lru_cache(None)
def build(size):
    spec = SIZES[size]
    parts = [
        Item("Stem", spine(spec), front(WIDTH / 2), BLACK, "fixed"),
        Item("Head bridge", prism(bridge_profile(), WIDTH), pose(z=-WIDTH / 2), SILVER, "fixed"),
        *slider(spec),
    ]
    shaft = post(AXLE, FULL, hole=2.6)
    for name, x in (("A", -HALF), ("B", HALF)):
        parts.append(Item("Axle " + name, shaft, pose(x=x, z=-FULL / 2), SILVER, "fixed"))
    washer = post(8.8, GAP, hole=6.1)
    cap = end_plate()
    for s, name in SIDES:
        prefix = name + " "
        parts.append(
            Item(
                prefix + "inner lobe",
                lobe(spec),
                pose(HALF, 0, s * INSIDE, side=-s, mirror=-1),
                BLACK,
                "inner",
            )
        )
        for tag, x in (("A", -HALF), ("B", HALF)):
            parts.append(
                Item(
                    prefix + "spacer " + tag,
                    washer,
                    pose(x, 0, s * (INSIDE + PLAY), side=s),
                    SILVER,
                    "fixed",
                )
            )
        parts.append(
            Item(
                prefix + "outer lobe",
                lobe(spec),
                pose(-HALF, 0, s * OUTSIDE, side=s),
                PALETTE[spec.accent],
                "outer",
            )
        )
        parts.append(Item(prefix + "end plate", cap, pose(z=s * END, side=s), SILVER, "fixed"))
    return parts


def prototype():
    """Reuse the right stack of #2 on shortened shafts for a one-sided trial."""
    parts = []
    for p in build(2):
        if p.name.startswith("Left "):
            continue
        if p.name.startswith("Axle "):
            length = WIDTH / 2 + END + CAP + 0.8
            solid = post(AXLE, length, hole=2.6)
            p = Item(
                "Short " + p.name, solid, pose(p.matrix[0, 3], 0, -WIDTH / 2 - 0.4), SILVER, "fixed"
            )
        parts.append(p)
    return parts


def gauge():
    spec = SIZES[2]
    rail = box(-WIDTH / 2, -spec.pull(1) - 11, WIDTH / 2, -spec.rest + 11)
    short = rounded_plate(rail, WIDTH, 0.72, 0.72) - prism(guide(spec), DEPTH + 0.5, -0.5)
    return [Item("Short guide", short, front(WIDTH / 2), BLACK, "fixed"), *slider(spec)]


def transforms(size, t):
    """Squeeze fraction is linear in lobe angle. Trigger motion follows the cord."""
    spec = SIZES[size]
    move = pose(y=spec.rest - spec.pull(t))
    rotations = {
        k: pose(x=-h * HALF, a=-h * t * spec.sweep) @ pose(x=h * HALF)
        for k, h in (("inner", -1), ("outer", 1))
    }
    rotate = {"slider": move, "fixed": pose(), **rotations}
    return [rotate[p.group] @ p.matrix for p in build(size)]


def loop_path(spec, t):
    """Outside tangents and contact arcs on the stud and the opposite axle."""
    a, b = band_centres(spec, t)
    r0, r1 = 2.1 + 0.5, AXLE / 2 + 0.5
    distance = hypot(b[0] - a[0], b[1] - a[1])
    mid = atan2(b[1] - a[1], b[0] - a[0])
    half = np.arccos((r0 - r1) / distance)
    points = []
    for center, radius, start, end in [(a, r0, half, 2 * pi - half), (b, r1, -half, half)]:
        for u in np.linspace(start, end, 25):
            points.append((center[0] + radius * cos(mid + u), center[1] + radius * sin(mid + u)))
    return points + points[:1]


def lines(size, t):
    spec = SIZES[size]
    x, y = spec.anchor(t)
    loop = loop_path(spec, t)
    lines_out = []
    for side, name in SIDES:
        for h, face, layer in ((-1, "inner", INSIDE), (1, "outer", OUTSIDE)):
            f = name + " " + face
            z = lane(h) * side
            cord = [
                (h * x, y, side * (layer + h * (LAYER - 2.2))),
                (h * x, y, z),
                (h * EYE_X, -spec.pull(t), z),
                (h * EYE_X, -spec.pull(t) - 7.4, z),
            ]
            lines_out.append((f + " cord", "#9FA9B1", CORD, cord))
            path = [(h * (xx - HALF), yy, side * (layer + h * (LAYER + 1.1))) for xx, yy in loop]
            lines_out.append((f + " return", "#584B3B", 1.0, path))
    return lines_out
