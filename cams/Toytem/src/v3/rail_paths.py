"""Inspect upper-stem toolpaths in an offline Bambu Studio A1 slice.

From the repository root run python -m cams.Toytem.src.v3.rail_paths SLICE_DIR.
Use --layers 0 for an all-black control with the same frame.
The tests cover commanded extrusion. They cannot predict actual bed adhesion,
flow, stringing, bond strength or durability. No printer access.
"""

import argparse
import json
import math
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
import shapely as sh

from . import model as m

FIELDS = re.compile(r"([XYZE])([-+.\d]+)")
# Same bed origin as the numbered A1 project. Assembly axes are (-Z, Y, X).
CENTER = np.array([218.0, 128.0])
HEIGHT = 0.20
RED = 2  # G-code uses zero-based slots.
OVERHANG, OUTER, WALL, OTHER = 3, 2, 1, 0


@lru_cache(None)
def bed_frame():
    frame = m.frame().rotate((0, -90, 0))
    bounds = np.asarray(frame.bounding_box()).reshape(2, 3)
    offset = np.r_[CENTER - bounds.mean(0)[:2], -bounds[0, 2]]
    return frame.translate(offset), offset


def paths(path):
    """Collect positive linear deposits near both upper rails.

    Rows hold start XY, end XY, Z, bead width, E, role, slot and run ID.
    The second result converts E to volume corrected for each flow ratio.
    """
    _, origin = bed_frame()
    # Studio omits the start/stop comments for single-object plates.
    # Translate the centered upgrade slice back onto the kit coordinates.
    meta = json.loads((path.parent / "result.json").read_text())["sliced_plates"][0]
    single = len(meta["objects"]) == 1
    shift = CENTER[0] - 128 if single else 0.0
    if single:
        assert {item["id"] for item in meta["filaments"]} <= {2, 3}
    x = y = z = 0.0
    width, slot, role, run = 0.42, 0, OTHER, 0
    cfg, moves = {}, []
    active = False
    with path.open() as f:
        for raw in f:
            if raw.startswith("; MACHINE_END_GCODE_START"):
                break
            if raw.startswith("; ") and " = " in raw and not moves:
                k, v = raw[2:].rstrip("\n").split(" = ", 1)
                if k in (
                    "filament_diameter",
                    "filament_flow_ratio",
                    "layer_height",
                    "use_relative_e_distances",
                ):
                    cfg[k] = v
            if single and raw.startswith("; OBJECT_ID:"):
                active = True
            elif raw.startswith("; start printing object, unique label id:"):
                active = int(raw.split(":")[1]) == 2
                run += 1
            elif raw.startswith("; stop printing object"):
                active = False
            elif re.match(r"^T[012]\b", raw.lstrip()):
                slot = int(raw.lstrip()[1])
                run += 1
            elif active and raw.startswith("; FEATURE:"):
                name = raw.split(":")[1].strip()
                role = (
                    OUTER
                    if name == "Outer wall"
                    else OVERHANG
                    if name == "Overhang wall"
                    else WALL
                    if name == "Inner wall"
                    else OTHER
                )
                if name in ("Brim", "Skirt") or name.startswith("Support"):
                    role = -1
            elif active and raw.startswith("; LINE_WIDTH:"):
                width = float(raw.split(":")[1])
            elif active and raw.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
                v = {k: float(s) for k, s in FIELDS.findall(raw.split(";")[0])}
                xx, yy, z = v.get("X", x), v.get("Y", y), v.get("Z", z)
                if v.get("E", 0) <= 0:
                    if (xx, yy) != (x, y) or v.get("E", 0) < 0:
                        run += 1
                elif (
                    (xx, yy) != (x, y)
                    and role >= 0
                    and m.RAIL_BED + 0.001 < z <= m.RAIL_BED + 4.401
                ):
                    assert raw.startswith("G1 "), "Arc fitting is not supported"
                    if (
                        min(x, xx) + shift > origin[0] - 30
                        and max(y, yy) >= origin[1] + m.TRIM_LOW - 1.2
                        and min(y, yy) <= origin[1] + m.EXIT + 1.0
                    ):
                        moves.append(
                            (
                                x + shift,
                                y,
                                xx + shift,
                                yy,
                                z,
                                width,
                                v["E"],
                                role,
                                slot,
                                run,
                            )
                        )
                x, y = xx, yy
    assert (
        cfg["use_relative_e_distances"] == "1" and float(cfg["layer_height"]) == HEIGHT
    )
    diameter = np.fromstring(cfg["filament_diameter"], sep=",")
    flow = np.fromstring(cfg["filament_flow_ratio"], sep=",")
    return np.array(moves), math.pi * (diameter / 2) ** 2 / flow


@lru_cache(None)
def shape(z):
    """Nominal XY section through the middle of one layer, in bed coordinates."""
    frame, _ = bed_frame()
    rings = frame.slice(z - HEIGHT / 2).to_polygons()
    return sh.build_area(sh.MultiLineString([np.vstack([v, v[0]]) for v in rings]))


def cross_sections(moves, side, z):
    """Measure line coverage across the full trim band and both black roots."""
    _, origin = bed_frame()
    stations = np.arange(m.TRIM_LOW - 0.5, m.TRIM_HIGH + 0.26, 0.25)
    ys = stations + origin[1]
    ends = np.column_stack([np.full(len(ys), origin[0] - side * 7), ys])
    cuts = sh.linestrings(np.stack([ends, ends - [[side * 14, 0]]], axis=1))
    lo, _, hi, _ = sh.bounds(sh.intersection(cuts, shape(z))).T
    assert np.all(hi > lo)
    # Test for a full break at every station. Measure bead coverage only
    # inside the trim band, staying 0.15 mm inside the section edges.
    core = (stations > m.TRIM_LOW + 0.15) & (stations < m.TRIM_HIGH - 0.15)
    x = np.linspace(lo + 0.15, hi - 0.15, 21).T
    probes = sh.points(x.ravel(), np.repeat(ys, x.shape[1]))
    centerlines = sh.linestrings(moves[:, :4].reshape(-1, 2, 2))
    i, j = sh.STRtree(centerlines).query(probes, predicate="dwithin", distance=0.8)
    margin = sh.distance(probes[i], centerlines[j]) - moves[j, 5] / 2
    dist = np.full(len(probes), np.inf)
    np.minimum.at(dist, i, margin)
    dist = dist.reshape(x.shape)
    # A missing section would be a break across the entire rail.
    assert np.all(dist.min(axis=1) < 0.03), (side, z, "missing stem section")
    return (dist[core] <= 0.05).mean(), dist[core].max()


def check_stripe(rows, side, z):
    """Compare nominal deposited footprints at both color boundaries.

    Do not include the removable brim. The first rail layer area and width use
    Studio's line widths, not the extrusion area or a physical measurement.
    """
    _, origin = bed_frame()

    def footprint(slot):
        moves = rows[rows[:, 8] == slot]
        assert len(moves), (side, z, "missing material", slot)
        paths_xy = moves[:, :4].reshape(-1, 2, 2) - origin[:2]
        return sh.union_all(
            sh.buffer(sh.linestrings(paths_xy), moves[:, 5] / 2, quad_segs=8)
        )

    red, black = footprint(RED), footprint(1)
    assert np.allclose(red.bounds[1::2], (m.TRIM_LOW, m.TRIM_HIGH), atol=0.02, rtol=0)
    for end in (m.TRIM_LOW, m.TRIM_HIGH):
        window = sh.box(-24, end - 0.8, 24, end + 0.8)
        root = black.intersection(window)
        assert not root.is_empty and root.distance(red) < 0.01, (
            side,
            z,
            "stripe end",
            end,
        )
    if np.isclose(z, m.RAIL_BED + HEIGHT):
        # The first layer must be a single connected footprint over the support.
        assert red.geom_type == "Polygon", (side, "disconnected first layer")
        stations = np.arange(m.TRIM_LOW + 0.4, m.TRIM_HIGH - 0.4, 0.25)
        cuts = sh.linestrings(
            np.stack(
                [
                    np.column_stack((np.full(len(stations), x), stations))
                    for x in (-24, 24)
                ],
                axis=1,
            )
        )
        widths = sh.length(sh.intersection(red, cuts))
        assert widths.min() > 0
        print(
            f"Lower rail face · {red.area:.2f} mm² red, minimum sampled width {widths.min():.2f} mm"
        )


def black_crossings(rows):
    """Count physically continuous black outer walls from guide to slot flare."""
    _, origin = bed_frame()
    moves = rows[(rows[:, 7] == OUTER) & (rows[:, 8] == 1)]
    if not len(moves):
        return 0
    gap = np.linalg.norm(moves[1:, :2] - moves[:-1, 2:4], axis=1)
    split = np.flatnonzero(np.r_[True, (gap > 0.002) | (np.diff(moves[:, 9]) != 0)])
    # Check deposited coverage at the two stations. A rounded bead end
    # extends half a line width past its final centerline coordinate.
    radius = moves[:, 5] / 2
    lo = (
        np.minimum.reduceat(np.minimum(moves[:, 1], moves[:, 3]) - radius, split)
        - origin[1]
    )
    hi = (
        np.maximum.reduceat(np.maximum(moves[:, 1], moves[:, 3]) + radius, split)
        - origin[1]
    )
    return np.count_nonzero((lo <= m.TRIM_LOW) & (hi >= m.EXIT))


def rail(rows, side, z, red, flow):
    """Compare each line to the local tangent of the CAD's curved upper leg."""
    _, origin = bed_frame()
    xy = m.rail_path()[::-1]
    slope = np.gradient(xy[:, 0], xy[:, 1])
    mids = (rows[:, :2] + rows[:, 2:4]) / 2 - origin[:2]
    center = np.interp(mids[:, 1], xy[:, 1], xy[:, 0])
    rows = rows[(abs(mids[:, 0] + side * center) < 4.5) & np.isclose(rows[:, 4], z)]
    pt = rows[:, :2] - origin[:2]
    delta = rows[:, 2:4] - rows[:, :2]
    length = np.linalg.norm(delta, axis=1)
    # Limit direction statistics to the straight-through section, staying
    # inside the constant-width rail and clear of the end turns and track flare.
    y1, y2 = -80.6, m.TRIM_HIGH - 1.2
    dy = delta[:, 1]
    t = (np.array([y1, y2]) - pt[:, 1, None]) / np.where(abs(dy) > 0.0001, dy, 1e-10)[
        :, None
    ]
    clip = abs(np.diff(t.clip(0, 1), axis=1).ravel())
    clipped = length * clip
    ax = -side * np.interp(pt[:, 1] + dy / 2, xy[:, 1], slope)
    cos = abs(delta[:, 0] * ax + dy) / (length * np.hypot(1, ax))
    along = cos >= np.cos(np.radians(15))
    mask = clip > 1e-6
    slot = RED if red else 1
    assert np.all(rows[mask, 8] == slot), (side, z, "wrong filament in section")
    # A through pass is one uninterrupted extrusion from end to end with
    # no reversal along Y. Count separate sides of a closed perimeter.
    outer = rows[:, 7] == OUTER
    # Studio labels the first rail layer over its support as overhang
    # walls. Count those paths separately from ordinary outer walls.
    on_support = np.isclose(z, m.RAIL_BED + HEIGHT)
    perimeter = rows[:, 7] == OVERHANG if on_support else outer
    indices = np.flatnonzero(mask & perimeter & along)
    tracks = 0
    if len(indices):
        starts = np.r_[
            True,
            (np.diff(indices) > 1)
            | (np.diff(rows[indices, 9]) != 0)
            | (np.diff(np.sign(dy[indices])) != 0),
        ]
        runs = np.add.reduceat((clip * abs(dy))[indices], np.flatnonzero(starts))
        tracks = np.count_nonzero(runs >= y2 - y1 - 0.05)
    assert tracks >= 2, (side, z, "missing longitudinal perimeter pass")
    roots = black_crossings(rows)
    if not red and not on_support:
        assert roots >= 2, (side, z, "broken black perimeter at a root")
    # The slicer uses a rectangle with semicircular edges. Correct for the
    # configured PETG flow ratio before comparing commanded E and line area.
    expected = HEIGHT * (rows[:, 5] - HEIGHT * (1 - math.pi / 4))
    ratio = (rows[:, 6] * flow[rows[:, 8].astype(int)] * clip).sum() / (
        expected * clipped
    ).sum()
    assert abs(ratio - 1) < 0.01, (
        side,
        z,
        "commanded volume deviates from bead model",
        ratio,
    )
    cov, gap = cross_sections(rows, side, z)
    if red:
        check_stripe(rows, side, z)
        if z <= m.RAIL_BED + 0.401 or z >= m.RAIL_BED + 4.199:
            assert gap < 0.15, (side, z, "check surface bead gap", gap)
    return (
        clipped.sum(),
        clipped[along].sum(),
        clipped[outer].sum(),
        clipped[outer & along].sum(),
        tracks,
        ratio,
        cov,
        gap,
        roots,
    )


def check(folder, layers=m.TRIM_LAYERS, verbose=False, bottom_layers=None):
    if bottom_layers is None:
        bottom_layers = layers
    assert min(layers, bottom_layers) >= 0 and layers + bottom_layers <= 22
    rows, flow = paths(folder / "plate_1.gcode")
    for side, name in m.SIDE:
        result = []
        for k in range(1, 23):
            z = round(m.RAIL_BED + k * HEIGHT, 1)
            red = k <= bottom_layers or k > 22 - layers
            r = rail(rows, side, z, red, flow)
            result.append(r)
            if verbose or red:
                print(
                    f"{name} Z{z:.1f} {'red' if red else 'black'} · through {r[4]} · "
                    f"commanded/expected volume {r[5]:.4f} · sampled bead coverage {r[6]:.3%}"
                )
        data = np.asarray(result)
        assert np.count_nonzero(data[:, 8] >= 2) == 22 - layers - bottom_layers
        total, along, outer, lengthwise = data.sum(0)[:4]
        print(
            f"{name} · all lines {along / total:.1%} longitudinal, outer walls "
            f"{lengthwise / outer:.1%}, {int(data[:, 4].sum())} through passes on "
            f"{np.count_nonzero(data[:, 4])}/22 layers, uninterrupted black outer walls "
            f"from guide to rail on {np.count_nonzero(data[:, 8] >= 2)} layers"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--layers", type=int, default=m.TRIM_LAYERS)
    parser.add_argument(
        "--bottom-layers",
        type=int,
        help="Support-side red layer count, defaults to --layers",
    )
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    check(args.folder, args.layers, args.verbose, args.bottom_layers)
