"""Repeat Gold #2 rigid assembly checks. No strength or print tolerance model."""

from itertools import combinations

import numpy as np

import gold_2 as kit

g = kit.stem


def placed(item):
    return item.solid.transform(item.matrix[:3])


def clear(a, b, where):
    overlap = (a ^ b).volume()
    assert abs(overlap) < 1e-5, (where, overlap)


def axial_tool(diameter, start, end):
    """Sweep a round tool from the head toward the loop. D is positive down."""
    return (
        kit.a.post(diameter, end - start).rotate((90, 0, 0)).translate((0, -start, 0))
    )


def check_lengths(stem, nut):
    """Separate tip clearance from thread engagement on shorter screws."""
    # Probe the actual end wall on the screw axis. Sample the full diameter
    # through the longest tip, including the blind relief behind the nut.
    end = stem.ray_cast((0, -g.NUT_SEAT, 0), (0, -110, 0))[0]
    floor = -end.position[1]
    assert np.isclose(floor, g.TIP_DEPTH)
    far_face = -nut.bounding_box()[1]
    for length in np.arange(49, 52.01, 0.1):
        tip = g.HEAD_SEAT + length
        shaft = axial_tool(kit.a.THREAD, g.NUT_SEAT - 1, tip)
        clear(shaft, stem, ("threaded tip in relief", length))
        assert floor - tip > 1.39
        if length < far_face - g.HEAD_SEAT - 1e-5:
            assert tip < far_face  # This length cannot fully engage the nut.
    assert np.isclose(far_face - g.HEAD_SEAT, 50)
    assert np.isclose(floor - g.HEAD_SEAT - kit.SCREW_LENGTH, 2.6)
    print(
        "49–52 mm tip sweep, 50 mm reaches the far nut face. "
        "Tip clearance 2.60 mm at 50.8 mm and 1.40 mm at 52 mm"
    )


def check_fastener(stem, bridge, parked, bolt, nut, *, kit=kit):
    """Check the full insertion envelopes in the released head, including both axles."""
    assert np.allclose([g.HEAD_SEAT, g.NUT_SEAT], [47.0, 94.1])
    assert np.isclose(kit.a.NUT_AF, 7.9375)
    tip = -bolt.bounding_box()[1]
    nut_bottom = -nut.bounding_box()[1]
    assert np.isclose(tip - g.HEAD_SEAT, 50.8)
    assert np.allclose([-nut.bounding_box()[4], nut_bottom], [g.NUT_SEAT, 97])
    assert np.isclose(tip - nut_bottom, 0.8)

    # Insert with one point leading, the flats between the sides of the slot.
    # Center the nut in its available thickness before taking up the clearance.
    x0, y0, z0, x1, y1, z1 = nut.bounding_box()
    assert np.allclose(
        [x1 - x0, z1 - z0], [2 * kit.a.NUT_AF / np.sqrt(3), kit.a.NUT_AF]
    )
    axial_gap = (g.SLOT_HEIGHT - (y1 - y0)) / 2
    flat_gap = (g.NUT_SLOT - (z1 - z0)) / 2
    assert min(axial_gap, flat_gap) > 0.19
    for shift in np.linspace(16, 0, 65):
        entering = nut.translate((shift, -axial_gap, 0))
        for part in (stem, bridge, parked):
            clear(entering, part, ("side-load nut", shift))
        assert entering.min_gap(stem, 0.25) > 0.19
    for shift in np.linspace(axial_gap, 0, 9):
        clear(nut.translate((0, -shift, 0)), stem, "draw nut up to seat")
    # The pocket flats must prevent the nut from turning through half a hex face.
    for angle in (-30, 30):
        assert (nut.rotate((0, angle, 0)) ^ stem).volume() > 0.01
    check_lengths(stem, nut)

    # The union of all head positions is a cylinder ending at the bearing face.
    # Include the tip's entire path through the pilot, rail, nut and blind end.
    head_path = axial_tool(7.0, -60, g.HEAD_SEAT)
    shank_path = axial_tool(3.5052, -60, tip)
    driver = axial_tool(6.4, -60, -bolt.bounding_box()[4])
    other = [placed(item) for item in kit.build()[3:]]
    for part in [stem, bridge, parked, nut, *other]:
        clear(head_path, part, "maximum screw head")
        clear(shank_path, part, "full screw length")
        clear(driver, part, "driver shank")
        clear(bolt, part, "seated screw")
    clear(driver, bolt, "driver at screw crown")

    # Keep the shoulder contact out of radial clearance measurements.
    head_gap = axial_tool(7, -60, g.HEAD_SEAT - 1).min_gap(bridge, 1)
    bore_gap = axial_tool(3.5052, g.HEAD_SEAT + 1, g.NUT_SEAT - 1).min_gap(stem, 1)
    assert 0.249 < head_gap < 0.251 and 0.296 < bore_gap < 0.299
    axles = [placed(item) for item in kit.build() if item.name.startswith("Axle ")]
    assert len(axles) == 2
    by_head = min(axle.min_gap(head_path, 2) for axle in axles)
    by_driver = min(axle.min_gap(driver, 2) for axle in axles)
    assert by_head > 0.89 and by_driver > 1.19

    # Treat the threaded pair as locked together. A downward pull on the stem
    # must contact the nut, and a downward pull on the screw must contact its seat.
    assert (stem.translate((0, -0.05, 0)) ^ nut).volume() > 0.01
    assert (bolt.translate((0, -0.05, 0)) ^ bridge).volume() > 0.01
    print(
        f"65 nut positions, #6-32 × 2 in seated, {tip - nut_bottom:.2f} mm past nut. "
        f"Head and driver clear installed axles by {by_head:.2f} and {by_driver:.2f} mm"
    )


def check_assembly(*, kit=kit):
    stem, bridge, trigger = map(placed, kit.build()[:3])
    bolt, nut = map(placed, kit.hardware())
    pilot = stem.trim_by_plane((0, 1, 0), -g.STOP + 1e-5)
    assert np.isclose(pilot.bounding_box()[4] + g.STOP, g.LENGTH)

    # The entire keyed pilot and root must pass through the trigger before seating.
    gaps = []
    for shift in np.linspace(35, 0, 141):
        position = trigger.translate((0, shift, 0))
        clear(stem, position, ("slide trigger over stem", shift))
        gaps.append(pilot.min_gap(position, 1))
    assert min(gaps) > 0.2, min(gaps)
    print(f"141 trigger positions, minimum gap to pilot/root {min(gaps):.3f} mm")

    # Keep the trigger on the rail, away from the upper stop during insertion.
    parked = trigger.translate((0, -6, 0))
    for shift in np.linspace(g.LENGTH + 1, 0, 77):
        socket = bridge.translate((0, shift, 0))
        clear(stem, socket, ("seat pilot", shift))
        clear(parked, socket, ("trigger and bridge", shift))
    shank = pilot.trim_by_plane((0, 1, 0), -g.STOP + 1)
    gap = shank.min_gap(bridge, 1)
    assert 0.149 < gap < 0.151, gap
    wrong = stem.rotate((0, 180, 0)).translate((0, -g.LENGTH + 3, 0))
    assert (wrong ^ bridge).volume() > 0.5
    assert (stem.translate((0, 0.05, 0)) ^ bridge).volume() > 0.1
    print(f"77 joint positions, pilot clearance {gap:.3f} mm, reversal blocked")

    check_fastener(stem, bridge, parked, bolt, nut, kit=kit)
    for distance in np.linspace(0, kit.GOLD.travel, 125):
        position = trigger.translate((0, -distance, 0))
        for item in (stem, bridge, bolt, nut):
            clear(position, item, ("trigger stroke", distance))
    for distance, stop, direction in [(0, bridge, 1), (kit.GOLD.travel, stem, -1)]:
        position = trigger.translate((0, -distance, 0))
        assert position.min_gap(stop, 1) < 1e-5
        assert position.translate((0, -direction * 0.05, 0)).min_gap(stop, 1) > 0.049
        beyond = position.translate((0, direction * 0.05, 0))
        assert (beyond ^ stop).volume() > 0.1
    print(
        f"125 trigger positions and both stops over {kit.GOLD.travel:.3f} mm of travel"
    )


def check_grip():
    solid = g.stem()
    materials = g.stem_materials()
    pieces = [part for _, _, part in materials]
    assert abs(sum(p.volume() for p in pieces) - solid.volume()) < 1e-5
    for first, second in combinations(pieces, 2):
        clear(first, second, "material overlap")
    for label, _, part in materials:
        assert abs((part - solid).volume()) < 1e-5, label
    for obj in [solid, g.bridge(), *pieces]:
        mesh = kit.mesh(obj)
        mesh.merge_vertices()
        assert mesh.is_volume and mesh.body_count == 1 and mesh.area_faces.min() > 0
    print("Stem and bridge watertight, four color volumes registered")

    def first_y(x):
        hit = solid.ray_cast((x, -151, g.SIDE), (x, -130, g.SIDE))[0]
        return hit.position[1]

    for x in (-10, 10):
        assert np.isclose(first_y(0) - first_y(x), 0.6, atol=0.01)
    y = -146.7 + g.SHIFT
    front, back = solid.ray_cast((0.01, y, 14), (0.01, y, -3))
    depth = front.position[2] - back.position[2]
    assert np.isclose(depth, 11, atol=0.03), depth
    _, number, _ = g._marks()
    assert np.isclose(number.bounds[3] - number.bounds[1], 6)
    print(f"20 mm saddle, {depth:.2f} mm depth, 0.6 mm dish and 6 mm numeral")


if __name__ == "__main__":
    check_assembly()
    check_grip()
