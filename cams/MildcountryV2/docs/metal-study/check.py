"""Unloaded rigid geometry and ideal routes only. No friction or strength model."""

from math import pi

import numpy as np
from shapely.geometry import LineString, Point

import mechanism as a

# isort: split
from cams.MildcountryV2 import verify as v

m = a.m


def clear(component, other, label):
    hit = component ^ other
    assert hit.status() == a.md.Error.NoError and hit.volume() < 1e-6, (
        label,
        hit.volume(),
    )


def insertion(size, kit, solids):
    """Reverse the nominal assembly steps. Omit wires and rings during stacking."""
    by_name = {p.name: s for p, s in zip(kit, solids, strict=True)}

    def slide(name, motion):
        target = by_name.pop(name)
        for fraction in np.linspace(0, 1, 19):
            part = target.translate(np.multiply(motion, fraction))
            bounds = np.array(part.bounding_box()).reshape(2, 3)
            for key, s in by_name.items():
                b = np.array(s.bounding_box()).reshape(2, 3)
                if np.all(
                    np.minimum(bounds[1], b[1]) - np.maximum(bounds[0], b[0]) > 1e-6
                ):
                    clear(part, s, (name, key, fraction))

    for axis in ("A", "B"):
        slide("Axle " + axis + " screw", (0, 0, -a.SHANK - a.CAP))
        slide("Axle " + axis + " nut", (0, 0, 10))
    # Check both the pre-stacked fork approaching the bridge and bare
    # journals through the dry stack. Install real rings during stacking.
    for sign, name in m.SIDES:
        stack = [key for key in by_name if key.startswith(name)]
        for dz in np.linspace(0, 3, 9):
            for key in stack:
                p = by_name[key].translate((0, 0, sign * dz))
                clear(p, by_name["Head bridge"], key)
        slide(name + " fork", (0, 0, sign * 35))
        for suffix in (" outer lobe", " spacer", " inner lobe"):
            slide(name + suffix, (0, 0, sign * 35))

    # Move only the bridge. The two clips must be squeezed together first.
    spec = m.SIZES[size]
    released = a.stem(spec, a.RELEASE).transform(kit[0].matrix[:3])
    original = by_name["Stem"]
    by_name["Stem"] = released
    slide("Head bridge", (0, a.TIP + 3, 0))
    by_name["Stem"] = original
    slide("Trigger", (0, 84, 0))
    assert list(by_name) == ["Stem"]


def check_lock(spec, open_parts):
    """Check the path through the socket and both shoulders independently."""
    stem, bridge = open_parts[:2]
    assert a.PAD - a.SOCKET > 1 and a.PAD < m.WIDTH / 2
    assert 0.2 < a.LATCH - a.WINDOW < 0.4
    assert a.ARM < a.SOCKET and a.ARM - a.GAP >= 1.7
    # Two contacts, one on each side, when the unsqueezed stem is pulled.
    clear(bridge, stem.translate((0, -0.29, 0)), "joint free play")
    contact = bridge ^ stem.translate((0, -0.50, 0))
    for side in [-1, 1]:
        half = a.prism(
            a.box(-10, a.top(spec), 10, a.top(spec) + a.TIP + 2),
            8,
            -8 if side < 0 else 0,
        )
        assert (contact ^ half).volume() > 1.1
        # With the lobes open, check a clear approach from both sides.
        # A narrow probe can enter the window. The wider pad stops outside.
        axis = a.pose(
            a.SIDE - a.CLIP_DEPTH / 2, a.top(spec) + (a.LATCH + a.RAMP) / 2, side=side
        )
        for diameter, z in [(4.4, a.PAD - a.RELEASE), (14, a.SIDE + 0.1)]:
            probe = a.post(diameter, 40, z).transform(axis[:3])
            for part in open_parts[1:]:
                clear(probe, part, ("tab access", side, diameter))
    # Squeeze progressively from the seated position, verifying an open
    # slit at the tips and the simple beam approximation's release envelope.
    to_world = m.front(a.SIDE)[:3]
    for squeeze in np.linspace(0, a.RELEASE, 21):
        shape = a.clip_profile(squeeze)
        assert shape.is_valid
        assert shape.distance(Point(0, a.TIP)) > 0.25
        finger = a.clip(spec, squeeze).transform(to_world)
        clear(bridge, finger, ("pinch", squeeze))
    assert shape.bounds[2] < a.SOCKET - 0.19
    # The nose enters on its taper. Increase squeeze as the ramp meets the
    # opening, hold it in the tunnel, then let both pads rise in the windows.
    for shift in np.linspace(a.TIP, 0, 125):
        press = a.RELEASE * np.clip((a.TIP - shift) / (a.TIP - a.RAMP), 0, 1)
        finger = a.clip(spec, press).transform(to_world).translate((0, -shift, 0))
        clear(bridge, finger, ("lead-in", shift, press))


def swept(path):
    """Parallel-transported circular sections, with radial allowance for facets."""
    n = 12
    points = np.asarray(path)
    segments = np.diff(points, axis=0)
    segments /= np.linalg.norm(segments, axis=1)[:, None]
    tangent = np.vstack([segments[0], segments[:-1] + segments[1:], segments[-1]])
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    # Rodrigues transport along a non-planar wire.
    from scipy.spatial.transform import Rotation

    cross = np.cross(tangent[:-1], tangent[1:])
    quat = np.column_stack([cross, 1 + (tangent[:-1] * tangent[1:]).sum(axis=1)])
    steps = Rotation.from_quat(quat).as_matrix()
    ex = np.empty_like(tangent)
    ex[0] = (0, 0, 1)
    for i, mat in enumerate(steps):
        ex[i + 1] = mat @ ex[i]
    ey = np.cross(tangent, ex)
    alpha = 2 * pi * np.arange(n) / n
    radius = a.WIRE / 2 / np.cos(pi / n)
    coords = points[:, None, :] + radius * (
        ex[:, None, :] * np.cos(alpha)[None, :, None]
        + ey[:, None, :] * np.sin(alpha)[None, :, None]
    )
    base = (len(path) - 1) * n
    i = np.arange(base)
    j = np.where((i + 1) % n == 0, i + 1 - n, i + 1)
    k = np.arange(1, n - 1)
    faces = np.vstack(
        [
            np.column_stack([i, j, j + n]),
            np.column_stack([i, j + n, i + n]),
            np.column_stack([0 * k, k + 1, k]),
            base + np.column_stack([0 * k, k, k + 1]),
        ]
    )
    result = a.md.Manifold(
        a.md.Mesh(coords.reshape(-1, 3).astype(np.float32), faces.astype(np.uint32))
    )
    assert result.status() == a.md.Error.NoError and result.volume() > 0
    return result


def overlaps_box(wire, solid):
    lo, hi = np.array(wire.bounding_box()).reshape(2, 3)
    a0, b0 = np.array(solid.bounding_box()).reshape(2, 3)
    return np.all((hi >= a0) & (lo <= b0))


def inspect_wires(size, t, kit, mats, solids):
    paths = list(a.wire_sets(size, t))
    check_lengths = [
        np.linalg.norm(np.diff(path, axis=0), axis=1).sum() for _, path in paths
    ]
    assert np.ptp(check_lengths) < 1e-6
    tubes = dict(a.tube_frames(size, t))
    assert len(tubes) == 8
    for name, path in paths:
        # Both end turns must pass through the correct moving part.
        arm = next(i for i, p in enumerate(kit) if p.name == name + " lobe")
        mat = mats[arm] @ a.lobe_tool(m.SIZES[size])
        assert np.allclose(
            mat @ np.array([0, 0, a.HEAD_TURN + a.ARCH, 1]), [*path[33], 1]
        )
        side = 1 if name.startswith("Right") else -1
        h = 1 if name.endswith("outer") else -1
        trigger = mats[2] @ a.wing_tool(side, h)
        assert np.allclose(
            trigger @ np.array([0, 0, a.WING_TURN + a.ARCH, 1]), [*path[84], 1]
        )
        for end in ("upper", "lower"):
            frame = tubes[name + " " + end + " crimp"]
            local = (path - frame[:3, 3]) @ frame[:3, :3]
            z = local[:, 2]
            crossing = np.where(z[:-1] * z[1:] < 0)[0]
            assert len(crossing) == 2
            radial = local[crossing, :2]
            assert np.allclose(np.abs(radial[:, 0]), a.STRANDS / 2) and np.allclose(
                radial[:, 1], 0
            )
            assert np.allclose(local[crossing + 1, :2], radial)
            assert np.allclose(radial.sum(axis=0), 0)
    p = paths[-1][1]
    # Conservative plan-view clearance to a solid capsule spanning the two journals.
    spacer = LineString([(-m.HALF, 0), (m.HALF, 0)])
    gap = LineString(p[:, :2]).distance(spacer) - 4.4 - a.WIRE / 2
    assert gap > 0.4, (size, t, gap)
    barrels = []
    outer_dia, length = a.ENVELOPE
    blank = a.post(outer_dia, length, -length / 2)
    for name, frame in tubes.items():
        body = blank.transform(frame[:3])
        for obj, part in zip(solids[:15], kit[:15], strict=True):
            if overlaps_box(body, obj):
                clear(body, obj, (name, part.name, t))
        for prev in barrels:
            if overlaps_box(body, prev):
                clear(body, prev, "crimp pair")
        barrels.append(body)
    wires = []
    for i, (name, path) in enumerate(paths):
        wire = swept(path)
        for obj, part in zip(solids[:15], kit[:15], strict=True):
            if overlaps_box(wire, obj):
                assert wire.min_gap(obj, 0.4) > 0.002, (name, part.name, t)
        # Returns run beside the stud faces. Their entire axial extent is
        # outside each wire path, including the recessed turn.
        for label, _, diameter, positions in m.lines(size, t):
            if label.endswith("return"):
                z = positions[0][2]
                assert (
                    max(path[:, 2]) < z - diameter / 2
                    or min(path[:, 2]) > z + diameter / 2
                )
        for prev in wires + barrels[: 2 * i] + barrels[2 * i + 2 :]:
            if overlaps_box(wire, prev):
                assert wire.min_gap(prev, 0.4) > 0.002, (name, "other wire or tube", t)
        wires.append(wire)
    return gap, check_lengths[0]


def check(size):
    spec = m.SIZES[size]
    kit = a.build(size)
    assert len(kit) == 23
    v.check_parts(kit[:11])
    for item in kit[11:]:
        assert item.placed().is_volume
    # The movable stack is independent of bolt length. Clamp the fork tips.
    play = m.END - a.SIDE - 2 * (m.LAYER + m.BOSS) - m.GAP
    assert np.isclose(play, 0.8)
    assert abs(m.END - a.FORK_TIP - 27) < 1e-7
    # At least one nominal thread beyond the nut, both ends below their rims.
    axle_tail = a.SHANK - (a.RIGHT_SEAT - a.LEFT_SEAT) - a.NUT_H
    assert a.PITCH < axle_tail < a.NUT_DEPTH - a.NUT_H - 0.4
    # Screen the negative #6 screw length tolerances as well as nominal lengths.
    assert axle_tail - 0.09 * a.INCH > 0.4
    assert a.HEAD_DEPTH - a.HEAD_H > 0.5
    assert (m.AXLE - a.CLEAR) / 2 >= 0.799
    assert a.THREAD + 0.45 <= a.CLEAR
    assert a.NUT_AF + 0.4 < a.TRAP_AF < 0.344 * a.INCH
    # The original thumb-loop engraving must be filled flush, while the
    # original wordmark and both size wells are retained.
    letters, number, mark = m.marks(spec)
    grip = kit[0].solid
    patch = a.prism(mark, 0.8, m.WIDTH - 0.8)
    # The last few microns of the old lettering touch the rounded outside edge.
    patch ^= m.spine(spec, include_toy=False)
    assert patch.volume() > 17.6 and (patch - grip).volume() < 1e-5
    for engraving in [letters, number]:
        clear(grip, a.prism(engraving, 0.7, m.WIDTH - 0.7), "marking")
    open_parts = v.assembled(kit, a.transforms(size, 0))
    stem, bridge, trigger = open_parts[:3]
    # Overshoot tests ensure that a missed stop cannot pass just because
    # every pose within the intended range cleared.
    assert (bridge ^ trigger.translate((0, 0.1, 0))).volume() > 1
    assert (stem ^ trigger.translate((0, -spec.travel - 0.1, 0))).volume() > 1
    assert (bridge ^ stem.translate((0, -0.5, 0))).volume() > 1
    assert (bridge ^ stem.translate((0, 0.5, 0))).volume() > 1
    gap = a.bottom(spec) - m.marks(spec)[0].bounds[3]
    assert gap > 2
    check_lock(spec, open_parts)
    insertion(size, kit[:15], v.assembled(kit[:15], a.transforms(size, 0.5)[:15]))
    # Confirm space for a round or pan head as well as the visual model.
    # 6.4 mm checks a slim cylindrical driver shaft, not a wide bit holder.
    for i in (11, 12):
        p = kit[i]
        driver = a.post(6.4, 80, 2.65).transform(p.matrix[:3])
        envelope = a.post(7.0, 2.65).transform(p.matrix[:3])
        for j, s in enumerate(open_parts):
            if i != j:
                clear(driver, s, (p.name, kit[j].name))
                clear(envelope, s, (p.name, kit[j].name, "alternate head"))

    assert a.WIRE < a.STRANDS and a.STRANDS + a.WIRE < a.TUBE[1]
    readings = []
    for t in np.linspace(0, 1, v.STEPS):
        mats = a.transforms(size, t)
        solids = v.assembled(kit, mats)
        v.interference(kit[:15], solids[:15], t)
        space, length = inspect_wires(size, t, kit, mats, solids)
        margin = (
            Point(m.polar(2 * m.HALF, t * spec.sweep)).distance(m.outline(spec))
            - m.AXLE / 2
        )
        ring = LineString(m.loop_path(spec, t))
        assert ring.is_simple and ring.distance(Point(0, 0)) > 4.7
        assert m.band_centres(spec, t)[0][1] < 0
        assert space > 0.5 and margin > 0.6
        readings.append((v.span(spec, t), ring.length, space, margin, length))
    # The shoulder-to-window allowance can let the stem move 0.3 mm down.
    # Check a taut cable drawing the lobes slightly farther at the lower stop.
    from scipy.optimize import brentq

    slack = a.LATCH - a.WINDOW
    full = brentq(lambda u: spec.pull(u) - spec.pull(1) - slack, 1, 1.05)
    mats = a.transforms(size, full)
    mats[0] = m.pose(y=-slack) @ mats[0]
    solids = v.assembled(kit, mats)
    v.interference(kit[:15], solids[:15], 0)
    inspect_wires(size, full, kit, mats, solids)
    head, ring, spacer, slot, spans = np.array(readings).T
    assert np.ptp(spans) < 0.1
    print(
        "Formed wire path in mm",
        min(spans),
        max(spans),
        "mark centres",
        a.cable_marks(size),
    )
    assert np.all(np.diff(ring) > 0) and np.all(np.diff(head) < 0)
    assert 1 < min(ring) / (12 * pi) < max(ring) / (12 * pi) < 1.75
    print(
        f"#{size}: {v.STEPS} poses, stroke {spec.travel:.2f}, head {head[0]:.2f} to {head[-1]:.2f}, "
        f"loop {ring[0]:.2f} to {ring[-1]:.2f}, min spacer {min(spacer):.2f}, "
        f"min slot {min(slot):.2f}, lettering gap {gap:.2f} mm",
        flush=True,
    )


if __name__ == "__main__":
    for number in m.SIZES:
        check(number)
    print(
        "All nominal checks passed. Flexible installation, print quality and physical function untested."
    )
