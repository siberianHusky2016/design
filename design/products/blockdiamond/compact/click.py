"""Optional B4 Blue .3 thumb latch. Units in mm, s=-Y down the stem, r=-X toward the back.

Run with python -m design.products.blockdiamond.compact.click from the checkout.
This prototype leaves Study 11 and the upper guide pin unchanged.
"""

import json
from functools import lru_cache

import manifold3d as md
import numpy as np
from shapely.geometry import Polygon

from design.core.geometry import mesh_of, post, prism

from .. import model as m
from ..fit import cam as stem
from ..fit import grip
from . import cam

OUT = cam.OUT.parent / "click"
MOUTH = grip.STOP
CROSS = grip.CROSS
SEAT = MOUTH + 16.5
ROOT = 122.80
THICK = 1.20
WIDTH = 3.10
ARM_R = 4.50
NEUTRAL = ARM_R - THICK / 2
TIP_R = 1.21
MAX_LIFT = 1.08
KEY_CENTER = 127.40
TAPER = 0.055
KEY_OUTER = 2.15
KEY_INNER = 0.30
KEY_WIDTH = 3.80
# Clearance along each axle direction. Includes taper take-up (0.06/0.055)
# and the change in face width across the keyway's 0.30 mm station play.
KEY_INSET = 1.35
KEY_WINDOW = 1.10
KEY_SLOT_HALF = 2.20
KEY_TAKEUP = 0.06


def block(s0, s1, r0, r1, width):
    return md.Manifold.cube((r1 - r0, s1 - s0, width)).translate((-r1, -s1, -width / 2))


def side(poly, width):
    """Local section (s,r) to the complete assembly."""
    return prism(Polygon(poly), width, -width / 2).transform(
        [[0, -1, 0, 0], [-1, 0, 0, 0], [0, 0, -1, 0]]
    )


def transverse(profile, width):
    """Extrude a (Z,r) profile along the station axis."""
    return prism(Polygon(profile), width, KEY_CENTER - width / 2).transform(
        [[0, -1, 0, 0], [0, 0, -1, 0], [1, 0, 0, 0]]
    )


def cheeks():
    return block(MOUTH, 112.2, 3.05, 4.5, 6.60)


@lru_cache(None)
def body(sample=False):
    # Keep the size face and the outside of the loop. The spring replaces the
    # diamond and lower pin on the rear face. Fill the old 0.5 mm blind-end gap.
    g = grip._boot()
    if sample:
        g = g.trim_by_plane((0, 1, 0), -133.25)
    else:
        g += grip._loop()
    g -= m.rail(stem.slide(grip.RAIL_CLEAR), MOUTH - 1, SEAT)
    g -= grip._badge(grip.panel() - grip.island(), 1, 3.30, 2.1)
    g -= grip._badge(grip.panel(), 1, 3.70, 2.1)
    g -= grip._badge(grip.number(), 1, grip.SIZE_FLOOR, 1)
    # The open slot on the back has a thin, continuous floor over the stem.
    # Only the ramped tooth passes through that floor.
    # Carry both edges of the nail recess down to the first layer.
    g += cheeks()
    g -= block(102.5, 124.55, 2.98, 7, WIDTH + 0.54)
    g -= block(108.03, 110.80, 1.36, 5, 2.02)
    # Clearance underneath the nail tab, with the socket roof intact.
    g -= block(102.5, 106.15, 2.88, 6, 4.26)
    g -= block(122.82, 131.78, -1.80, 7, 5.60)
    g -= block(122.02, 123.30, 1.90, 7, WIDTH + 0.54)
    g -= block(
        KEY_CENTER - KEY_SLOT_HALF,
        KEY_CENTER + KEY_SLOT_HALF,
        -0.82,
        KEY_OUTER + KEY_TAKEUP,
        36,
    )
    return g.simplify(0.0003)


@lru_cache(None)
def leaf():
    # The full outer face is flat on the bed. The tab has a shallow undercut
    # on its inner face. The 1.20 mm beam bends along continuous extrusion lines.
    root = block(123.0, 131.60, -1.80, ARM_R, 5.20)
    slot = [
        (-4, KEY_INNER + 4 * TAPER),
        (4, KEY_INNER - 4 * TAPER),
        (4, 2.52),
        (-4, 2.52),
    ]
    root -= transverse(slot, 4.52)
    arm, tooth = blade()
    return (root + arm + tooth).simplify(0.0001)


@lru_cache(None)
def blade(tip_r=TIP_R):
    """Common ramp and lift tab, without the heel attachment."""
    arc = [
        (121.82 + 1.18 * np.sin(t), 2.12 + 1.18 * np.cos(t))
        for t in np.linspace(0, np.pi / 2, 21)
    ]
    arm = side(
        [
            (104.42, 4.5),
            (123.55, 4.5),
            (123.55, 2.12),
            *arc[::-1],
            (106.8, 3.30),
            (105.42, 3.83),
            (104.42, 3.83),
        ],
        WIDTH,
    )
    # A narrow cam face clears the ROUND hole even though the blade is wider.
    tooth = side(
        [
            (108.67, 3.48),
            (108.67, 2.23),
            (109.91, tip_r),
            (110.25, tip_r),
            (110.29, tip_r + 0.06),
            (110.29, 3.48),
        ],
        1.30,
    )
    # Round the perimeter for the stepped horizontal cross-hole, including
    # the offset of both the spring heel and the rail inside their pockets.
    tooth = tooth ^ post(1.60, 7, -5).rotate((0, 90, 0)).translate((0, -CROSS, 0))
    return arm, tooth


@lru_cache(None)
def key():
    """Retain the original wedge angle and both bearing faces at the heel.

    The uncut boot defines both end profiles. The longest edge faces the
    thumb loop and lies on the bed, so each higher layer steps inward.
    """
    half = 15.0
    blank = transverse(
        [
            (-half, KEY_INNER + half * TAPER),
            (half, KEY_INNER - half * TAPER),
            (half, KEY_OUTER),
            (-half, KEY_OUTER),
        ],
        KEY_WIDTH,
    )
    boot = grip._boot()
    for sign in (-1, 1):
        blank = blank ^ boot.translate((0, 0, sign * KEY_INSET))
    return blank.simplify(0.0001)


@lru_cache(None)
def rail_sample():
    # Same hole, tip, rail section and upright build direction as K01.
    return cam.bridge().trim_by_plane((0, -1, 0), 85.10) + block(
        85.10, 87.50, -4.5, 4.5, 12
    )


@lru_cache(None)
def subdivided():
    # Add stations along the blade so animation bends the beam, not just the tips.
    return leaf().refine_to_length(0.55)


def bend(points, lift):
    """Clamped beam with a rigid free extension, including tooth rotation."""
    x, y, z = points.T
    L = ROOT - CROSS
    q = np.maximum(ROOT + y, 0)
    u = np.minimum(q / L, 1)
    rise = lift * (0.5 * u * u * (3 - u) + 1.5 * np.maximum(q - L, 0) / L)
    slope = 1.5 * lift / L * u * (2 - u)
    c = 1 / np.sqrt(1 + slope * slope)
    dr = -x - NEUTRAL
    # The neutral axis shortens in projection as the beam bends.
    shift = 1.125 * lift**2 / L * (4 * u**3 / 3 - u**4 + u**5 / 5) + (
        1 - c
    ) * np.maximum(q - L, 0)
    return np.c_[-(NEUTRAL + dr * c + rise), y - dr * c * slope - shift, z]


@lru_cache(None)
def flex(lift):
    if not lift:
        return subdivided()
    return subdivided().warp_batch(lambda p: bend(p, lift))


def data(g):
    m = mesh_of(g)
    return {
        "v": np.round(m.vertices, 5).ravel().tolist(),
        "f": m.faces.ravel().tolist(),
    }


def export():
    for f in ["stl", "viewer", "checks"]:
        (OUT / f).mkdir(exist_ok=True, parents=True)
    models = {
        2: ("thumb_click", body(), (0, -90, 0)),
        20: ("spring", leaf(), (0, -90, 0)),
        21: ("key", key(), (90, 0, 0)),
        22: ("test_socket", body(True), (0, -90, 0)),
        23: ("rail_sample", rail_sample(), (-90, 0, 0)),
    }
    stats = {}
    for n, (name, g, angle) in models.items():
        obj = mesh_of(g.rotate(angle))
        obj.apply_translation(-obj.bounds[0])
        fn = f"{n:02}_{name}_x1.stl"
        obj.export(OUT / "stl" / fn)
        stats[fn] = {
            "size_mm": obj.extents.round(4).tolist(),
            "volume_mm3": round(float(obj.volume), 4),
            "triangles": len(obj.faces),
        }
    (OUT / "checks/parts.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(stats)
    rail = cam.bridge().trim_by_plane((0, -1, 0), 68)
    base = data(subdivided())
    raised = {
        "v": bend(np.reshape(base["v"], (-1, 3)), MAX_LIFT).round(5).ravel().tolist(),
        "f": base["f"],
    }
    section = data(subdivided().trim_by_plane((0, 0, -1), 0))
    section_up = {
        "v": bend(np.reshape(section["v"], (-1, 3)), MAX_LIFT)
        .round(5)
        .ravel()
        .tolist(),
        "f": section["f"],
    }
    model = {
        "sectionSpring": section,
        "sectionSpringUp": section_up,
        "body": data(body()),
        "rail": data(rail),
        "spring": base,
        "springUp": raised,
        "key": data(key()),
        "sectionKey": data(key().trim_by_plane((0, 0, -1), 0)),
        "section": data(body().trim_by_plane((0, 0, -1), 0)),
        "sectionRail": data(rail.trim_by_plane((0, 0, -1), 0)),
    }
    (OUT / "viewer/model.json").write_text(json.dumps(model, separators=(",", ":")))
    for a, b in [
        (body(), leaf()),
        (body(), key()),
        (leaf(), key()),
        (cam.bridge(), body()),
        (cam.bridge(), leaf()),
    ]:
        assert (a ^ b).volume() < 1e-6


if __name__ == "__main__":
    export()
