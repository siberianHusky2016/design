"""Alpine Squeeze. The front lobes carry the pads and integral spring posts.

All lengths in mm. Positive Z faces the user. Y points toward the head.
The printed leaves are part of the frame. Each returns one lobe pair.
"""

from functools import lru_cache
from itertools import combinations
from pathlib import Path

import numpy as np
from shapely import LineString, Polygon, box
from shapely.affinity import rotate, scale, translate
from shapely.ops import unary_union

from design.core.geometry import circle, mesh_of, post, prism
from design.products.keychains.alpine.shared import pivot

from ..pull import fan, leaf
from ..pull import mechanism as pull

HERE = Path(__file__).resolve().parent
BACK, FRONT = pull.BACK, pull.FRONT
INNER, OUTER = pull.CENTRE_IN, pull.CENTRE_OUT
LIMIT = leaf.MAX
# The pads pass in front of the moving leaves. This sets a 0.6 mm Z gap.
PAD_BACK = FRONT + 0.60
GX, GY = 15.6, -19.8
PEG = 2.26
PEG_LENGTH = 1.51
FREE_END = 0.18
STOP_X, STOP_Y = leaf.solve(LIMIT).pad


def mirror(p):
    return scale(p, xfact=-1, origin=(0, 0))


@lru_cache(None)
def pad():
    # Flat footprint, radiused ends, five tactile ribs. No joint at the grip.
    base = pull.rounded(box(-1.65, -4.85, 2.44, 4.85), 1.47)
    ribs = [circle(0.78, 2.35, y) for y in np.linspace(-3.20, 3.20, 5)]
    inner = pull.rounded(box(-0.53, -3.46, 1.24, 3.46), 0.84)
    return translate(
        rotate((base | unary_union(ribs)) - inner, 15, origin=(0, 0)), GX, GY
    )


@lru_cache(None)
def front_shape():
    # Fill the original follower bore on the drive side. The opposite
    # bearing plate keeps its bore to receive the round peg.
    boss = circle(leaf.R * 2 + 0.20, leaf.PX, leaf.PY)
    arm = LineString([(leaf.PX, leaf.PY), (13.15, -13.6), (GX + 0.12, GY)]).buffer(1.68)
    return (fan.profile() | boss | arm | pad()).simplify(0.003)


@lru_cache(None)
def front_lobe(z):
    # Print the face down. The follower and grip rise from that face.
    base = prism(front_shape(), pivot.FAN, z)
    finger = prism(pad(), z - PAD_BACK + 0.15, PAD_BACK)
    barrel = post(2 * leaf.R, 2 * z - FREE_END + 0.15, -z + FREE_END).translate(
        (*fan.FOLLOWER, 0)
    )
    pin = post(PEG, PEG_LENGTH + FREE_END + 0.15, -z - PEG_LENGTH).translate(
        (*fan.FOLLOWER, 0)
    )
    return base + finger + barrel + pin


@lru_cache(None)
def frame():
    # Retain the pocket bridge steps and ring from the pull trial. Remove
    # the projecting slider guide and add open and closed mechanical stops.
    core = pull.frame() - prism(box(-1.6, -27, 1.6, -19), 6, FRONT)
    radius = 1.25
    stop = LineString(
        [(0, -5.40), (6.20, -5.40), (leaf.PX, leaf.PY + leaf.R + radius)]
    ).buffer(radius, quad_segs=24)
    ledge = prism(stop | mirror(stop), 8.0, BACK)
    # Limit the follower on a land above the spring plane. The wedge feet
    # grow out of the stem. The expanding walls face up on the print bed.
    width = STOP_X - leaf.R
    plan = pull.rounded(box(-width, STOP_Y - 2.3, width, STOP_Y + 2.3), 1.22)
    taper = Polygon(
        [
            (-1.25, FRONT - 0.1),
            (1.25, FRONT - 0.1),
            (1.25, FRONT + 0.44),
            (width, FRONT + 0.44 + width - 1.25),
            (width, 2.65),
            (-width, 2.65),
            (-width, FRONT + 0.44 + width - 1.25),
            (-1.25, FRONT + 0.44),
        ]
    )
    wedge = prism(taper, 5.4, -2.7).rotate((90, 0, 0)).translate((0, STOP_Y, 0))
    stopblock = wedge ^ prism(plan, 7, FRONT - 0.15)
    return core + ledge + stopblock


def print_frame():
    free = pull.strip_shape(None, True)
    return frame() + prism(free | mirror(free), leaf.WIDTH, BACK)


@lru_cache(None)
def moving(sign, angle):
    z = INNER if sign == 1 else OUTER

    def mount(obj):
        return obj.scale((sign, 1, 1)).rotate((0, 0, -sign * angle))

    drive = mount(front_lobe(z))
    rear = mount(pull.blades().translate((0, 0, -z - pivot.FAN)))
    spring = prism(pull.strip_shape(angle, True), leaf.WIDTH, BACK).scale((sign, 1, 1))
    return drive, rear, spring


@lru_cache(None)
def fixed():
    return {"Frame": frame(), **pivot.hardware()}


def assembly(left=0, right=0):
    assert 0 <= left <= LIMIT and 0 <= right <= LIMIT
    result = dict(fixed())
    for label, side, sign, angle in [
        ("Outer", "L", -1, left),
        ("Inner", "R", 1, right),
    ]:
        drive, rear, strip = moving(sign, float(angle))
        result[label + " R"] = drive
        result[label + " L"] = rear
        result["Leaf " + side] = strip
    return result


def printable():
    mounted = assembly()
    return {
        "01 Frame and return leaves": print_frame(),
        "02 Left outer paddle - long post": mounted["Outer R"].rotate((0, 180, 0)),
        "03 Right inner paddle - short post": mounted["Inner R"].rotate((0, 180, 0)),
        "04 Rear outer lobe": mounted["Outer L"],
        "05 Rear inner lobe": mounted["Inner L"],
        "06 Rear flanged sleeve": mounted["Sleeve L"],
        "07 Front flanged sleeve": mounted["Sleeve R"].rotate((0, 180, 0)),
    }


if __name__ == "__main__":
    for k, p in printable().items():
        print(k, mesh_of(p).extents.round(4))
    for l, r in [(0, 0), (10, 10), (30, 0), (30, 30)]:
        group = assembly(l, r)
        for side in "LR":
            group["Leaf " + side] = group["Leaf " + side].trim_by_plane(
                (0, 1, 0), leaf.ROOT[1]
            )
        bounds = np.array([p.bounding_box() for p in group.values()])
        print(
            l,
            r,
            bounds[:, 3:].max(0) - bounds[:, :3].min(0),
            [
                (x, y, round((a ^ b).volume(), 5))
                for (x, a), (y, b) in combinations(group.items(), 2)
                if abs((a ^ b).volume()) > 1e-5
            ],
        )
