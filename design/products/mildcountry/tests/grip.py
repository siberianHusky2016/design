"""Verify unloaded joint fit, hardware insertion, trigger motion and both markings."""

from dataclasses import replace

import numpy as np
from shapely import Polygon, affinity

from design.components.hardware import screw
from design.components.markings.wc import emblem
from design.core.geometry import post, prism
from design.products.mildcountry import profiles
from design.products.mildcountry.parts import cover, stem, thumb_loop


def _placed(item):
    return item.solid.transform(item.matrix[:3])


def _clear(a, b, where):
    overlap = (a ^ b).volume()
    assert abs(overlap) < 1e-5, (where, overlap)


def _axial_tool(diameter, start, end):
    """Sweep a tool from the top of the bridge toward the loop."""
    return post(diameter, end - start).rotate((90, 0, 0)).translate((0, -start, 0))


def _hardware(cam, rail, bridge, parked):
    """Check insertion with the trigger partway down the stem."""
    joint = cam.joint
    bolt, nut = map(_placed, cam.hardware())
    tip = -bolt.bounding_box()[1]
    assert np.isclose(tip - joint.head_seat, screw.SCREW_LENGTH)
    x0, y0, z0, x1, y1, z1 = nut.bounding_box()
    assert np.isclose(-y1, joint.nut_seat)
    assert np.isclose(tip + y0, 0.8)
    assert -y1 - cam.spec.lower_stop >= 0.6 - 1e-6
    # The screw seat must retain a web between it and the keyed socket.
    web = joint.stop - joint.length - joint.tip_gap - joint.head_seat
    assert np.isclose(web, 1.9)
    # Measure that web on the solid between the shank and the outer head rim.
    hits = bridge.ray_cast((0, -joint.head_seat + 1, 2.7), (0, -joint.stop, 2.7))
    assert len(hits) == 2
    assert np.isclose(hits[0].position[1] - hits[1].position[1], web)

    assert np.allclose(
        [x1 - x0, z1 - z0], [2 * screw.NUT_AF / np.sqrt(3), screw.NUT_AF]
    )
    axial_gap = (joint.slot_height - (y1 - y0)) / 2
    flat_gap = (joint.nut_slot - (z1 - z0)) / 2
    assert min(axial_gap, flat_gap) > 0.19
    for shift in np.linspace(16, 0, 65):
        entering = nut.translate((shift, -axial_gap, 0))
        for part in (rail, bridge, parked):
            _clear(entering, part, ("side-load nut", shift))
        assert entering.min_gap(rail, 0.25) > 0.19
    for shift in np.linspace(axial_gap, 0, 9):
        _clear(nut.translate((0, -shift, 0)), rail, "seat nut")
    for angle in (-30, 30):
        assert (nut.rotate((0, angle, 0)) ^ rail).volume() > 0.01
    # Check the blind end through the nut slot with a variable-length probe.
    end = rail.ray_cast((0, -joint.nut_seat, 0), (0, -joint.tip_depth - 3, 0))[0]
    floor = -end.position[1]
    assert np.isclose(floor, joint.tip_depth) and np.isclose(floor - tip, 2.6)
    long_tip = joint.head_seat + 52
    _clear(_axial_tool(screw.THREAD, joint.nut_seat - 1, long_tip), rail, "tip relief")
    assert floor - long_tip > 1.39

    head_path = _axial_tool(screw.HEAD_DIAMETER, -60, joint.head_seat)
    shank = _axial_tool(screw.THREAD, -60, tip)
    driver = _axial_tool(6.4, -60, -bolt.bounding_box()[4])
    # Insert the screw and withdraw the driver before fitting the cover.
    for part in (rail, bridge, parked, nut, *map(_placed, cam.build()[3:13])):
        for tool in (head_path, shank, driver, bolt):
            _clear(tool, part, "screw or driver insertion")
    _clear(driver, bolt, "driver at screw crown")
    for axle in map(_placed, cam.build()[11:13]):
        assert axle.min_gap(head_path, 2) > 0.89
        assert axle.min_gap(driver, 2) > 1.19
    assert (rail.translate((0, -0.05, 0)) ^ nut).volume() > 0.01
    assert (bolt.translate((0, -0.05, 0)) ^ bridge).volume() > 0.01


def _marks(cam):
    """Compare the cuts to source artwork, viewed from the appropriate face."""
    spec = cam.spec
    rail, _, trigger = cam.build()[:3]
    assert np.array_equal(rail.matrix[:3, 2], trigger.matrix[:3, 2])
    assert tuple(rail.matrix[:3, 2]) == (-1, 0, 0)
    logo, number = stem.profiles(spec)
    assert len(logo.interiors) == 3
    badge = thumb_loop.marks(spec)[0]
    for shape in (logo, number):
        assert badge.contains(shape) and badge.boundary.distance(shape) > 1.8
    cy = thumb_loop.BADGE_Y - spec.lower_stop - thumb_loop.ORIGIN_Y
    artwork = affinity.scale(emblem(), 0.93, 0.93, origin=(0, 0))
    assert logo.hausdorff_distance(affinity.translate(artwork, yoff=cy)) < 1e-7
    # Read the rear number with the loop up. Check its orientation and height.
    original = profiles.number_mark(spec)
    x0, y0, x1, y1 = original.bounds
    factor = 6.0 / (y1 - y0)
    outline = affinity.translate(original, -(x0 + x1) / 2, -(y0 + y1) / 2)
    expected = affinity.scale(outline, factor, factor, origin=(0, 0))
    read_back = affinity.scale(
        affinity.translate(number, yoff=-cy), 1, -1, origin=(0, 0)
    )
    assert read_back.hausdorff_distance(expected) < 1e-7
    body = rail.solid
    removed = stem._blank(spec, cam.rail) - body
    front, back = stem.SIDE + 3.2, stem.SIDE - 3.2
    cuts = prism(logo, 0.6, front - 0.6) + prism(number, 0.6, back)
    assert abs((removed - cuts).volume()) < 1e-5
    assert abs((cuts - removed).volume()) < 1e-5
    assert len(removed.decompose()) == 2
    assert abs((stem.paint(spec) - removed).volume()) < 1e-5


def _cover(cam, bridge):
    """Check the free fit, the insertion envelope and the positive stop."""
    printed = cam.build()[13]
    installed = cam.installed()[13]
    assert printed.name == installed.name == "Bridge cover"
    assert printed.color == cam.colors["Black"]
    free, seated = _placed(printed), _placed(installed)
    top = bridge.bounding_box()[4]
    assert np.isclose(seated.bounding_box()[4] - top, 1.2)
    assert np.isclose(top - seated.bounding_box()[1], 4.8)

    # The roof of the horizontal driver tunnel extends beyond the nominal
    # circle. Check the complete opening against the visible face outline.
    mouth = bridge.rotate((90, 0, 0)).slice(top - 0.01).to_polygons()
    outer, hole = sorted(map(Polygon, mouth), key=lambda p: p.area, reverse=True)
    (face,) = printed.solid.slice(0.5).to_polygons()
    assert outer.contains(Polygon(face))
    assert Polygon(face).contains(hole.buffer(0.20))
    assert printed.solid.slice(0.1).area() > 58

    # Only the four grip bands should press on the bore. No rigid portion
    # can foul the mouth, even at the upper corners of its relieved roof.
    bands = (free ^ bridge).decompose()
    assert len(bands) == 4
    for band in bands:
        assert band.volume() > 0.05
        assert top - 4.3 < band.bounding_box()[1] < band.bounding_box()[4] < top - 3.3
    for part, radius in ((printed, 3.83), (installed, 3.74)):
        fingers = part.solid.slice(cover.FACE + cover.LAND + 0.2).to_polygons()
        assert len(fingers) == 4
        for finger in fingers:
            assert np.isclose(np.linalg.norm(finger, axis=1).max(), radius)

    # Feed the compressed pilot down the tunnel after removing the driver.
    # The face must stop at the bridge and must not pass through the bore.
    nearby = [*map(_placed, cam.build()[3:13]), *map(_placed, cam.hardware())]
    for shift in np.linspace(6, 0, 25):
        moving = seated.translate((0, shift, 0))
        _clear(moving, bridge, "seated cover envelope")
        for item in nearby:
            assert moving.min_gap(item, 1) > 0.7
    assert (seated.translate((0, -0.1, 0)) ^ bridge).volume() > 0.7
    print("Bridge cover: four grip bands, full mouth coverage and 1.2 mm rim.")


def _rail_variation(cam):
    """Probe both assembled solids after changing only the rail contract."""

    def edge(body, x, sign, index=0):
        y = -cam.spec.rest
        hits = body.ray_cast((x, y, 0), (x, y, sign * 8))
        return sign * hits[index].position[2]

    wider = replace(cam.rail, width=10.0, keyway_width=3.4)
    for variant in (cam, replace(cam, rail=wider)):
        fit = variant.rail
        rail, _, trigger = map(_placed, variant.build()[:3])
        _clear(rail, trigger, "rail and trigger")
        for sign in (-1, 1):
            # Ignore the central screw passage when probing the rail's outside.
            assert np.isclose(2 * edge(rail, 0, sign, -1), fit.width)
            assert np.isclose(2 * edge(trigger, 0, sign), fit.opening_width)
            slot = fit.width / 2 - (fit.keyway_depth - fit.clearance) / 2
            assert np.isclose(2 * edge(rail, slot, sign), fit.keyway_width)
            assert np.isclose(2 * edge(trigger, slot, sign), fit.rib_width)


def check(cam):
    joint = cam.joint
    rail, bridge, trigger = map(_placed, cam.build()[:3])
    pilot = rail.trim_by_plane((0, 1, 0), -joint.stop + 1e-5)
    assert np.isclose(pilot.bounding_box()[4] + joint.stop, joint.length)
    # The entire pilot must pass through the keyed trigger before seating.
    for shift in np.linspace(35, 0, 141):
        position = trigger.translate((0, shift, 0))
        _clear(rail, position, ("slide trigger onto stem", shift))
        assert pilot.min_gap(position, 1) > 0.2
    parked = trigger.translate((0, -6, 0))
    for shift in np.linspace(joint.length + 1, 0, 77):
        socket = bridge.translate((0, shift, 0))
        _clear(rail, socket, ("seat pilot", shift))
        _clear(parked, socket, ("trigger and bridge", shift))
    shank = pilot.trim_by_plane((0, 1, 0), -joint.stop + 1)
    assert np.isclose(shank.min_gap(bridge, 1), joint.fit, atol=0.001)
    wrong = rail.rotate((0, 180, 0)).translate((0, -joint.length + 3, 0))
    assert (wrong ^ bridge).volume() > 0.5
    assert (rail.translate((0, 0.05, 0)) ^ bridge).volume() > 0.1
    _hardware(cam, rail, bridge, parked)
    _cover(cam, bridge)
    bolt, nut = map(_placed, cam.hardware())
    for distance in np.linspace(0, cam.spec.travel, 125):
        position = trigger.translate((0, -distance, 0))
        for item in (rail, bridge, bolt, nut):
            _clear(position, item, ("trigger stroke", distance))
    for distance, stop, direction in [(0, bridge, 1), (cam.spec.travel, rail, -1)]:
        position = trigger.translate((0, -distance, 0))
        assert position.min_gap(stop, 1) < 1e-5
        assert position.translate((0, -direction * 0.05, 0)).min_gap(stop, 1) > 0.049
        assert (position.translate((0, direction * 0.05, 0)) ^ stop).volume() > 0.1
    _marks(cam)
    _rail_variation(cam)
    print(
        f"{cam.spec.accent}: pilot {joint.length:.2f} mm, fit {joint.fit:.2f} mm, "
        f"seats {joint.head_seat:.2f}/{joint.nut_seat:.2f} mm, "
        f"trigger travel {cam.spec.travel:.2f} mm, WC front and {cam.spec.size} rear."
    )
