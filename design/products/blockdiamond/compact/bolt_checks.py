"""Fit, assembly and service checks for the bolted Blue .3 thumb spring."""

import json
from functools import lru_cache
from itertools import combinations, product

import numpy as np

from design.components.hardware import screw
from design.core.geometry import mesh_of, post

from ..fit import cam as stem
from . import bolt_loop as b
from . import cam, click


def clear(a, b, why):
    vol = (a ^ b).volume()
    assert vol < 1e-6, (why, vol)


@lru_cache(None)
def lifted(amount):
    return b.spring().warp_batch(lambda v: click.bend(v, amount))


def audit():
    rail = cam.bridge()
    loop = b.body()
    arm = b.leaf()
    bolt, nut = b.hardware()
    for a, other in combinations((arm, loop, rail, bolt, nut), 2):
        clear(a, other, "assembled")
    for piece in (arm, loop, bolt, nut, b.body(True), click.rail_sample()):
        assert mesh_of(piece).is_volume
    for g in (bolt, nut):
        assert (g - b.blank()).volume() < 1e-6
    # The loft is tessellated to 0.001 mm. Any residual volume can only
    # occupy this tolerance band at the flat rear face.
    residual = arm - b.blank()
    assert residual.is_empty() or residual.bounding_box()[3] <= -click.ARM_R + 0.001
    assert np.isclose(bolt.bounding_box()[5], b.SEAT + screw.HEAD_HEIGHT)
    assert np.isclose(nut.bounding_box()[2] - bolt.bounding_box()[2], b.PAST)
    assert b.PAST > 0.35
    # Use the complete square-drive access path, including a 6.4 mm shank.
    driver = b.position(post(6.4, 38, b.SEAT + screw.HEAD_HEIGHT))
    for g in (loop, arm, bolt):
        clear(g, driver, "driver path")
    # Drop into the deep part of the socket, then slide the toe under its lip.
    for dx in np.linspace(10, 0, 25):
        clear(loop, arm.translate((-dx, -b.SLIDE, 0)), ("seat", dx))
    for dy in np.linspace(-b.SLIDE, 0, 30):
        clear(loop, arm.translate((0, dy, 0)), ("register", dy))
    # The hardware models use thread envelopes. The nut loads without turning.
    for delta in np.linspace(23, 0, 47):
        cap = nut.translate((0, 0, -delta))
        for g in (arm, loop):
            clear(g, cap, ("nut", delta))
        threaded = bolt.translate((0, 0, delta))
        for g in (arm, loop, nut):
            clear(g, threaded, ("screw", delta))
    # A half-flat rotation would let an unrestrained nut turn.
    turned = nut.translate((-b.X, b.S, 0)).rotate((0, 0, 30)).translate((b.X, -b.S, 0))
    assert (turned ^ loop).volume() > 0.1
    # The previous heel could pivot about the screw far enough to bypass the
    # tooth without bending the spring. The new toe must stop that motion.
    rocked = (
        arm.translate((-b.X, b.S, 0))
        .rotate((0, 0, 1.8))
        .translate((b.X - 0.18, -b.S, 0))
    )
    assert (rocked ^ loop).volume() > 0.1
    # Also try a diagonal pull with the heel moved off center. In the first
    # design the tilted tooth cleared the far edge of a laterally shifted stem.
    for angle, dx, dy in [(1.325, -0.0964, -0.257), (1.475, -0.10715, -0.541)]:
        cocked = (
            arm.translate((-b.X, b.S, 0))
            .rotate((0, 0, angle))
            .translate((b.X + dx, -b.S + dy, 0))
        )
        assert (cocked ^ rail.translate((0.21, 2, 0))).volume() > 0.005
    for shift in (-0.21, 0.21):
        clear(
            lifted(b.MAX_LIFT),
            rail.translate((shift, 4, 0)),
            ("release clearance", shift),
        )
    # Check normal insertion and lift plus room to remove the arm with the bolt out.
    paths = b.paths()
    for name, trajectory in paths.items():
        for dy, lift in trajectory:
            flex = lifted(lift)
            clear(flex, rail.translate((0, dy, 0)), (name, dy, lift))
    for value in np.linspace(0, b.MAX_LIFT, 21):
        for g in (bolt, nut, loop):
            clear(g, lifted(value), ("lift", value))
    for x, z, dy, dz in product(
        (-0.21, 0.21), (-0.21, 0.21), (-0.18, 0.18), (-0.18, 0.18)
    ):
        clear(
            arm.translate((0, dy, dz)),
            rail.translate((x, 0, z)),
            ("stem play", x, z, dy, dz),
        )
    assert (rail.translate((0, 0.9, 0)) ^ arm).volume() > 0.10
    for pos in np.linspace(0, 1, 47):
        trigger = stem.trigger().translate((0, -cam.travel(cam.SIZES["blue"], pos), 0))
        for g in (loop, arm, bolt, nut):
            clear(trigger, g, ("trigger", pos))
    return {
        "engagement_mm": round(1.90 - b.TIP_R, 3),
        "max_lift_mm": b.MAX_LIFT,
        "grip_mm": 2 * b.SEAT,
        "thread_projection_mm": round(b.PAST, 3),
        "plastic_under_each_seat_mm": round(b.SEAT - b.HEEL / 2 - b.SIDE_CLEAR, 3),
        "nominal_rear_wall_mm": round(4.5 + b.X - b.NUT_POCKET_AF / 2, 3),
        "attachment_center_below_rail_mm": round(b.S - click.SEAT, 3),
        "screw_length_mm": b.TRIGGER_SCREW,
        "screw_head_diameter_mm": screw.HEAD_DIAMETER,
        "screw_head_height_mm": screw.HEAD_HEIGHT,
        "nut_across_flats_mm": screw.NUT_AF,
        "nut_height_mm": screw.NUT_H,
        "axial_driver_clear_mm": 6.4,
        "spring_install_samples": 55,
        "fastener_install_samples_per_side": 47,
        "trigger_samples": 47,
        "play_checks": 16,
        "insert_samples": len(paths["insert"]),
        "release_samples": len(paths["release"]),
        "former_rocking_pose_blocked": True,
        "scope": "Nominal CAD motion and envelope checks. No torque, strength, elasticity, sound or physical print test.",
    }


if __name__ == "__main__":
    result = audit()
    print(result)
    (b.OUT / "checks/assembly.json").write_text(json.dumps(result, indent=2) + "\n")
