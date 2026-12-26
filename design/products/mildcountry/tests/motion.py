"""Check all rigid parts, four complete wires and eight crimp envelopes together."""

from itertools import combinations

import numpy as np

from design.components.hardware import wire
from design.core.geometry import post
from design.core.validation import assembled, interference, overlaps_box, sweep_wire
from design.products.mildcountry.parts import head
from design.products.mildcountry.parts import wires as routing
from design.products.mildcountry.profiles import SIDES

STACKS = (head.NOMINAL,) + tuple(tuple(row) for row in sum(head.NOMINAL) * np.eye(4))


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
    """Return the smallest upper crimp gap and largest wire length variation."""
    assert positions >= 2
    assert wire.WIRE <= wire.STRANDS and wire.STRANDS + wire.WIRE < wire.TUBE[1]
    parts = cam.build(gaps) + cam.hardware()
    assert len(parts) == 15
    names = [p.name for p in parts]
    diameter, length = wire.ENVELOPE
    blank = post(diameter, length, -length / 2)
    closest = np.inf
    lengths = []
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
    return closest, np.ptp(lengths, axis=0).max()


def check(cam, positions=125):
    distances = [sweep(cam, gaps, positions) for gaps in STACKS]
    print(
        f"{cam.title}: {positions * len(STACKS)} poses, "
        f"minimum upper crimp gap {min(d[0] for d in distances):.3f} mm, "
        f"maximum wire length change {max(d[1] for d in distances):.3f} mm.",
        flush=True,
    )
