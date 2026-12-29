"""Rigid contact, elastic motion envelope, service-tool and moving wire checks.

Run with python -m design.products.blockdiamond.compact.pin_checks.
This tests geometry. It does not predict the actual springback, insertion
force, life or strength of a particular PETG print.
"""

import json
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import product

import manifold3d as md
import numpy as np

from design.components.hardware import wire
from design.core.geometry import mesh_of

from .. import assembly as a
from .. import model as m
from ..direct.checks import wire_hits
from ..fit import cam as stem
from ..fit import cover
from ..fit.checks import taut
from . import cam, draw_lock, stack
from . import snap_guide as j
from .pin_sample import coupon


def free(one, two, where):
    overlap = one ^ two
    assert overlap.status() == md.Error.NoError and overlap.volume() < 1.0e-6, (
        where,
        overlap.volume(),
    )


def blocked(one, two, where):
    overlap = one ^ two
    assert overlap.status() == md.Error.NoError and overlap.volume() > 0.0001, (
        where,
        overlap.volume(),
    )


def shifted(g, dx=0, dy=0, dz=0):
    return g.translate((float(dx), float(dy), float(dz)))


def slide():
    p, guide, rail = j.pin(), j.guide(), j.rail()
    for solid in (p, rail, guide, coupon()):
        assert mesh_of(solid).is_volume
    free(p, guide, "guide")
    free(p, rail, "rail")
    free(rail, guide, "installed")
    free(guide, stem.guide_channels(), "wire passages unchanged")
    # The slot is the only new stem feature and the full insertion path
    # passes through the unchanged spiral and trigger.
    ref = draw_lock.rail(upper_pin=False)
    assert (rail - ref).volume() < 1e-6
    assert abs((ref - rail).volume() - (ref ^ j.tunnel(j.RAIL_HALF)).volume()) < 1e-6
    for offset in np.linspace(0, j.draw_lock.TIP - stem.ENTRY, 64):
        free(rail, shifted(guide, dy=-offset), "slide guide")
        free(rail, shifted(stem.trigger(), dy=-offset), "slide trigger")
    # Check the two limiting lateral positions in the guide.
    for side in (1, -1):
        for offset in (0, side * 0.2):
            free(shifted(rail, dz=offset), guide, "side clearance")
    before = draw_lock.rail().rotate((90, 0, 0)).slice(-j.A).area()
    after = rail.rotate((90, 0, 0)).slice(-j.A).area()
    assert after >= before
    return {
        "retained_section_mm2": round(after, 4),
        "old_section_mm2": round(before, 4),
        "pin_to_cable_void_mm": round(p.min_gap(stem.guide_channels(), 5.0), 4),
        "guide_clearance_to_tunnel_mm": round(
            j.tunnel().min_gap(stem.guide_channels(), 5.0), 4
        ),
    }


def spring():
    g, r, p = j.guide(), j.rail(), j.pin()
    # Contact moves continuously up the nose. Concentrate samples at the
    # entry, pass between guide and stem, and final shoulder release.
    d = np.unique(
        np.r_[
            np.linspace(0, 12.5, 101),
            np.linspace(0, 0.18, 37),
            np.linspace(8.7, 10.5, 51),
        ]
    )
    shapes = {}
    for x in d:
        q = j.squeeze(x)
        if q not in shapes:
            shapes[q] = j.pressed(q)
        z = shifted(shapes[q], -x)
        for obstacle in (g, r):
            free(z, obstacle, ("entry", x, q))
    # Push and pull against the two opposite mechanical stops. The two
    # shoulders must each resist withdrawal at either lateral limit.
    for x in np.linspace(-j.PLAY, 0, 11):
        free(shifted(p, x), g, ("axial play", x))
    blocked(shifted(p, 0.01), g, "head")
    contacts = []
    delta = 0.015
    for dy, dz in product((-0.12, 0, 0.12), (-0.16, 0, 0.16)):
        moved = shifted(p, -j.PLAY - delta, dy, dz)
        # The test uses just the tapered ends; no credit for binding in the bore.
        for sign in (-1, 1):
            arm = moved.trim_by_plane((1, 0, 0), j.LEDGE - delta).trim_by_plane(
                (0, sign, 0), -j.A * sign
            )
            patch = (arm ^ g).volume() / delta
            assert patch > 0.23, (dy, dz, sign, patch)
            contacts.append(patch)
    # The max service deflection clears an undersize bore and leaves an air gap.
    pin = j.pressed(j.SQUEEZE)
    tight = j.tunnel(j.THROAT - 0.065) ^ md.Manifold.cube(
        (j.LEDGE - j.SEAT, 8, 8)
    ).translate((j.SEAT, -j.A - 4, -4))
    barrel = md.Manifold.cube((j.LEDGE - j.SEAT, 8, 8)).translate(
        (j.SEAT, -j.A - 4, -4)
    )
    for dx in np.linspace(0, 12, 81):
        q = shifted(pin, -dx)
        free(q, g, "tight guide")
        free(q, r, "tight rail")
        free(q, barrel - tight, "undersized opening")
    vv = mesh_of(pin).vertices
    gap = float(2 * np.min(abs(vv[vv[:, 0] > j.SHOULDER - 0.01, 1] + j.A)))
    assert gap > 0.115
    assert j.FACE + j.HEAD - j.PLAY >= 0.20 and j.FACE - j.END >= 0.20
    return {
        "insertion_samples": len(d),
        "tight_samples": 81,
        "axial_play_mm": j.PLAY,
        "front_inset_mm": round(j.FACE - j.END, 3),
        "minimum_back_inset_mm": round(j.FACE + j.HEAD - j.PLAY, 3),
        "hook_overlap_per_side_mm": round(j.TIP - j.THROAT, 4),
        "minimum_offset_hook_contact_mm2": round(min(contacts), 4),
        "arm_width_mm": round(j.SHAFT - j.GAP / 2, 3),
        "compressed_gap_mm": round(gap, 4),
        "maximum_service_deflection_per_arm_mm": j.SQUEEZE,
        "nominal_insertion_deflection_mm": round(j.squeeze(1), 4),
        "beam_strain_estimate_percent": round(
            150 * (j.SHAFT - j.GAP / 2) * j.SQUEEZE / (j.SHOULDER - j.ROOT) ** 2, 3
        ),
    }


def service():
    # Model two 0.38 mm fine blades on the flat lands. The jaws are
    # held parallel while their leading corners contact the hook lands.
    g = j.guide()
    r = j.rail()
    for amt, dx in [
        *((v, 0) for v in np.linspace(0, j.SQUEEZE, 12)),
        *((j.SQUEEZE, d) for d in np.linspace(0, 0.22, 12)),
    ]:
        pin = shifted(j.pressed(amt), -dx)
        for sign in (-1, 1):
            # The inner edge at X=4.48 bears on the end of the land.
            h = j.TIP - amt * (1 + 1.5 * (4.48 - j.SHOULDER) / (j.SHOULDER - j.ROOT))
            y = h if sign == 1 else -h - 0.38
            tool = md.Manifold.cube((6, 0.38, 0.85)).translate(
                (4.48 - dx, y - j.A, -0.425)
            )
            for solid in (g, r, pin):
                free(tool, solid, ("service", amt, dx, sign))
    # Once the ledges are past, push both noses with a narrow, flat drift
    # until the back of the head is accessible. No tool remains in the guide.
    for dx in np.linspace(0.22, 1.35, 21):
        tool = md.Manifold.cube((5, 2.45, 1.0)).translate(
            (j.END - dx, -j.A - 1.225, -0.5)
        )
        for solid in (g, r, shifted(j.pressed(j.squeeze(dx)), -dx)):
            free(tool, solid, ("drift", dx))
    return {
        "jaw_thickness_mm": 0.38,
        "release_push_mm": 0.22,
        "tool_envelope_checks": 45,
        "exposed_head_mm": round(1.35 - j.FACE - j.HEAD, 3),
    }


@lru_cache(None)
def fixed():
    return [
        a.Item(key, g, m.BLACK)
        for key, g in [
            ("01_snap_rail", j.rail()),
            ("03_snap_guide", j.guide()),
            ("04_snap_pin", j.pin()),
            ("02_draw_loop", draw_lock.loop()),
            ("26_wedge", draw_lock.wedge()),
            ("bolt", draw_lock.hardware()[0]),
            ("nut", draw_lock.hardware()[1]),
        ]
    ]


def pose(i):
    t = i / 46
    spec = cam.SIZES["blue"]
    s = cam.travel(spec, t)
    slide = shifted(stem.trigger(), dy=-s)
    spiral = (
        cover.sleeve(stem.GUARD + s)
        .rotate((-90, 0, 0))
        .translate((0, -stem.BAR - s, 0))
    )
    pieces = [
        *fixed(),
        a.Item("05_trigger", slide, m.BLACK),
        a.Item("13_spiral", spiral, m.BLACK),
    ]
    assert not a.overlaps(pieces), i
    for play in ((0, 0), *product((-stack.PLAY, stack.PLAY), repeat=2)):
        paths = {
            (side, sign): cam.lead(spec, t, side, sign, play[(sign + 1) // 2])[0]
            for side, sign in product((-1, 1), repeat=2)
        }
        for routes in (paths, {k: taut(p) for k, p in paths.items()}):
            wire_hits(pieces, routes)
    return s


def audit():
    report = {"fit": slide(), "snap": spring(), "service": service()}
    print(report, flush=True)
    with ProcessPoolExecutor(6) as pool:
        values = list(pool.map(pose, range(47)))
    assert np.min(np.diff(values)) >= 0 and abs(values[-1] - 12.30) < 0.01
    report["cables"] = {
        "wire_diameter_mm": wire.WIRE,
        "positions": 47,
        "axle_offsets": 5,
        "lead_shapes": 2,
        "channels": 4,
        "travel_mm": round(values[-1], 4),
    }
    report["scope"] = (
        "Rigid geometry and prescribed deflection. Beam estimate excludes root concentration. Physical fit, rattle, insertion force and repeated use are untested."
    )
    return report


if __name__ == "__main__":
    j.OUT.mkdir(parents=True, exist_ok=True)
    (j.OUT / "checks").mkdir(exist_ok=True)
    results = audit()
    (j.OUT / "checks/geometry.json").write_text(json.dumps(results, indent=2) + "\n")
    print(results, flush=True)
