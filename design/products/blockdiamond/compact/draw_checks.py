"""Check the draw joint, including the force path, insertion and release.

The CAD test uses rigid, nominal surfaces. It does not simulate friction,
contact force, twist, FDM shrinkage, wear or deformation.
"""

import json
from itertools import combinations, product

import numpy as np

from design.components.hardware import screw
from design.core.geometry import mesh_of, post

from ..fit import cam as stem
from . import cam, direct_lock
from . import draw_lock as j
from .lock_checks import contact


def free(a, b, context):
    # The loft of the loop is simplified to 0.0002 mm. Coincident faces can
    # have small residual Boolean volume on this scale.
    volume = (a ^ b).volume()
    assert volume < 2e-5, (context, volume)


def blocked(a, b, context):
    volume = (a ^ b).volume()
    assert volume > 0.0001, (context, volume)


def move(item, x=0, lift=0, z=0):
    return item.translate((float(x), float(lift), float(z)))


def audit():
    rail, loop, w = j.rail(), j.loop(), j.wedge()
    bolt, nut = j.hardware()
    for g in (rail, loop, w, j.loop(True), j.rail(True), bolt, nut):
        assert mesh_of(g).is_volume
    for a, b in combinations((rail, loop, w, bolt, nut), 2):
        free(a, b, "assembled")
    for item in (bolt, nut, w):
        for small in (True, False):
            assert (item - direct_lock.blank(small)).volume() < 1e-6
    driver = j.seat(post(6.40, 35, j.SEAT + screw.HEAD_HEIGHT))
    for g in (rail, loop, w, bolt, nut):
        free(g, driver, "bit access")
    # Cross-section locations prevent a wrong angle from looking engaged.
    rotated = (
        nut.translate((0, j.STATION, -j.OFFSET))
        .rotate((30, 0, 0))
        .translate((0, -j.STATION, j.OFFSET))
    )
    blocked(rotated, loop, "nut flats")
    blocked(rail.rotate((0, 180, 0)), bolt, "reversed stem")
    blocked(direct_lock.rail(), w, "previous stem")
    blocked(
        w.translate((0, j.STATION, -j.OFFSET))
        .rotate((180, 0, 0))
        .translate((0, -j.STATION, j.OFFSET)),
        loop,
        "reversed wedge",
    )
    # First the stem enters. Insert the keyed wedge and nut from +X.
    # The screw is last. Removal reverses the same swept paths.
    for small in (True, False):
        holder, stick = j.loop(small), j.rail(small)
        for y in np.linspace(j.WITHDRAW, 0, 35):
            free(holder, move(stick, lift=y), ("slide", y))
        for gap in (0, j.DRAW):
            r = move(stick, lift=gap)
            seat_wedge = move(w, x=gap)
            for step in np.linspace(0, 18, 37):
                for item in (
                    move(w, x=gap + step),
                    move(nut, x=gap + step),
                    move(bolt, x=-step),
                ):
                    free(item, r, ("insert through rail", gap, step))
                    free(item, holder, ("insert through socket", gap, step))
                free(move(nut, x=gap + step), seat_wedge, "nut path")
                free(move(bolt, x=-step), seat_wedge, "screw path")
                free(move(bolt, x=-step), move(nut, x=gap), "thread envelope")
        # The housing must constrain the two reaction surfaces. Show this
        # with a 10 micron perturbation, not just a collision-free animation.
        blocked(move(stick, lift=-0.01), holder, "end stop")
        blocked(move(stick, x=-0.01), holder, "rail back")
        blocked(move(w, lift=0.01), holder, "wedge guide")
        for gap in np.linspace(j.DRAW, 0, 41):
            r = move(stick, lift=gap)
            key = move(w, x=gap)
            n = move(nut, x=gap)
            for part in (r, key, n):
                free(part, holder, "travel in loop")
                free(part, bolt, "shank clearance")
            free(r, n, "nut clearance")
            free(key, n, "wedge to nut")
            free(key, r, "paired ramps")
            blocked(move(r, lift=0.01), key, "stop withdrawal")
            blocked(move(key, x=-0.01), r, "ramp handoff")
            blocked(move(n, x=-0.01), key, "nut drives wedge")
    # Allow the loose stem to settle across the full width of its guide
    # before the final draw. Z perturbations also test the side of the notch.
    for dx, gap, z in product((0, 0.21, 0.42), (0, 0.2, 0.4), (-0.21, 0, 0.21)):
        r = move(rail, x=dx, lift=gap, z=z)
        key = move(w, x=gap + dx)
        free(bolt, r, "shank to displaced stem")
        free(key, r, "displaced ramp")
        blocked(move(r, lift=0.01), key, "contact under offset")
        free(loop, key, "wedge travel reserve")
    # Check new 01 against the original trigger and guide.
    assert (cam.bridge() - rail).volume() < 1e-6
    assert (rail - cam.bridge()).trim_by_plane((0, 1, 0), -j.MOUTH).volume() < 1e-6
    for moving in (stem.guide(), stem.trigger()):
        for d in np.linspace(0, j.TIP - 25, 55):
            free(rail, move(moving, lift=-d), "pass-through")
    for t in np.linspace(0, 1, 47):
        trigger = move(stem.trigger(), lift=-cam.travel(cam.SIZES["blue"], t))
        for g in (rail, loop, bolt, nut, w):
            free(g, trigger, "trigger")
    # Minimum area over the entire notch and ramp, including the sharp
    # beginning of the pocket. This is a geometry check, not a strength test.
    transverse = rail.rotate((90, 0, 0))
    sections = [
        transverse.slice(-j.STATION - s).area() for s in np.arange(-3.0, 5.50, 0.005)
    ]
    area = min(sections)
    assert area > stem.slide().area / 2
    # Once tight the draw must be blocked by the wedge, not the threads.
    assert contact(rail, bolt) > j.DRAW + 0.15
    assert j.PAST > j.DRAW
    return {
        "insertion_steps": 35,
        "hardware_steps": 37,
        "draw_positions": 41,
        "trigger_positions": 47,
        "tested_open_gap_mm": j.DRAW,
        "nominal_closed_gap_mm": 0.0,
        "perturbation_blocked_mm": 0.01,
        "nominal_turns": round(j.DRAW / (screw.INCH / 32), 4),
        "nominal_past_nut_mm": round(j.PAST, 4),
        "head_inset_mm": round(-j.BACK - j.SEAT - screw.HEAD_HEIGHT, 4),
        "screw_tip_inset_mm": round(j.FRONT + j.SEAT - j.TRIGGER_SCREW, 4),
        "screw_only_travel_mm": contact(rail, bolt),
        "minimum_stem_area_mm2": round(area, 4),
        "stem_area_unmodified_mm2": round(stem.slide().area, 4),
        "scope": "Rigid CAD contact. No physical fit, torque, friction, wear, creep or strength tests.",
    }


if __name__ == "__main__":
    result = audit()
    print(result, flush=True)
    (j.OUT / "checks").mkdir(parents=True, exist_ok=True)
    (j.OUT / "checks/assembly.json").write_text(json.dumps(result, indent=2) + "\n")
