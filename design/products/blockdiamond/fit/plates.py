"""Four Study 10 A1 body projects, with offline 3MF and toolpath checks.

Run python -m design.products.blockdiamond.fit.plates --slice-env "$BAMBU_ENV".
The lobes and bushings on F04 and F05 remain unchanged. J07 is independent.
"""

import argparse
import itertools
import json
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import numpy as np
import shapely as sh
import trimesh as tm
from matplotlib.collections import LineCollection
from matplotlib.figure import Figure
from matplotlib.patches import Polygon

from design.components.hardware import screw, wire
from design.components.printing.profiles import a1_petg

from .. import model as m
from .. import plates as base
from ..bars import plates as bars
from ..direct import plates as direct
from ..extend import plates as prior
from ..isosceles import plates as old
from ..rings import plates as legacy
from ..sculpt import plates as sculpt
from . import cam, cover, grip

DEFAULT = base.DEFAULT / "fit"
PLATES = tuple(
    replace(plate, name="J" + plate.name[1:])
    for plate in (*sculpt.PLATES[:3], bars.KIT)
)
NAVY, SLATE, PAPER = old.NAVY, old.SLATE, old.PAPER


def inventory(root):
    parts = {}
    targets = Counter(n for job in PLATES for row in job.rows for n in row)
    for name, desc in json.loads((root / "parts.json").read_text()).items():
        n = int(name[:2])
        if n not in targets:
            continue
        path = root / "stl" / name
        solid = tm.load_mesh(path)
        assert (
            solid.is_volume
            and solid.is_watertight
            and solid.is_winding_consistent
            and solid.body_count == 1
        ), name
        assert int(name.rsplit("_x", 1)[1].split(".")[0]) == desc["qty"] == targets[n]
        assert np.allclose(desc["size_mm"], solid.extents, atol=0.001)
        assert abs(solid.volume - desc["solid_mm3"]) < 0.003
        assert desc["faces"] == len(solid.faces) and n not in parts
        parts[n] = (path, desc, solid)
    assert set(parts) == set(targets)
    return parts


def frame(paths, x, y, layer, top):
    screws = [
        legacy.horizontal_clearance(paths, x + s * m.HALF, 4.8, layer) for s in m.SIDES
    ]
    guide = prior.horizontal(paths, y, cam.ANCHOR + 4.8)
    thumb = prior.horizontal(paths, y, grip.CROSS + 4.8)
    assert min(screws) > screw.THREAD and min(guide, thumb) > 2.2, (
        screws,
        guide,
        thumb,
    )
    sampled = []
    for z in (25.0, 50.0, 80.0, 100.0, top - 2.0):
        q = paths.q[paths.layer(paths.z[np.argmin(abs(paths.z - z))])]
        sizes = np.max(q[:, :2] + q[:, 4:5] / 2, axis=0) - np.min(
            q[:, :2] - q[:, 4:5] / 2, axis=0
        )
        assert np.allclose(sizes, [3.8, 5.4], atol=0.08), (z, sizes)
        sampled.append(sizes)
    return {
        "axle_screw_bore_mm": round(min(screws), 4),
        "rail_pin_opening_mm": round(thumb, 4),
        "fixed_guide_pin_opening_mm": round(guide, 4),
        "rail_sampling_width_depth_mm": np.round(sampled, 4).tolist(),
    }


def guide_pin(paths, x, y):
    z = cam.ANCHOR - cam.ENTRY
    head = prior.horizontal(paths, y, z, end=x - 3.40)
    shaft = prior.horizontal(paths, y, z, end=x + 4.30)
    assert head > 4.20 and shaft > 2.2, (head, shaft)
    return {
        "guide_pin_opening_mm": round(shaft, 4),
        "pin_counterbore_clear_diameter_mm": round(head, 4),
    }


def thumb(paths, x, y, mesh, layer):
    support_segments = int(
        np.count_nonzero(paths.support & (paths.q[:, 0] < x + mesh.extents[0] / 2 + 2))
    )
    assert not support_segments, support_segments
    mouth = y + mesh.extents[1] / 2
    gaps = []
    for z in np.unique(paths.z):
        hi = grip.BACK + z
        chord = cam.slide() & sh.box(hi - layer, -8, hi, 8)
        if chord.is_empty:
            continue
        half = chord.bounds[-1]
        gauge = sh.box(x - half, mouth - 16.5, x + half, mouth + 2)
        dist = paths.clearance(gauge, paths.layer(z))
        if dist is not None:
            gaps.append(dist)
    assert len(gaps) > 15 and min(gaps) > 0.08, gaps
    center_y = mouth + grip.STOP - grip.CROSS
    pin = paths.radius(x, center_y) * 2
    cap = 2 * paths.radius(
        x, center_y, paths.model & (paths.z > 3.3 - grip.BACK + 0.01)
    )
    assert pin > 2.20 and cap > 4.20, (pin, cap)
    return {
        "thumb_socket_min_gap_mm": round(min(gaps), 4),
        "thumb_pin_clear_diameter_mm": round(pin, 4),
        "thumb_counterbore_clear_diameter_mm": round(cap, 4),
        "thumb_support_segments": support_segments,
    }


def pin_size(paths, x, y):
    # The head lies at the bed, and the straight shaft begins at 1.00 mm.
    zone = paths.model & (np.linalg.norm(paths.q[:, :2] - [x, y], axis=1) < 3.0)
    head = paths.radial_envelope(x, y, zone & (paths.z <= 1.001), 2.55)
    shaft = paths.radial_envelope(x, y, zone & (paths.z > 1.01), 1.70)
    assert len(head) >= 8 and len(shaft) >= 70
    d1 = 2 * max(shaft.values())
    d2 = 2 * max(head.values())
    assert abs(d1 - 2.2) < 0.09 and abs(d2 - 4.2) < 0.09, (d1, d2)
    return [round(d1, 4), round(d2, 4)]


def placement(n):
    return next(v for k, v in cam.designs().items() if int(k[:2]) == n)


def seat(paths, n, x, y):
    # In assembly coordinates the clipped corners face +Z. The trigger
    # prints inverted relative to the guide. Map each profile into bed XY.
    flip = 1 if n == 3 else -1
    floor = cam.TOP - cam.ENTRY if n == 3 else cam.BASE - cam.BAR
    heights = np.unique(paths.z)
    level = heights[np.argmin(abs(heights - floor))]
    assert abs(level - floor) < 0.051, (n, level, floor)

    def bed(poly):
        return sh.affinity.translate(
            sh.affinity.scale(poly, yfact=flip, origin=(0, 0)), x, y
        )

    cuff = bed(cover.outline())
    wall = paths.model & (paths.z > level + 0.01)
    gap = paths.clearance(cuff, wall)
    extra = paths.clearance(bed(cover.outline(0.10)), wall)
    assert gap > 0.05 and extra > 0.05, (n, gap, extra)
    # Probe the inner and outer landing edges 0.30 mm inside the intended
    # cuff wall to avoid counting the tapered ends of deposited beads.
    aperture = sh.affinity.scale(cover.aperture(), yfact=-1, origin=(0, 0))
    band = cover.outline() - aperture
    core = band.buffer(-0.30)
    probes = sh.get_coordinates(bed(core).segmentize(0.12))
    bead = paths.q[paths.layer(level)]
    local = bead[np.linalg.norm(bead[:, :2] - [x, y], axis=1) < 12]
    lines = sh.linestrings(local[:, :4].reshape(-1, 2, 2))
    dz = np.min(
        sh.distance(sh.points(probes)[:, None], lines) - local[:, 4] / 2, axis=1
    )
    landing = sh.union_all(sh.buffer(lines, local[:, 4] / 2))
    overlap = (landing & bed(band)).area
    assert overlap > 0.91 * band.area, (n, overlap, band.area, float(dz.max()))
    return {
        "sleeve_nominal_profile_gap_mm": round(gap, 4),
        "sleeve_gap_0p1_expanded_mm": round(extra, 4),
        "sleeve_seat_height_mm": round(float(heights.max() - level), 4),
        "sleeve_seat_floor_mm": round(float(level), 4),
        "cuff_landing_samples": len(probes),
        "cuff_inner_probes_within_0p1_mm": int((dz < 0.10).sum()),
        "cuff_landing_area_mm2": round(overlap, 4),
        "cuff_landing_fraction": round(overlap / band.area, 5),
        "nominal_cuff_area_mm2": round(band.area, 4),
    }


def slider(paths, n, x, y):
    rail = sh.affinity.translate(cam.slide(), x, y)
    dist = paths.clearance(rail)
    extra = paths.clearance(rail, ~paths.model)
    assert dist > 0.08 and (extra is None or extra > 0.04), (n, dist, extra)
    return {
        "rail_margin_mm": round(dist, 4),
        "rail_to_brim_or_support_mm": round(extra, 4) if extra is not None else None,
    }


def wire_paths(paths, job, n, x, y):
    """Probe actual curved and straightened cables against full-width toolpaths."""
    part = placement(n)
    height = part.solid.rotate(part.bed).bounding_box()
    height = height[5] - height[2]
    wire_count = 0
    curves = []
    clearance = []
    interior = []
    extra = []
    points = 0
    flip = 1 if n == 3 else -1
    for side, hand in itertools.product((-1, 1), repeat=2):
        line = cam.lead(0.0, side, hand)[0]
        wire_count += 1
        samples = direct.bed_points(direct.resample(line, 0.10), part, (x, y))
        samples = samples[(samples[:, 2] > -1.25) & (samples[:, 2] < height + 1.25)]
        model = direct.surface_distances(paths, samples) - wire.WIRE / 2
        support = direct.surface_distances(paths, samples, True) - wire.WIRE / 2
        inside = (samples[:, 2] >= 0) & (samples[:, 2] <= height)
        assert min(model) > 0.05 and min(support) > 0.05, (
            n,
            side,
            hand,
            model.min(),
            support.min(),
            samples[np.argmin(model)],
        )
        curves.append(samples)
        clearance.append(model.min())
        extra.append(support.min())
        interior.append(model[inside].min())
        points += len(samples)
    if n == 3:
        # Include each projected tangent to the guide surface for all 47
        # positions. A second trace straightens the approach above the guide.
        samples = []
        for t in np.linspace(0, 1, 47):
            for side, hand in itertools.product((-1, 1), repeat=2):
                line = cam.lead(t, side, hand)[0]
                k = np.argmin(np.abs(-line[:, 1] - cam.ENTRY))
                assert abs(-line[k, 1] - cam.ENTRY) < 1e-6
                for nodes in [line[max(k - 24, 0) : k + 1], line[[66, k]]]:
                    vec = direct.resample(nodes, 0.1)
                    samples.extend(vec[vec[:, 1] < -cam.ENTRY + 1.4])
        bed = direct.bed_points(np.array(samples), part, (x, y))
        margin = direct.surface_distances(paths, bed) - wire.WIRE / 2
        assert margin.min() > 0.05, margin.min()
        job["inlet_approach_gap_mm"] = round(margin.min(), 4)
        job["inlet_poses"] = 47
        job["inlet_centers_abs_x_z_mm"] = [cam.GUIDE_X, cam.GUIDE_Z]
        job["upper_crimp_station_mm"] = cam.UPPER
    stations = [cam.ENTRY + 0.6, cam.ANCHOR, cam.TOP - 0.4] if n == 3 else [cam.BAR + 4]
    for station in stations:
        target = station - cam.ENTRY if n == 3 else cam.BASE - station
        tops = np.unique(paths.z)
        z = tops[np.argmin(abs(tops - target))]
        mid = (z + max(tops[tops < z])) / 2
        location = cam.ENTRY + mid if n == 3 else cam.BASE - mid
        markers = []
        for pts in curves:
            path = pts[::flip]
            zm = np.maximum.accumulate(path[:, 2])
            p = np.array([np.interp(mid, zm, path[:, i]) for i in (0, 1)])
            markers.append((p - [x, y]) * [1, flip])
        q = paths.q[paths.layer(z)]
        local = q[np.linalg.norm(q[:, :2] - [x, y], axis=1) < 26]
        edges = (local[:, :4].reshape(-1, 2, 2) - [x, y]) * [1, flip]
        job.setdefault("_wires", []).append(
            (location, edges, local[:, 4], np.array(markers))
        )
    return {
        "wire_count": wire_count,
        "probe_count": points,
        "probe_spacing_max_mm": 0.10,
        "wire_min_gap_by_lead_mm": np.round(clearance, 4).tolist(),
        "wire_min_gap_within_print_height_mm": round(min(interior), 4),
        "wire_min_gap_including_tails_mm": round(min(clearance), 4),
        "wire_to_brim_or_support_mm": round(min(extra), 4),
    }


def lettering(paths, x, y, mesh, job):
    """Check the front size and both rear channels in the printed thumb."""
    center = np.array([x, y + mesh.extents[1] / 2 + grip.STOP - grip.BADGE])
    numbers = grip.number()
    heights = (
        round(grip.SIZE_FLOOR - grip.BACK, 3),
        round(grip.REAR_FLOOR + grip.BACK, 3),
    )
    levels = np.unique(paths.z[paths.model & (np.abs(paths.q[:, 0] - x) < 13)])

    def level(value):
        real = levels[np.argmin(np.abs(levels - value))]
        assert abs(real - value) < 0.01
        return real

    result = {}
    for name, region, bottom, top, rear in [
        ("front_size", numbers, heights[0], heights[0] + 0.6, False),
        ("rear_diamond", grip.back_badge(), 0.0, -heights[1], True),
        ("rear_frame", grip.rear_rim(), 0.0, 0.4, True),
    ]:
        probes = sh.points(sh.get_coordinates(region.buffer(-0.245).segmentize(0.105)))
        assert len(probes) > 15
        slices = []
        for k in np.arange(round(bottom / 0.2) + 1, round(top / 0.2) + 1):
            ref = old.local_slice(paths, level(k * 0.2), center, np.array([15.0, 15.0]))
            if rear:
                ref = sh.affinity.scale(ref, xfact=-1, origin=(0.0, 0.0))
            gap = sh.distance(probes, ref)
            assert min(gap) > 0.02, (name, k, min(gap))
            slices.append(float(min(gap)))
            if k == 1:
                window = sh.box(-13, -11, 13, 13)
                islands = [
                    p.area
                    for p in sh.get_parts(ref)
                    if window.covers(p) and p.area > 0.001
                ]
                assert len(islands) == 1 and islands[0] > 15, islands
                result["rear_center_first_layer_mm2"] = round(islands[0], 4)
        surface = old.local_slice(
            paths, level(top + 0.2 if rear else bottom), center, np.array([15.0, 15.0])
        )
        if rear:
            surface = sh.affinity.scale(surface, xfact=-1, origin=(0.0, 0.0))
        setbacks = sh.distance(probes, surface)
        assert float(max(setbacks)) < 0.16, (name, max(setbacks))
        result.update(
            {
                f"{name}_open_stroke_gap_mm": round(min(slices), 4),
                f"{name}_stroke_probes": len(slices) * len(probes),
                f"{name}_floor_max_gap_mm": round(float(max(setbacks)), 4),
            }
        )
    return result


def diamond(paths, x, y, job):
    """Look through the actual transverse layers at the guide symbol."""
    u = np.arange(-3.4, 3.41, 0.025)
    rays = sh.linestrings(
        np.stack([np.c_[u * 0 + cam.FLOOR - 0.55, -u], np.c_[u * 0 + 10.0, -u]], axis=1)
    )
    mid = cam.BADGE - cam.ENTRY
    roof = np.unique(paths.z)
    roof = roof[abs(roof - 0.1 - mid) < 2.86]
    rows = []
    for z in roof:
        q = paths.q[paths.layer(z)]
        q = q[np.maximum(q[:, 0], q[:, 2]) > x + cam.FLOOR - 0.5]
        faces = sculpt.beads(q, [x, y])
        hits = sh.intersection(faces, rays)
        rows.append(sh.bounds(hits)[:, 2])
    depth = np.array(rows)
    yloc = mid + 0.1 - roof
    mask = sh.contains_xy(cam.badge().buffer(-0.25), u[None, :], yloc[:, None])
    assert np.any(mask) and np.isfinite(depth[mask]).all()
    error = np.abs(depth[mask] - cam.FLOOR)
    assert max(error) < 0.14, max(error)
    from scipy.ndimage import label

    ids, count = label(depth < cam.FLOOR + 0.25)
    assert len(np.unique(ids[mask])) == 2 and count >= 2 and not np.any(ids[mask] == 0)
    return {
        "guide_diamond_samples": int(mask.sum()),
        "guide_diamond_floor_error_mm": round(float(error.max()), 4),
        "guide_diamond_distinct_pieces": 2,
    }


def inspect(job, d, parts):
    rows, first = direct.controls(job, d)
    combined = legacy.Paths(rows)
    checks = job["checks"] = {}
    dims = []
    for obj in job["objects"]:
        n = int(obj["stl"][:2])
        x, y = obj["center"]
        mesh = parts[n][2]
        # Studio can refine the top layers independently on a shared bed.
        # The grip and thumb have a 24 mm gap. Keep the local Z sequence,
        # all nearby supports and the entire brim for each set of probes.
        paths = combined
        if n in (2, 5):
            paths = legacy.Paths(
                [r for r in rows if abs(r[3][0] - x) < mesh.extents[0] / 2 + 11.9]
            )
        obj["bed_contacts_mm2"], obj["vertical_bores_mm"] = direct.profile_checks(
            paths, mesh, x, y
        )
        if n == 1:
            checks.update(frame(paths, x, y, job["layer_mm"], obj["height_mm"]))
        elif n == 2:
            checks.update(thumb(paths, x, y, mesh, job["layer_mm"]))
            checks.update(lettering(paths, x, y, mesh, job))
        elif n in (3, 5):
            checks.update(slider(paths, n, x, y))
            checks.update(wire_paths(paths, job, n, x, y))
            checks.update(seat(paths, n, x, y))
            if n == 3:
                checks.update(guide_pin(paths, x, y))
                checks.update(diamond(paths, x, y, job))
            else:
                assert np.allclose(
                    [cam.SPLICE - cam.BASE, cam.SPLICE_Z],
                    [prior.cam.SPLICE - prior.cam.BASE, prior.cam.SPLICE_Z],
                )
                checks.update(prior.verify_splices(paths, x, y))
        elif n == 4:
            dims.append(pin_size(paths, x, y))
    if dims:
        assert len(dims) == 2
        checks["both_pin_shaft_cap_diameters_mm"] = dims
        bars.hardware_checks(job, paths)
    print(job["file"], job["seconds"], job["grams"], checks, flush=True)
    return first


def trial(job, root, env, parts):
    out = root / "plates"
    with tempfile.TemporaryDirectory(dir=out, prefix=".trial-") as scratch:
        d = Path(scratch)
        base.invoke(out / job["file"], d, env)
        return inspect(job, d, parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=DEFAULT)
    ap.add_argument("--slice-env", type=Path, help="Local Bambu Studio setup script")
    args = ap.parse_args()
    root = args.root.resolve()
    out = root / "plates"
    out.mkdir(parents=True, exist_ok=True)
    parts = inventory(root)
    jobs = [sculpt.generate(p, parts, out) for p in PLATES]
    total = {"objects": sum(len(j["objects"]) for j in jobs), "projects": len(jobs)}
    report = {
        "slicer": "Bambu Studio " + a1_petg()["version"],
        "machine": "Bambu A1 / 0.4 mm / textured PEI / PETG Basic",
        "mode": "Project checks only",
        "jobs": jobs,
        "total": total,
    }
    if args.slice_env:
        env = args.slice_env.resolve(strict=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            first = list(pool.map(lambda j: trial(j, root, env, parts), jobs))
        bridge, hand, guide, hardware = [j["checks"] for j in jobs]
        shaft, head = np.max(hardware["both_pin_shaft_cap_diameters_mm"], axis=0)
        diam = (
            min(
                bridge["rail_pin_opening_mm"],
                bridge["fixed_guide_pin_opening_mm"],
                hand["thumb_pin_clear_diameter_mm"],
                guide["guide_pin_opening_mm"],
            )
            - shaft
        )
        head_gap = (
            min(
                hand["thumb_counterbore_clear_diameter_mm"],
                guide["pin_counterbore_clear_diameter_mm"],
            )
            - head
        )
        assert min(diam, head_gap) > 0, (diam, head_gap)
        total.update(
            seconds=round(sum(j["seconds"] for j in jobs), 3),
            grams=round(sum(j["grams"] for j in jobs), 4),
            smallest_pin_diametral_margin_mm=round(float(diam), 4),
            smallest_cap_diametral_margin_mm=round(float(head_gap), 4),
        )
        report["mode"] = "Offline trial slices"
        preview(out, jobs, first)
        wire_figure(out, jobs)
        for j in jobs:
            j.pop("_wires", None)
    for job in jobs:
        assert sha256((out / job["file"]).read_bytes()).hexdigest() == job["sha256"]
        for obj in job["objects"]:
            assert (
                sha256((root / "stl" / obj["stl"]).read_bytes()).hexdigest()
                == obj["source_sha256"]
            )
    (out / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(total)


def wire_figure(out, jobs):
    """Show layer paths and the opposing pin in four registered sections."""
    from matplotlib.collections import LineCollection
    from matplotlib.figure import Figure
    from matplotlib.patches import Circle

    navy, gray = "#172C43", "#486071"
    # In the projected view the wire order is cap 12 inner/outer then 11 inner/outer.
    colors = ["#1558b2", "#b95a0d", "#007c71", "#ae355b"]
    cuts = sorted(
        [view for job in jobs for view in job.get("_wires", [])], key=lambda a: a[0]
    )
    assert len(cuts) == 4
    by_n = {int(o["stl"][:2]): job["checks"] for job in jobs for o in job["objects"]}
    guide, trigger = by_n[3], by_n[5]
    fig = Figure(figsize=(14.4, 6.4), facecolor="#F8F9F6")
    fig.text(
        0.04,
        0.90,
        "Four cables through the slim stem",
        fontsize=22,
        color=navy,
        weight="bold",
    )
    fig.text(
        0.04,
        0.837,
        "Bambu Studio layer paths    /    Colored dots show the 0.61 mm wires. Gray shows the rail and the transverse pin in the assembly.",
        fontsize=11,
        color=gray,
    )
    titles = [
        "03    Inlets",
        "03    Fixed pin",
        "03    Exit to the spiral",
        "05    Moving trigger",
    ]
    details = [
        f"Guide clearance    {guide['wire_min_gap_within_print_height_mm']:.2f} mm",
        f"Pin opening    Ø{guide['guide_pin_opening_mm']:.2f} mm",
        f"Cuff gap    {guide['sleeve_nominal_profile_gap_mm']:.2f} mm",
        f"Trigger clearance    {trigger['wire_min_gap_within_print_height_mm']:.2f} mm",
    ]
    for i, (station, segments, widths, points) in enumerate(cuts):
        left = 0.04 + i * 0.236
        fig.text(left, 0.738, titles[i], fontsize=13, color=navy, weight="bold")
        fig.text(
            left,
            0.69,
            f"{station:.1f} mm from the axles at rest",
            fontsize=10,
            color=gray,
        )
        ax = fig.add_axes([left, 0.217, 0.215, 0.435], facecolor="none")
        half = [11.4, 9.5, 9.0, 10.2][i]
        ax.set(xlim=(-half, half), ylim=(-half, half))
        ax.set_aspect("equal")
        ax.set_axis_off()
        scale = fig.get_figheight() * 0.435 / (2 * half) * 72
        ax.add_collection(
            LineCollection(
                segments,
                linewidths=widths * scale,
                colors="#386793" if i < 3 else "#364353",
                capstyle="round",
            )
        )
        for ring in cam.bridge().rotate((-90, 0, 0)).slice(station).to_polygons():
            ax.add_patch(
                Polygon(ring, edgecolor="#8296A6", facecolor="#D6DFE4", lw=0.65)
            )
        if i == 1:
            pin = cam.upper_pin()
            for ring in pin.rotate((-90, 0, 0)).slice(station).to_polygons():
                ax.add_patch(
                    Polygon(
                        ring, edgecolor="#8193A0", facecolor="#A2B6C8", lw=0.7, zorder=2
                    )
                )
        for pt, color in zip(points, colors, strict=True):
            ax.add_patch(Circle(pt, wire.WIRE / 2, fc=color, ec="none", zorder=3))
        fig.text(left, 0.158, details[i], fontsize=10, weight="bold", color=navy)
    fig.text(
        0.04,
        0.075,
        "Each view has its own scale. Cuff gap compares the nominal end with the printed seat. Check for loose strands, sag and rubbing.",
        fontsize=10,
        color=gray,
    )
    for suffix in ["png", "pdf"]:
        fig.savefig(out / f"cable-sections.{suffix}", dpi=160)


def preview(out, jobs, first):
    fig = Figure(figsize=(10.8, 8.1), facecolor=PAPER)
    fig.text(
        0.04,
        0.93,
        "B4   /   Study 10      First-layer paths",
        size=19.4,
        weight="bold",
        color=NAVY,
    )
    fig.text(
        0.04,
        0.884,
        "PETG Basic  ·  0.4 mm nozzle  ·  Orange shows supports. Tan shows the brim. Views use separate scales.",
        size=10.6,
        color=SLATE,
    )
    for i, (job, rows) in enumerate(zip(jobs, first, strict=True)):
        left = 0.04 + 0.48 * (i % 2)
        top = 0.808 - 0.384 * (i // 2)
        title = [
            "J01   White frame",
            "J02   Black thumb and grip",
            "J03   Blue cable guide",
            "J06   Black pins and axle bars",
        ][i]
        fig.text(left, top, title, size=13, weight="bold", color=NAVY)
        fig.text(
            left,
            top - 0.033,
            f"{len(job['objects'])} {'piece' if len(job['objects']) == 1 else 'pieces'}   /   {round(job['seconds'] / 60)} min   /   {job['grams']:.2f} g   /   {job['layer_mm']:.2f} mm layers",
            size=10.0,
            color=SLATE,
        )
        ax = fig.add_axes((left, top - 0.336, 0.43, 0.282), facecolor="none")
        ax.set_aspect("equal")
        ax.axis("off")
        q = np.array([[a, b] for _, _, a, b in rows])
        low = q.min(axis=(0, 1)) - 1
        high = q.max(axis=(0, 1)) + 1
        ax.set(xlim=(low[0], high[0]), ylim=(low[1], high[1]))
        dots = 72 * min(
            ax.get_position().width * fig.get_figwidth() / (high[0] - low[0]),
            ax.get_position().height * fig.get_figheight() / (high[1] - low[1]),
        )
        color = {"black": old.BLACK, "white": "#687f94", "blue": m.BLUE}[job["color"]]
        colors = [
            "#dd7028"
            if k.startswith("Support")
            else "#b88c49"
            if k == "Brim"
            else color
            for k, *_ in rows
        ]
        ax.add_collection(
            LineCollection(
                q,
                linewidths=[w * dots for _, w, *_ in rows],
                capstyle="round",
                colors=colors,
            )
        )
    fig.text(
        0.04,
        0.036,
        "Also use F04 lobes, F05 bushings and J07 spiral. Unprinted souvenir. Never for climbing or support.",
        size=10.2,
        color=SLATE,
    )
    fig.savefig(out / "first-layers.png", dpi=165)


if __name__ == "__main__":
    main()
