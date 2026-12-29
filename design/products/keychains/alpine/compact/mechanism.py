"""Alpine Compact. Two folded springs in the plane behind the paddles, in mm."""

from functools import lru_cache
from pathlib import Path

import manifold3d as md
import numpy as np
from shapely import LineString, Polygon, box

from design.core.geometry import circle, post, prism
from design.products.keychains.alpine.shared import pivot

from ..pull import fan
from ..pull import mechanism as pull
from ..squeeze import mechanism as prev
from . import leaf

HERE = Path(__file__).resolve().parent
INNER, OUTER = prev.INNER, prev.OUTER
PEG, PEG_LENGTH, FREE_END = prev.PEG, prev.PEG_LENGTH, prev.FREE_END
BACK, FRONT = prev.BACK, prev.FRONT
GX, GY = prev.GX, prev.GY
LIMIT = leaf.MAX
pad, mirror, front_shape = prev.pad, prev.mirror, prev.front_shape
PAD_BACK = prev.PAD_BACK
STOP_X, STOP_Y = leaf.post_center(LIMIT)
EYE_Y = -24.5
KEY_OPEN = 6.2
WIDTH = 2 * pad().bounds[2]


def head():
    block = pivot.center().trim_by_plane((0, 1, 0), -5.90)
    for roof in (-pivot.WEB / 2, pivot.SEAT):
        block -= prism(box(-2.12, -4.2, 2.62, 4.2), 0.21, roof - 0.01)
        block -= prism(box(-2.12, -2.12, 2.62, 2.12), 0.41, roof - 0.01)
    return block.rotate((0, 0, 90))


def ramp(foot, tip, zstart, ztop):
    rise = tip - foot
    profile = Polygon(
        [
            (-foot, zstart),
            (foot, zstart),
            (tip, zstart + rise),
            (tip, ztop),
            (-tip, ztop),
            (-tip, zstart + rise),
        ]
    )
    return prism(profile, 44, -12).rotate((90, 0, 0))


@lru_cache(None)
def frame():
    # Short neck and keyring eye entirely behind the two moving grip faces.
    eye = circle(10, 0, EYE_Y) - circle(KEY_OPEN, 0, EYE_Y)
    neck = box(-1.55, EYE_Y + 3.75, 1.55, -5.3)
    shape = (neck | eye).buffer(0.65).buffer(-0.65)
    # Keep the bore unchanged where the neck meets the eye.
    body = prism(shape - circle(KEY_OPEN, 0, EYE_Y), leaf.WIDTH, BACK)
    anchor = box(5.05, -6.73, 8.63, leaf.ROOT[1])
    # The stops meet the post on the front side of the spring eye.
    # Both shelves rise on 45 degree overhangs from the flat back.
    closed = STOP_X - leaf.R
    landing = pull.rounded(box(-closed, STOP_Y - 2.0, closed, STOP_Y + 2.0), 1.05)
    buttress = prism(landing, 8, FRONT - 0.15) ^ ramp(
        1.48, closed + 0.10, FRONT + 0.40, 3.50
    )
    stem = prism(box(-1.51, STOP_Y - 1.3, 1.51, STOP_Y + 1.3), 0.80, FRONT - 0.15)
    # An anchor ledge supports the open stop without obstructing the spring.
    support = prism(anchor | mirror(anchor), 5.0, BACK)
    r = 1.25
    open_path = LineString([(0, -6.15), (6.20, -6.15), (leaf.PX, leaf.PY + leaf.R + r)])
    stripe = open_path.buffer(r, quad_segs=24)
    yramp = Polygon(
        [
            (-5.94, FRONT + 0.38),
            (-3.15, FRONT + 0.38),
            (-3.15, 4.85),
            (-8.12, 4.85),
            (-8.12, FRONT + 0.38 + 2.18),
        ]
    )
    plane = prism(yramp, 30, -15).rotate((90, 0, 90))
    arms = (
        prism(stripe | mirror(stripe), 8, FRONT + 0.35)
        ^ ramp(8.58, 12.85, FRONT + 0.38, 4.85)
        ^ plane
    )
    return head() + body + support + stem + buttress + arms


def spring_outline(coords, center):
    line = LineString(np.vstack([leaf.ROOT - [0, 0.5], coords]))
    stem = line.buffer(
        leaf.THICK / 2, cap_style="flat", join_style="round", quad_segs=8
    )
    # Submicron faceting of the circular bore must not produce an artificial clash.
    seat = circle(2 * leaf.EYE_R, *center)
    bore = circle(leaf.BORE + 0.004, *center)
    return (stem | seat) - bore


def print_frame():
    free = spring_outline(leaf.free_profile(), leaf.FREE_EYE)
    return frame() + prism(free | mirror(free), leaf.WIDTH, BACK)


@lru_cache(None)
def front_lobe(z):
    # Add a tapered lead-in to guide the post into the spring eye at assembly.
    base = prism(front_shape(), pivot.FAN, z)
    finger = prism(pad(), z - PAD_BACK + 0.15, PAD_BACK)
    start = -z + FREE_END
    taper = 0.55
    barrel = post(2 * leaf.R, z - start - taper + 0.15, start + taper)
    barrel += md.Manifold.cylinder(taper + 0.01, leaf.R - taper, leaf.R, 96).translate(
        (0, 0, start)
    )
    barrel += post(PEG, PEG_LENGTH + FREE_END + 0.15, -z - PEG_LENGTH)
    return base + finger + barrel.translate((*fan.FOLLOWER, 0))


@lru_cache(None)
def moving(sign, angle):
    z = INNER if sign == 1 else OUTER

    def mount(p):
        return p.scale((sign, 1, 1)).rotate((0, 0, -sign * angle))

    drive = mount(front_lobe(z))
    rear = mount(pull.blades().translate((0, 0, -z - pivot.FAN)))
    c = leaf.solve(angle)
    spring = prism(spring_outline(c.points, c.eye), leaf.WIDTH, BACK).scale(
        (sign, 1, 1)
    )
    return drive, rear, spring


@lru_cache(None)
def fixed():
    parts = pivot.hardware()
    return {
        "Frame": frame(),
        **{
            k: p.rotate((0, 0, 90)) if k.startswith("Nut") else p
            for k, p in parts.items()
        },
    }


def assembly(left=0, right=0):
    assert 0 <= left <= LIMIT and 0 <= right <= LIMIT
    result = dict(fixed())
    for kind, side, sign, angle in [("Outer", "L", -1, left), ("Inner", "R", 1, right)]:
        drive, rear, strip = moving(sign, float(angle))
        result[kind + " R"] = drive
        result[kind + " L"] = rear
        result["Leaf " + side] = strip
    return result


def printable():
    a = assembly()
    return {
        "01 Compact frame and springs": print_frame(),
        "02 Left outer paddle - long post": a["Outer R"].rotate((0, 180, 0)),
        "03 Right inner paddle - short post": a["Inner R"].rotate((0, 180, 0)),
        "04 Rear outer lobe": a["Outer L"],
        "05 Rear inner lobe": a["Inner L"],
        "06 Rear flanged sleeve": a["Sleeve L"],
        "07 Front flanged sleeve": a["Sleeve R"].rotate((0, 180, 0)),
    }
