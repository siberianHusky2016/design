"""Check all rigid parts, four complete wires and eight crimp envelopes together."""

from itertools import combinations

import numpy as np

from design.components.hardware import wire
from design.core.geometry import post
from design.core.validation import assembled, interference, overlaps_box, sweep_wire
from design.products.mildcountry import finger_fit
from design.products.mildcountry.parts import head
from design.products.mildcountry.parts import wires as routing
from design.products.mildcountry.profiles import SIDES

# Include the extra travel to the hooks, with all slack at each boundary.
STACKS = (head.NOMINAL,) + tuple(
    tuple(row)
    for lift in (0, head.FIT.catch_clearance)
    for row in (sum(head.NOMINAL) + lift) * np.eye(4)
)


def _sweep(path):
    """Put the initial tangent in XY for the shared wire sweep, then restore it."""
    x = path[1] - path[0]
    x /= np.linalg.norm(x)
    y = np.cross([0, 0, 1], x)
    y /= np.linalg.norm(y)
    basis = np.column_stack([x, y, np.cross(x, y)])
    return sweep_wire(path @ basis, wire.WIRE).transform(
        np.column_stack([basis, np.zeros(3)])
    )


def _check_frame(path, frame):
    """Both strands pass through the center plane of their tube, side by side."""
    rotation = frame[:3, :3]
    assert np.allclose(rotation.T @ rotation, np.eye(3))
    assert np.isclose(np.linalg.det(rotation), 1)
    local = (path - frame[:3, 3]) @ rotation
    z = local[:, 2]
    crossings = np.flatnonzero(z[:-1] * z[1:] < 0)
    assert len(crossings) == 2
    xy = local[crossings, :2]
    assert np.allclose(abs(xy[:, 0]), wire.STRANDS / 2)
    assert np.allclose(xy[:, 1], 0) and np.allclose(xy.sum(axis=0), 0)
    assert np.allclose(local[crossings + 1, :2], xy)


def _check_ports(spec, path, lobe, trigger, side, h):
    """Check the two legs and crown against each moving port tool."""
    top = lobe @ routing.lobe_tool(spec)
    bottom = trigger @ routing.wing_tool(side, h)
    # The wire runs toward the inner walls of the two bores, not their centers.
    assert abs(wire.PAIR - wire.ARCH) + wire.WIRE / 2 < wire.PORT / 2
    for mat, turn, crown, x in [
        (top, wire.HEAD_TURN, 33, wire.ARCH),
        (bottom, wire.WING_TURN, 84, -wire.ARCH),
    ]:
        samples = path[crown + np.array([-15, -14, 0, 14, 15])]
        local = (samples - mat[:3, 3]) @ mat[:3, :3]
        assert np.allclose(
            local,
            [
                [x, 0, 0],
                [x, 0, turn],
                [0, 0, turn + wire.ARCH],
                [-x, 0, turn],
                [-x, 0, 0],
            ],
        )


def _clear(first, second, context, limit=0.05):
    if overlaps_box(first, second):
        gap = first.min_gap(second, limit)
        assert gap > 0.002, (*context, gap)


def sweep(cam, gaps, positions):
    """Measure the upper crimp gaps, wire length variation and finger fit."""
    assert positions >= 2
    assert wire.WIRE <= wire.STRANDS and wire.STRANDS + wire.WIRE < wire.TUBE[1]
    parts = cam.installed(gaps) + cam.hardware()
    assert len(parts) == 16
    names = [p.name for p in parts]
    diameter, length = wire.ENVELOPE
    blank = post(diameter, length, -length / 2)
    closest = np.inf
    lengths = []
    seats = finger_fit.seats(cam.rail)
    finger_gaps = np.full(len(seats), np.inf)
    # Clip the fixed stem at the lowest point of either gauge over the
    # stroke. The thumb loop extends wider below this plane.
    grip = (
        parts[0]
        .solid.transform(parts[0].matrix[:3])
        .trim_by_plane((0, 1, 0), -cam.spec.pull(1))
    )
    for t in np.linspace(0, 1, positions):
        frames = cam.transforms(t, gaps)
        placed = assembled(parts, frames)
        interference(parts, placed, t)
        if t == 0:
            assert np.allclose(frames, [p.matrix for p in parts])
        matrices = dict(zip(names, frames, strict=True))
        bodies = dict(zip(names, placed, strict=True))
        tubes = dict(cam.paths(t, frames=True, gaps=gaps))
        routes = dict(cam.paths(t, gaps=gaps))
        assert set(routes) == set(tubes) and len(routes) == 4
        lengths.append([routing.marks(path)[1] for path in routes.values()])
        y = matrices["Trigger"][1, 3]
        finger_gaps = np.minimum(
            finger_gaps, finger_fit.clearance(seats, y, routes, tubes)
        )
        # Whole-depth gauge cylinders also need to clear the bridge, lobes,
        # axles, elastic returns and stem at the ends and throughout travel.
        inner = finger_fit.CENTER - max(g.diameter for g in seats) / 2
        top = y + max(g.height + g.diameter / 2 for g in seats)
        for name, body in bodies.items():
            if name == "Trigger":
                continue
            check_body = grip if name == "Stem" else body
            _, ymin, zmin, _, ymax, zmax = check_body.bounding_box()
            assert ymin > top or ymax < y or max(abs(zmin), abs(zmax)) < inner, name
        for name, _, dia, points in cam.lines(t):
            if name.endswith(" return"):
                assert min(p[1] for p in points) - dia / 2 > top

        wires = {}
        barrels = {}
        for side, label in SIDES:
            for h, lane in [(-1, "inner"), (1, "outer")]:
                name = label + " " + lane
                path = routes[name]
                _check_ports(
                    cam.spec,
                    path,
                    matrices[name + " lobe"],
                    matrices["Trigger"],
                    side,
                    h,
                )
                wires[name] = _sweep(path)
                for end, frame in zip(("upper", "lower"), tubes[name], strict=True):
                    _check_frame(path, frame)
                    barrel = blank.transform(frame[:3])
                    barrels[name, end] = barrel
                    if end == "upper":
                        gap = barrel.min_gap(bodies[label + " inner lobe"], 2.0)
                        closest = min(closest, gap)

        # Each ring stays in one axial band. Its full thickness must lie
        # outside every swept wire and crimp, including both wire loops.
        ring_planes = []
        for name, _, dia, points in cam.lines(t):
            if name.endswith(" return"):
                z = np.asarray(points)[:, 2]
                assert np.allclose(z, z[0])
                ring_planes.append((z[0] - dia / 2, z[0] + dia / 2))
        assert len(ring_planes) == 4
        for name, obj in [*wires.items(), *barrels.items()]:
            low, high = obj.bounding_box()[2::3]
            assert all(low > hi or high < lo for lo, hi in ring_planes)
            for part, body in bodies.items():
                _clear(obj, body, (gaps, t, name, part))
        for group in (wires, barrels):
            for (n, first), (k, second) in combinations(group.items(), 2):
                _clear(first, second, (gaps, t, n, k))
        for name, cable in wires.items():
            for (other, end), barrel in barrels.items():
                if name != other:
                    _clear(cable, barrel, (gaps, t, name, other, end))

    assert np.allclose(np.array(lengths)[:, :2], np.array(lengths)[:, 2:])
    assert closest > 0.35, (cam.spec.size, gaps, closest)
    assert min(finger_gaps) > 0.8, (cam.spec.size, gaps, finger_gaps)
    return closest, np.ptp(lengths, axis=0).max(), finger_gaps


def check(cam, positions=125):
    distances = [sweep(cam, gaps, positions) for gaps in STACKS]
    print(
        "Wire/crimp clearance for both finger gauges:",
        dict(
            zip(
                finger_fit.DIAMETERS,
                np.min([row[2] for row in distances], axis=0).round(3).tolist(),
                strict=True,
            )
        ),
    )
    print(
        f"{cam.title}: {positions * len(STACKS)} poses, "
        f"minimum upper crimp gap {min(d[0] for d in distances):.3f} mm, "
        f"maximum wire length change {max(d[1] for d in distances):.3f} mm.",
        flush=True,
    )
