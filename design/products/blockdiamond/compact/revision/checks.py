"""Test the solid tip and glue socket, integrated assembly and A1 toolpaths."""

import json
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from hashlib import sha256

import numpy as np
import shapely as sh

from design.components.hardware import wire
from design.core.geometry import mesh_of, post, prism

from ... import assembly, plates
from ...direct import plates as direct
from ...direct.checks import wire_hits
from ...fit import cam as stem
from ...rings.plates import Paths
from .. import draw_lock, snap_guide
from . import body, head, model
from .specs import BLUE

OUT = model.OUT


def pose(i, spec=BLUE):
    items, paths = model.build(i / 46, spec=spec)
    bad = assembly.overlaps(items)
    assert not bad, (i, bad)
    wire_hits(items, paths)
    return min(body.CONTACT + line[:, 1].min() for line in paths.values())


def joint():
    for g in (body.frame(), body.loop(), body.test_tip(), body.test_socket()):
        mesh_of(g)
    for rod, socket in (
        (body.frame(), body.loop()),
        (body.test_tip(), body.test_socket()),
    ):
        for position in np.linspace(0, body.INSERTION + 1, 65):
            assert (rod.translate((0, position, 0)) ^ socket).volume() < 1e-5
        assert (rod.translate((0, -0.05, 0)) ^ socket).volume() > 0.1
        for axis in (0, 2):
            for sign in (-1, 1):
                shift = sign * np.eye(3)[axis]
                assert (
                    rod.translate(shift * (body.FIT - 0.015)) ^ socket
                ).volume() < 1e-5
                assert (
                    rod.translate(shift * (body.FIT + 0.035)) ^ socket
                ).volume() > 0.1
    for station in np.arange(stem.ENTRY + 0.1, stem.TOP, 0.25):
        section = body.frame().rotate((90, 0, 0)).slice(-station)
        # Only the two cantilevers separate in this plane. Check that the
        # entire rail and its former slip clearance are solid all the way through.
        core = stem.slide(0.20)
        assert (section ^ prism(core, 1).slice(0.5)).area() > core.area - 0.01
    assert (body.frame() ^ stem.guide_channels()).volume() < 1e-5
    width = lambda g: round(g.bounding_box()[3] - g.bounding_box()[0], 3)
    return {
        "socket_depth_mm": round(body.INSERTION, 4),
        "glue_seat_depth_mm": body.DEPTH,
        "nominal_gap_per_side_mm": body.FIT,
        "loop_thickness_before_after_mm": [width(draw_lock.loop()), width(body.loop())],
        "loop_volume_reduction_percent": round(
            100 * (1 - body.loop().volume() / draw_lock.loop().volume()), 2
        ),
        "rail_print_height_before_after_mm": [
            round(snap_guide.rail().rotate((-90, 0, 0)).bounding_box()[5] + 4.25, 2),
            round(mesh_of(body.frame()).extents[2], 3),
        ],
        "insertions": 130,
    }


@lru_cache(None)
def toolpaths(name, output=OUT):
    folder = output / "slices" / name
    job = json.loads((folder / "job.json").read_text())
    gcode = folder / "plate_1.gcode"
    assert sha256(gcode.read_bytes()).hexdigest() == job["gcode_sha256"]
    assert (
        sha256((output / "plates" / job["file"]).read_bytes()).hexdigest()
        == job["sha256"]
    )
    return job, list(plates.paths(gcode))


def placed(name, n, output=OUT):
    job, rows = toolpaths(name, output)
    part = next(
        p for k, p in {**model.designs(), **model.samples()}.items() if int(k[:2]) == n
    )
    entry = next(e for e in job["objects"] if int(e["stl"][:2]) == n)
    x, y = entry["center"]
    bounds = np.array(part.solid.rotate(part.bed).bounding_box()).reshape(2, 3)
    origin = np.r_[x, y, 0] - np.r_[bounds.mean(axis=0)[:2], bounds[0, 2]]
    w, h = (bounds[1, :2] - bounds[0, :2]) / 2 + 7
    local = Paths([r for r in rows if abs(r[3][0] - x) < w and abs(r[3][1] - y) < h])
    return local, origin, part, (x, y)


def socket_paths(name, n, output=OUT):
    paths, origin, _, _ = placed(name, n, output)
    assert not np.any(paths.support)
    x, y, z = origin
    # In bed coordinates the socket axis is -Y. A horizontal layer is an X
    # interval in the fitted part. Project each envelope onto its matching chord.
    margins = []
    for top in np.unique(paths.z[paths.model]):
        section = stem.slide() & sh.box(top - z - 0.10, -5, top - z, 5)
        if section.is_empty:
            continue
        span = section.bounds[3]
        zone = sh.box(
            x - span, y - body.TIP + body.TAPER, x + span, y - body.CONTACT + 1
        )
        margins.append(paths.clearance(zone, paths.layer(top)))
    assert min(margins) > 0.02, (n, min(margins))
    return round(min(margins), 4)


def shaft_paths(name, n, output=OUT):
    paths, origin, _, _ = placed(name, n, output)
    x, y, z = origin
    # Check the nominal interface gap and continuity along the entire bearing
    # length. Support can only touch the underside after removal of the gap.
    run = sh.LineString(
        [(x, y - s) for s in (body.CONTACT - 4 if n == 21 else 40, body.TIP - 2)]
    )
    first = z - 2.70
    low = paths.model & (sh.distance(paths.lines, run) < 0.5)
    assert abs(paths.z[low].min() - first - 0.1) < 0.012
    support = paths.support & (sh.distance(paths.lines, run) < 0.55)
    assert np.any(support)
    contact = paths.z[support].max()
    gap = first - contact
    assert 0.15 < gap < 0.33, gap
    mask = support & (np.abs(paths.z - contact) < 0.005)
    selected = paths.lines[mask]
    probes = sh.line_interpolate_point(run, np.arange(0, run.length, 0.25))
    tree = sh.STRtree(selected)
    reach = sh.distance(probes, selected[tree.nearest(probes)])
    assert reach.max() < 0.68, reach.max()
    # Dimensions on the straight bearing section exclude all supports and brims.
    shape = paths.q[paths.model & (sh.distance(paths.lines, run) < 2.15)]
    # Include long uninterrupted wall lines even if their start is beyond
    # the two sampling limits. Intersect their centerlines at each gauge.
    sizes = []
    for distance in np.linspace(0, run.length, 21):
        cut = run.interpolate(distance).y
        active = shape[
            ((shape[:, 1] - cut) * (shape[:, 3] - cut) <= 0)
            & (np.abs(shape[:, 1] - shape[:, 3]) > 1e-6)
        ]
        pos = active[:, 0] + (cut - active[:, 1]) * (active[:, 2] - active[:, 0]) / (
            active[:, 3] - active[:, 1]
        )
        sizes.append(2 * np.max(np.abs(pos - x) + active[:, 4] / 2))
    width = max(sizes)
    assert min(sizes) > 3.68, min(sizes)
    assert 3.68 < width < 3.92, width
    return {
        "interface_gap_mm": round(gap, 4),
        "support_samples": len(probes),
        "max_centerline_to_support_path_mm": round(float(reach.max()), 4),
        "rail_width_envelope_mm": round(float(width), 4),
    }


def channels(name, n, output=OUT, spec=BLUE):
    paths, placed_origin, part, center = placed(name, n, output)
    # Bed-space probes include the flare and a short approach on both ends.
    lo, hi = (23, 35) if n == 1 else (64, 78)
    probes = []
    for line in head.build(0, spec=spec)[1].values():
        near = direct.resample(line)
        keep = (-near[:, 1] >= lo) & (-near[:, 1] <= hi)
        probes.extend(direct.bed_points(near[keep], part, center))
    # The temporary interface outside the openings comes off with the bed
    # supports. Check that no material enters the four channel interiors.
    samples = np.array(probes)
    if n == 1:
        inside = (samples[:, 1] <= placed_origin[1] - stem.ENTRY) & (
            samples[:, 1] >= placed_origin[1] - stem.TOP
        )
    else:
        # The two open crimp seats are 1 mm deep. Studio props their roofs
        # from below. Peel these accessible pads off before threading the wires.
        inner = (np.abs(paths.q[:, 0] - center[0]) < 4.8) & (
            np.abs(paths.q[:, 1] - center[1]) < 7
        )
        assert np.max(paths.z[inner & paths.support], initial=0) <= 0.81
        inside = (samples[:, 2] >= 1.20) & (samples[:, 2] <= stem.BASE - stem.BAR)

    gaps = [
        direct.surface_distances(paths, samples).min() - wire.WIRE / 2,
        direct.surface_distances(paths, samples[inside], True).min() - wire.WIRE / 2,
    ]
    assert min(gaps) > 0.05, (name, gaps)
    result = {
        "min_wire_to_model_mm": round(float(gaps[0]), 4),
        "min_wire_to_support_inside_channel_mm": round(float(gaps[1]), 4),
        "samples": len(probes),
    }
    if n == 5:
        slide = sh.affinity.translate(stem.slide(), *center)
        margin = paths.clearance(slide)
        assert margin > 0.15
        result["trigger_slide_gap_mm"] = round(margin, 4)
    return result


def thumb_rest(output=OUT):
    """Probe the contact surface inside the eye, excluding its rounded edges."""
    loop = body.loop()
    z = np.linspace(-body.REST_WIDTH / 2, body.REST_WIDTH / 2, 41)
    expected = body.REST + body.DISH * (2 * z / body.REST_WIDTH) ** 2
    lines = sh.linestrings([[(v, -121), (v, -154)] for v in z])
    errors = []
    for depth in np.linspace(-1.4, 5.4, 9):
        region = sh.symmetric_difference_all(
            [
                sh.Polygon(poly)
                for poly in loop.rotate(model.LOOP_BED).slice(depth).to_polygons()
            ]
        )
        sections = sh.intersection(lines, region)
        measured = -sh.bounds(sections)[:, 1]
        errors.extend(abs(measured - expected))
    assert np.max(errors) < 0.015
    # A cylinder must reach the shelf before either side rim. These are
    # geometric gauges only. They cannot measure comfort or pad pressure.
    gauges = [20, 22, 24, 26]
    for dia in gauges:
        rod = (
            post(dia, 35, -17)
            .rotate((0, 90, 0))
            .translate((0, -body.REST - dia / 2 - 0.05, 0))
        )
        assert rod.min_gap(loop, 1) > 0.04
        assert (rod.translate((0, 0.15, 0)) ^ loop).volume() > 1
    result = {
        "width_mm": body.REST_WIDTH,
        "depth_with_edge_rounds_mm": body.REST_DEPTH,
        "dish_mm": body.DISH,
        "cad_profile_samples": len(errors),
        "cad_max_error_mm": round(float(max(errors)), 4),
        "gauge_diameters_mm": gauges,
    }
    if output is None:
        return result
    # Independent check of the inside outline from the actual Grip beads.
    paths, (x, y, base), _, _ = placed("grip", 2, output)
    mask = paths.model & (paths.z - base >= -1.35) & (paths.z - base <= 5.35)
    q = paths.q[mask]
    nearby = (np.maximum(q[:, 1], q[:, 3]) > y - 131) & (
        np.minimum(q[:, 1], q[:, 3]) < y - 125
    )
    q = q[nearby]
    # Probe the straight middle of the shelf on each of the relevant layers.
    deviations = []
    for hi in np.unique(q[:, 5]):
        rows = q[q[:, 5] == hi]
        for lateral in np.linspace(-9.75, 9.75, 21):
            u = x + lateral
            spans = rows[
                ((rows[:, 0] - u) * (rows[:, 2] - u) <= 0)
                & (np.abs(rows[:, 0] - rows[:, 2]) > 1e-6)
            ]
            center = spans[:, 1] + (u - spans[:, 0]) * (spans[:, 3] - spans[:, 1]) / (
                spans[:, 2] - spans[:, 0]
            )
            edge = y - np.min(center - spans[:, 4] / 2)
            deviations.append(
                abs(edge - body.REST - body.DISH * (2 * lateral / body.REST_WIDTH) ** 2)
            )
    assert len(deviations) > 1200 and max(deviations) < 0.10, max(deviations)
    return {
        **result,
        "sliced_profile_samples": len(deviations),
        "sliced_max_error_mm": round(float(max(deviations)), 4),
    }


def assembly_checks(spec=BLUE, quick=False):
    from functools import partial

    with ProcessPoolExecutor(5) as pool:
        results = list(
            pool.map(partial(pose, spec=spec), (0, 23, 46) if quick else range(47))
        )
    return {
        "full_assembly_poses": len(results),
        "wire_past_stop_plane_at_full_pull_mm": round(-min(results), 3),
    }


def shared_checks(output=None):
    data = {"joint": joint(), "thumb_rest": thumb_rest(output)}
    if output is not None:
        data.update(
            frame=shaft_paths("frame", 1, output),
            test_tip=shaft_paths("fit", 21, output),
            loop_margin_mm=socket_paths("grip", 2, output),
            sample_margin_mm=socket_paths("fit", 22, output),
        )
    return data


def run():
    report = {
        **shared_checks(OUT),
        **assembly_checks(),
        "guide": channels("frame", 1),
        "trigger": channels("grip", 5),
        "scope": "Rigid CAD and nominal toolpath widths only. No sag, adhesion, friction, or fit prediction.",
    }
    (OUT / "body-checks.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    run()
