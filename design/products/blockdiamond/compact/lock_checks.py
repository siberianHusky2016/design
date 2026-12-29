"""Geometric fit and removal tests for the Blue .3 rigid thumb joint."""

import json
from itertools import combinations, product

import numpy as np

from design.components.hardware import screw
from design.core.geometry import mesh_of, post

from ..fit import cam as stem
from ..fit import grip
from . import cam
from . import direct_lock as j


def clear(a, b, where):
    volume = (a ^ b).volume()
    assert volume < 1e-6, (where, volume)


def contact(rail, bolt, radial=0):
    """First nominal contact, measured in the stem withdrawal direction."""
    lo, hi = 0.0, 2.0
    for _ in range(21):
        mid = (lo + hi) * 0.5
        if (rail.translate((0, mid, radial)) ^ bolt).volume() > 1e-8:
            hi = mid
        else:
            lo = mid
    return round(hi, 4)


def audit():
    loop, rail = j.loop(), j.rail()
    bolt, nut = j.hardware()
    for x in (loop, rail, j.rail(True), j.loop(True), bolt, nut):
        assert mesh_of(x).is_volume
    for a, b in combinations((loop, rail, bolt, nut), 2):
        clear(a, b, "seated")
    for g in (bolt, nut):
        assert (g - j.blank()).volume() < 1e-6
        assert (g - j.blank(True)).volume() < 1e-6
    # A joint is assembled with the rail bottomed, then the hardware comes
    # across the notch. Do not assume a seated screw can pass the uncut tip.
    for short in (True, False):
        holder = j.loop(short)
        shank = j.rail(short)
        for lift in np.linspace(j.WITHDRAW, 0, 35):
            clear(shank.translate((0, lift, 0)), holder, ("insert", lift))
        for dx in np.linspace(24, 0, 49):
            moving_nut = nut.translate((dx, 0, 0))
            moving_screw = bolt.translate((-dx, 0, 0))
            for g in (holder, shank):
                clear(g, moving_nut, ("nut", dx))
                clear(g, moving_screw, ("screw", dx))
            clear(nut, moving_screw, "threads")
    rotated = (
        nut.translate((0, j.STATION, -j.OFFSET))
        .rotate((30, 0, 0))
        .translate((0, -j.STATION, j.OFFSET))
    )
    assert (rotated ^ loop).volume() > 0.1
    driver = j.seat(post(6.40, 35, j.SEAT + screw.HEAD_HEIGHT))
    for g in (loop, rail, nut, bolt):
        clear(g, driver, "driver")
    assert np.isclose(bolt.bounding_box()[3] - nut.bounding_box()[3], j.PAST)
    # A positive stop must remain even if the stem and screw both shift away.
    # Scope: offsets only. The screw can't exploit the full clearance in
    # practice because its head and nut are also constrained in their wells.
    budget = j.R - screw.THREAD / 2
    assert j.ENGAGEMENT - budget - grip.RAIL_CLEAR > 0.6
    for offset, shift in product(
        (-grip.RAIL_CLEAR, 0, grip.RAIL_CLEAR), (-budget, 0, budget)
    ):
        moved = bolt.translate((0, 0, shift))
        assert (moved ^ rail.translate((0, 2, offset))).volume() > 0.1
    assert j.PULL <= contact(rail, bolt) < j.PULL + 0.01
    for offset in (-grip.RAIL_CLEAR, 0, grip.RAIL_CLEAR):
        clear(rail.translate((0, 0, offset)), bolt, ("seating lateral", offset))
    # A backwards installation must not look locked.
    inverted = rail.rotate((0, 180, 0))
    assert (inverted ^ bolt).volume() > 1.0
    ordinary = stem.slide()
    notch = rail.rotate((90, 0, 0)).slice(-j.STATION).area()
    centered = cam.bridge(j.TIP, False) - post(2 * j.R, 24, -12).rotate(
        (0, 90, 0)
    ).translate((0, -j.STATION, 0))
    centered_area = centered.rotate((90, 0, 0)).slice(-j.STATION).area()
    assert 0.75 < notch / ordinary.area < 0.77 and centered_area < 0.18 * ordinary.area
    # The new plain end must still pass through the original guide and trigger.
    moving = [stem.trigger(), stem.guide()]
    for distance in np.linspace(0, j.TIP - 25, 55):
        for g in moving:
            clear(rail, g.translate((0, -distance, 0)), ("slide", distance))
    for t in np.linspace(0, 1, 47):
        y = cam.travel(cam.SIZES["blue"], t)
        trigger = stem.trigger().translate((0, -y, 0))
        for g in (loop, rail, bolt, nut):
            clear(g, trigger, ("travel", t))
    assert (rail - cam.bridge()).trim_by_plane((0, 1, 0), -j.MOUTH).volume() < 1e-6
    assert (cam.bridge() - rail).volume() < 1e-6
    return {
        "sampled_insertions_per_pair": 35,
        "hardware_positions_per_pair": 49,
        "trigger_positions": 47,
        "nominal_contact_mm": contact(rail, bolt),
        "engagement_mm": j.ENGAGEMENT,
        "minimum_overlap_at_opposing_offsets_mm": round(
            j.ENGAGEMENT - budget - grip.RAIL_CLEAR, 4
        ),
        "uncut_section_mm2": round(ordinary.area, 4),
        "notched_section_mm2": round(notch, 4),
        "centered_hole_section_mm2": round(centered_area, 4),
        "thread_past_nut_mm": round(j.PAST, 4),
        "head_inset_mm": round(-j.SEAT - screw.HEAD_HEIGHT - j.BACK, 4),
        "tip_inset_mm": round(j.FRONT - j.TRIGGER_SCREW + j.SEAT, 4),
        "nominal_seat_wall_mm": round(j.SEAT - 1.9 - grip.RAIL_CLEAR, 4),
        "scope": "Nominal solids and ideal rigid translations. No strength, torque, wear, sag or physical fit measurements.",
    }


if __name__ == "__main__":
    report = audit()
    print(report)
    (j.OUT / "checks").mkdir(parents=True, exist_ok=True)
    (j.OUT / "checks/assembly.json").write_text(json.dumps(report, indent=2) + "\n")
