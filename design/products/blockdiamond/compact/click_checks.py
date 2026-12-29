"""Nominal assembly, retention and lift sweep for the Blue .3 trial latch."""

import json
from itertools import pairwise, product

import numpy as np

from ..fit import cam as stem
from . import cam
from . import click as c


# A continuous approach up the ramp, then a short drop as the round hole clears.
def paths(*, approach=8.08, raised_at=7.36, ride=0.79, release=c.MAX_LIFT):
    def sweep(knots):
        a = np.asarray(knots)
        return np.round(
            np.vstack(
                [np.linspace(i, j, 15, endpoint=False) for i, j in pairwise(a)]
                + [a[-1]]
            ),
            5,
        ).tolist()

    return {
        "insert": sweep(
            [(18, 0), (approach, 0), (raised_at, ride), (0.48, ride), (0.35, 0), (0, 0)]
        ),
        "release": sweep(
            [
                (0, 0),
                (0, release),
                (1.3, release),
                (8.32, release),
                (8.6, 0),
                (18, 0),
            ]
        ),
    }


def check_profile(body, arm, key):
    """Check both ends under axial variation, including the taper take-up."""
    boot = c.grip._boot()
    sleeve = boot + c.cheeks()
    tab = arm.trim_by_plane((0, 1, 0), -107.0)
    assert (tab - sleeve).volume() < 1e-6
    assert abs(tab.bounding_box()[0] - c.grip.BACK) < 1e-6
    play = c.KEY_SLOT_HALF - c.KEY_WIDTH / 2
    takeup = c.KEY_TAKEUP / c.TAPER
    assert takeup <= c.KEY_WINDOW
    # Shift to touch both sides of the nominal wedge seat. The key can
    # travel this far along its insertion axis without piercing the boot.
    for u in np.linspace(0, 1, 11):
        seated = key.translate((-u * c.KEY_TAKEUP, 0, -u * takeup))
        for g in (body, arm):
            assert (seated ^ g).volume() < 1e-6
    for dx, dy, dz in product(
        (-c.KEY_TAKEUP, 0.0), (-play, play), (-c.KEY_WINDOW, c.KEY_WINDOW)
    ):
        shifted = key.translate((dx, dy, dz))
        assert (shifted - boot).volume() < 1e-6
    # The spare 04 pin enters from the narrow end of the key. Locate its
    # first contact, then check that it can uncover the other end for removal.
    pusher = (
        stem.dowel().rotate((0, 90, 0)).translate((-0.84, stem.CROSS - c.KEY_CENTER, 0))
    )
    lo, hi = -18.0, -12.0
    assert (pusher.translate((0, 0, hi)) ^ key).volume() > 0
    for _ in range(20):
        mid = (lo + hi) / 2
        if (pusher.translate((0, 0, mid)) ^ key).volume() > 1e-7:
            hi = mid
        else:
            lo = mid
    stroke = 4.0
    for dz in np.linspace(-6, stroke, 21):
        pin = pusher.translate((0, 0, lo + dz))
        for g in (body, arm, key.translate((0, 0, max(dz, 0)))):
            assert (pin ^ g).volume() < 1e-6
    bounds = key.bounding_box()
    return {
        "max_key_length_mm": round(bounds[5] - bounds[2], 4),
        "nominal_end_inset_mm": c.KEY_INSET,
        "checked_depth_variation_mm": c.KEY_WINDOW,
        "checked_station_play_mm": round(play, 3),
        "nominal_wedge_takeup_mm": round(takeup, 4),
        "tab_flush_at_rest": True,
        "spare_pin_push_stroke_mm": stroke,
    }


def main():
    out = c.OUT
    traj = paths()
    body = c.body()
    rail = c.rail_sample()
    arm = c.leaf()
    key = c.key()

    def clear(a, b, context):
        volume = (a ^ b).volume()
        assert volume < 1e-6, (context, volume)

    for d in np.linspace(10, 0, 24):
        clear(body, arm.translate((-d, 0, 0)), ("fit spring", d))
    for dz in np.linspace(30, 0, 41):
        for part in (body, arm):
            clear(part, key.translate((0, 0, dz)), ("fit key", dz))
    for g in (body, arm, key):
        clear(g, cam.bridge(), "K01")
    for val in np.linspace(0, c.MAX_LIFT, 23):
        clear(c.flex(val), body, ("body", val))
        clear(c.flex(val), key, ("key", val))
    for name, path in traj.items():
        for dy, lift in path:
            clear(c.flex(lift), rail.translate((0, dy, 0)), (name, dy, lift))
    # Probe four corners of the permitted square of lateral play for catch fit.
    for x, z in product((-0.21, 0.21), repeat=2):
        shifted = rail.translate((x, 0, z))
        clear(arm, shifted, ("seat", x, z))
        clear(c.flex(c.MAX_LIFT), shifted.translate((0, 4, 0)), ("release", x, z))
    for x, z, dy, dz in product(
        (-0.21, 0.21), (-0.21, 0.21), (-0.18, 0.18), (-0.20, 0.20)
    ):
        shifted = rail.translate((x, 0, z))
        clear(arm.translate((0, dy, dz)), shifted, ("stacked play", x, z, dy, dz))
    locked = (arm ^ rail.translate((0, 0.9, 0))).volume()
    assert locked > 0.1
    for t in np.linspace(0, 1, 47):
        trigger = stem.trigger().translate((0, -cam.travel(cam.SIZES["blue"], t), 0))
        for g in (body, arm, key):
            clear(g, trigger, ("trigger", t))
    report = {
        "profile": check_profile(body, arm, key),
        "insertion_poses": len(traj["insert"]),
        "release_poses": len(traj["release"]),
        "spring_fit_poses": 24,
        "key_fit_poses": 41,
        "trigger_poses": 47,
        "combined_play_corners": 16,
        "blocked_pull_intersection_at_0_9mm_mm3": round(locked, 5),
        "spring_length_mm": c.ROOT - c.CROSS,
        "stem_engagement_mm": c.SEAT - c.MOUTH,
        "tooth_penetration_mm": round(1.90 - c.TIP_R, 3),
        "nominal_peak_strain_pct": round(
            150 * c.THICK * c.MAX_LIFT / (c.ROOT - c.CROSS) ** 2, 3
        ),
        "scope": "Prescribed elastic motion, ideal solids. No physical retention, wear, sound, fracture or release-force results.",
    }
    (out / "viewer/trajectory.json").write_text(json.dumps(traj))
    (out / "checks/motion.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    main()
