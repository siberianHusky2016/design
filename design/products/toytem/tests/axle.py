"""Axle-only regressions for the shared sleeve, nut cap and two-inch screw."""

from dataclasses import replace

import numpy as np
from shapely import Polygon

from cams.Toytem.src.v3.check import clear
from design.components.hardware import screw

from ..interfaces import FACE, FLANGE_R, GAP, SLEEVE_R
from ..parts import axle
from ..parts.geometry import post


def check(cam):
    spec = cam.axle_spec
    old = replace(cam, axle_spec=axle.ORIGINAL)
    assert cam.axle_spec == axle.FLUSH
    assert np.isclose(spec.head_depth, screw.HEAD_HEIGHT)
    assert np.isclose(spec.nut_depth, screw.NUT_H)
    assert np.isclose(spec.span, screw.SCREW_LENGTH + screw.HEAD_HEIGHT)
    assert np.isclose(2 * FACE, 44.0) and np.isclose(8 * GAP, 0.80)
    assert (
        spec.head_end < old.axle_spec.head_end and spec.nut_end < old.axle_spec.nut_end
    )
    assert (
        spec.head_radius < old.axle_spec.head_radius
        and spec.nut_radius < old.axle_spec.nut_radius
    )

    # Keep all other service parts interchangeable, down to the print transforms.
    changed = set()
    for i, (before, after) in enumerate(
        zip(old.print_parts(), cam.print_parts(), strict=True), 1
    ):
        assert before[:2] == after[:2] and before[3] == after[3]
        if not np.isclose(before[2].volume(), after[2].volume()):
            changed.add(i)
        else:
            assert np.array_equal(
                before[2].to_mesh().vert_properties, after[2].to_mesh().vert_properties
            )
            assert np.array_equal(
                before[2].to_mesh().tri_verts, after[2].to_mesh().tri_verts
            )
    assert changed == {4, 5}

    bodies = {name: solid for name, _, solid, _ in cam.rigid(0)}
    hub, cap = bodies["Axle sleeve"], bodies["Nut cap"]
    bolt, nut = bodies["Axle screw"], bodies["Axle nut"]
    assert np.isclose(bolt.bounding_box()[5], hub.bounding_box()[5])
    assert np.isclose(nut.bounding_box()[2], cap.bounding_box()[2])
    assert np.isclose(bolt.bounding_box()[2], cap.bounding_box()[2])
    assert np.isclose(nut.bounding_box()[5], -spec.nut_seat)
    assert np.isclose(hub.bounding_box()[2], -FACE)
    assert np.isclose(cap.bounding_box()[5], -FACE)

    for part, sign, end in ((hub, 1, spec.head_end), (cap, -1, spec.nut_end)):
        assert len(part.decompose()) == 1
        land = part.slice(sign * (FACE + 0.1)).to_polygons()
        outer = max(np.linalg.norm(r, axis=1).max() for r in land)
        assert np.isclose(outer, FLANGE_R)
        # Sample just inside the narrowest edge, including all six hex corners.
        outside, inside = sorted(
            (Polygon(r) for r in part.slice(sign * (end - 0.001)).to_polygons()),
            key=lambda patch: -patch.area,
        )
        assert outside.contains(inside) and outside.boundary.distance(inside) > 0.85
    for z in np.linspace(-FACE + 0.1, FACE - 0.1, 17):
        rings = hub.slice(z).to_polygons()
        assert len(rings) == 2 and np.isclose(
            max(np.linalg.norm(r, axis=1).max() for r in rings), SLEEVE_R
        )
    # Full insertion and driver access, then prove that both hard stops exist.
    tool = post(3.3, spec.head_end, spec.head_end + 35)
    for step in np.linspace(0, screw.SCREW_LENGTH, 21):
        for body in (hub, cap):
            clear(bolt.translate((0, 0, step)), body, ("axle insertion", step))
            clear(nut.translate((0, 0, -step)), body, ("nut insertion", step))
            clear(tool.translate((0, 0, step)), body, ("axle tool", step))
    assert (hub ^ bolt.translate((0, 0, -0.1))).volume() > 0.01
    assert (cap ^ nut.translate((0, 0, 0.1))).volume() > 0.01
    print(
        f"Axle · {spec.span:.2f} mm overall, {spec.head_depth:.2f}/{spec.nut_depth:.2f} mm pockets, hardware flush. Only 04 and 05 changed.",
        flush=True,
    )
