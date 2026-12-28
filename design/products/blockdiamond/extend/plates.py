"""Build the six body plates for the B4 with an expanding protector.

Use --slice-env /path/to/bambu-env.sh for an offline A1 trial. The separate
E07 job contains the relaxed spiral. No project contains printer commands.
"""

import argparse
import itertools
import json
import math
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import shapely as sh
import trimesh as tm

from design.components.hardware import wire
from design.components.printing import bambu as bp
from design.components.printing.profiles import a1_petg

from .. import plates as base
from ..direct import plates as direct
from ..rings import plates as legacy
from ..rings.plate_figure import plot
from . import cam

DEFAULT = base.DEFAULT / "extend"
PLATES = tuple(
    replace(
        p,
        name="E" + p.name[1:],
        rows=((4, 4), *p.rows[1:]) if p.rows[0] == (4,) else p.rows,
    )
    for p in direct.PLATES
)


def generate(plate, parts, out):
    if plate.rows != ((3,),):
        return direct.generate(plate, parts, out)
    # The two-volume writer checks both newly cut meshes, every transform
    # and the paired spool assignments. It embeds a fixed title. Relabel the
    # two text fields, then verify a byte-for-byte round trip of the contents.
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        job = direct.stripe(plate, parts, Path(tmp))
        source = Path(tmp) / job["file"]
        with ZipFile(source) as z:
            before = {name: z.read(name) for name in z.namelist()}
    dest = out / f"B4-{plate.name}-blue-black.3mf"
    old, new = source.stem.encode(), dest.stem.encode()
    assert {k for k, v in before.items() if old in v} == {bp.MODEL, bp.MODEL_SETTINGS}
    bp.archive(dest, {k: v.replace(old, new) for k, v in before.items()})
    with ZipFile(dest) as z:
        assert z.testzip() is None
        assert {k: z.read(k).replace(new, old) for k in z.namelist()} == before
    job.update(file=dest.name, sha256=sha256(dest.read_bytes()).hexdigest())
    return job


def horizontal(paths, y, z, start=-np.inf, end=np.inf):
    """Clear diameter for a pin along X, including the full printed bead."""
    q = paths.q
    mask = (np.maximum(q[:, 0], q[:, 2]) + q[:, 4] / 2 >= start) & (
        np.minimum(q[:, 0], q[:, 2]) - q[:, 4] / 2 <= end
    )
    p = q[mask]
    heights = np.unique(paths.z)
    low = np.r_[0.0, heights[:-1]][np.searchsorted(heights, p[:, 5])]
    dx = np.maximum(
        np.maximum(np.minimum(p[:, 1], p[:, 3]) - y, y - np.maximum(p[:, 1], p[:, 3]))
        - p[:, 4] * 0.5,
        0,
    )
    dz = np.maximum(np.maximum(z - p[:, 5], low - z), 0)
    return float(2 * np.min(np.hypot(dx, dz)))


def verify_rail(paths, x, y, layer, top):
    result = direct.verify_rail(paths, x, y, layer, top)
    anchor = horizontal(paths, y, cam.ANCHOR + 4.8)
    assert anchor > 2.48, anchor
    result["fixed_guide_pin_opening_mm"] = round(anchor, 4)
    return result


def verify_guide(paths, x, y):
    z = cam.ANCHOR - cam.ENTRY
    # The guide is blind on the front face. The cap and tip probes stop
    # just before the contact shoulders to avoid counting the end walls.
    cap = horizontal(paths, y, z, end=x - 6.03)
    hole = horizontal(paths, y, z, end=x + 5.69)
    assert cap > 4.70 and hole > 2.48, (cap, hole)
    return {
        "pin_counterbore_clear_diameter_mm": round(cap, 4),
        "guide_pin_opening_mm": round(hole, 4),
    }


def verify_seat(paths, x, y, z):
    # Check the opening over the full printed seat depth. Along three
    # circles common to both the flatted and round ends of the spiral,
    # sample the actual printed top. This does not predict adhesive strength.
    mask = paths.model & (paths.z > z + 0.01)
    bore = 2 * paths.radius(x, y, mask)
    assert bore > 16.8, bore
    levels = np.unique(paths.z)
    floor = levels[abs(levels - z).argmin()]
    rows = paths.q[paths.layer(floor)]
    angles = np.radians(np.arange(0, 360, 5))
    points = (
        np.array([6.85, 7.25, 7.65])[:, None, None]
        * np.c_[np.cos(angles), np.sin(angles)]
    ).reshape(-1, 2) + [x, y]
    lines = sh.linestrings(rows[:, :4].reshape((-1, 2, 2)))
    gaps = (
        sh.distance(sh.points(points)[:, None], lines[None, :]) - rows[None, :, 4] / 2
    ).min(axis=1)
    assert abs(floor - z) < 0.051 and gaps.max() < 0.10, (z, floor, float(gaps.max()))
    return {
        "sleeve_seat_bore_mm": round(float(bore), 4),
        "printed_seat_depth_mm": round(float(levels.max() - floor), 4),
        "annular_landing_samples": len(points),
        "annular_landing_max_surface_gap_mm": round(max(0, float(gaps.max())), 4),
    }


def verify_badge(paths, x, y):
    """Sample stroke interiors on the inclined outer face of the trigger."""
    shape = cam.badge().buffer(-0.28)
    depths = []
    for h in np.unique(paths.z):
        v = h - 0.10 - (cam.BASE - 75.0)
        test = shape.intersection(sh.LineString([(-10, v), (10, v)]))
        if test.is_empty:
            continue
        for region in sh.get_parts(test):
            u = region.centroid.x
            d = paths.radius(x + 9.1, y + u, paths.layer(h))
            depths.append(d)
    assert len(depths) >= 20 and min(depths) > 0.10, (
        len(depths),
        min(depths, default=None),
    )
    return {
        "bd_recess_samples": len(depths),
        "bd_minimum_stroke_clearance_mm": round(float(min(depths)), 4),
    }


def badge_figure(out, paths, x, y):
    """Intersect the actual outer beads with front-facing rays on every layer.

    The black trigger needs no material change. Show the printable floor in
    white to illustrate paint contrast on the real 0.2 mm layer staircase.
    """
    from matplotlib.colors import ListedColormap
    from matplotlib.figure import Figure
    from matplotlib.patches import Polygon
    from scipy.ndimage import binary_fill_holes, label

    shape = cam.badge()
    u = np.arange(-6.99, 7.0, 0.02)
    rays = sh.linestrings(
        np.stack([np.c_[u * 0 + 7.0, u], np.c_[u * 0 + 11.0, u]], axis=1)
    )
    levels = np.unique(paths.z)
    mid = cam.BASE - 75.0
    levels = levels[(levels > mid - 3.2) & (levels < mid + 3.21)]
    assert np.allclose(np.diff(levels), 0.2)
    samples = []
    for h in levels:
        q = paths.q[paths.layer(h)]
        q = q[
            (np.maximum(q[:, 0], q[:, 2]) >= x + 7.0)
            & (np.minimum(q[:, 1], q[:, 3]) <= y + 7.5)
            & (np.maximum(q[:, 1], q[:, 3]) >= y - 7.5)
        ]
        lines = sh.linestrings(q[:, :4].reshape(-1, 2, 2) - [x, y])
        beads = sh.unary_union(sh.buffer(lines, q[:, 4] / 2))
        samples.append(sh.bounds(sh.intersection(beads, rays))[:, 2])
    # The cheek falls behind the same depth near the edges of this crop.
    # Only continuous islands connected to an actual stroke are recesses.
    field = np.asarray(samples)
    assert np.isfinite(field).all()
    mask, n = label(field < cam.PAINT_DEPTH + 0.25)
    ideal = sh.contains_xy(shape, u[None, :], (levels - 0.1 - mid)[:, None])
    islands = np.unique(mask[ideal & (mask != 0)])
    ink = np.isin(mask, islands)
    assert n >= len(islands) == 4
    holes = label(binary_fill_holes(ink) & ~ink)[1]
    assert holes == 3, holes
    navy, gray, black, cream = "#172C43", "#486071", "#212630", "#F4F7FB"
    fig = Figure(figsize=(11.4, 4.6), facecolor="#F8F9F6")
    fig.text(
        0.04,
        0.885,
        "BD    /    Recess on the trigger",
        size=19,
        weight="bold",
        color=navy,
    )
    fig.text(
        0.04,
        0.812,
        "White shows the floor of the recess. Print the trigger in black PETG and add paint after the fit check.",
        size=11,
        color=gray,
    )
    for i, title in enumerate(("CAD profile", "A1 layer paths    /    0.20 mm")):
        left = 0.04 + 0.475 * i
        ax = fig.add_axes([left, 0.166, 0.443, 0.504], facecolor=black)
        ax.set_aspect("equal")
        ax.set(xlim=(-7, 7), ylim=(-3.2, 3.2))
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_visible(False)
        if not i:
            for part in sh.get_parts(shape):
                ax.add_patch(Polygon(np.array(part.exterior.coords), fc=cream))
                for hole in part.interiors:
                    ax.add_patch(Polygon(np.array(hole.coords), fc=black))
        else:
            ax.imshow(
                ink,
                origin="lower",
                extent=(-7, 7, -3.2, 3.2),
                interpolation="nearest",
                cmap=ListedColormap([black, cream]),
            )
        fig.text(left, 0.702, title, color=navy, size=12, weight="bold")
    fig.text(
        0.04,
        0.065,
        "Both views cover 14.0 × 6.4 mm. The right view uses full bead widths. Surface finish and paint coverage need a physical check.",
        size=9.5,
        color=gray,
    )
    fig.savefig(out / "badge.png", dpi=160)


def verify_splices(paths, x, y):
    # Project the largest compressed tube only where it enters the pocket.
    # A tube that just touches the roof is acceptable at the design station.
    diameter, length = wire.ENVELOPE
    reach = cam.SPLICE - cam.BASE
    half = math.sqrt((diameter / 2) ** 2 - reach**2)
    margins = []
    bridges = []
    depths = []
    for sign in (-1, 1):
        u = y + sign * cam.SPLICE_Z
        gauge = sh.box(x - length / 2, u - half, x + length / 2, u + half)
        first_roof = min(paths.z[paths.model & sh.intersects(paths.lines, gauge)])
        depth = max(paths.z[paths.z < first_roof - 0.01])
        material = paths.model & (paths.z <= depth + 0.01)
        margins.append(paths.clearance(gauge, material))
        assert paths.clearance(gauge, ~paths.model) > 0.05
        bridges.append(
            int(
                np.count_nonzero(
                    sh.intersects(
                        paths.lines[paths.bridge & paths.layer(first_roof)], gauge
                    )
                )
            )
        )
        depths.append(depth)
    assert (
        min(depths) + reach >= diameter / 2 - 0.0001
        and min(margins) > 0.08
        and min(bridges) > 0
    ), (depths, margins, bridges)
    return {
        "splice_pocket_depth_mm": np.round(depths, 4).tolist(),
        "splice_pocket_side_margin_mm": round(min(margins), 4),
        "splice_roof_bridge_segments": bridges,
        "splice_pocket_roof_margin_mm": round(
            float(min(depths) + reach - diameter / 2), 4
        ),
    }


def verify_leads(paths, job, n, x, y):
    """Track the complete wire bends and straight runs through printed layers."""
    part = next(v for k, v in cam.designs().items() if int(k[:2]) == n)
    top = part.solid.rotate(part.bed).bounding_box()[5]
    bottom = part.solid.rotate(part.bed).bounding_box()[2]
    # 03 prints nose down. 05 prints finger-bar underside down.
    flip = 1 if n == 3 else -1
    stations = [cam.ENTRY + 0.6, cam.ANCHOR, cam.TOP - 0.4] if n == 3 else [76.0]
    curves = []
    gaps = []
    interior = []
    extra = []
    count = 0
    step = 0.10
    for side, sign in itertools.product((-1, 1), repeat=2):
        nodes = cam.lead(0, side, sign)[0]
        points = direct.bed_points(direct.resample(nodes, step), part, (x, y))
        points = points[(points[:, 2] > -1.25) & (points[:, 2] < top - bottom + 1.25)]
        gaps_mm = direct.surface_distances(paths, points) - wire.WIRE / 2
        removable_gap = (
            direct.surface_distances(paths, points, support=True) - wire.WIRE / 2
        )
        inside = (points[:, 2] >= 0) & (points[:, 2] <= top - bottom)
        assert min(gaps_mm) > 0.05 and min(removable_gap) > 0.05, (
            n,
            side,
            sign,
            min(gaps_mm),
            min(removable_gap),
        )
        gaps.append(min(gaps_mm))
        interior.append(min(gaps_mm[inside]))
        extra.append(min(removable_gap))
        count += len(points)
        curves.append(points)
    # The fixed inlets see different approach angles throughout the pull.
    # The trigger and its end bends translate together. Recheck every
    # incoming segment against the first layer of the fixed guide.
    if n == 3:
        approach = []
        for t in np.linspace(0, 1, 47):
            for side, sign in itertools.product((-1, 1), repeat=2):
                path = cam.lead(t, side, sign)[0]
                k = np.argmin(np.abs(-path[:, 1] - cam.ENTRY))
                assert abs(-path[k, 1] - cam.ENTRY) < 1e-6
                tangent = path[k - 1] - path[k]
                approach.extend(
                    path[k]
                    + np.linspace(0, 1.25, 14)[:, None]
                    * tangent
                    / np.linalg.norm(tangent)
                )
        pos = direct.bed_points(np.array(approach), part, (x, y))
        for support in (True, False):
            distances = direct.surface_distances(paths, pos, support) - wire.WIRE / 2
            assert distances.min() > 0.05, distances.min()
            if not support:
                job["inlet_approach_gap_mm"] = round(float(distances.min()), 4)
                job["inlet_poses"] = 47
    # Store selected layers in a consistent view down the assembled stem.
    sections = job.setdefault("_wires", [])
    for station in stations:
        target = station - cam.ENTRY if n == 3 else cam.BASE - station
        roof = np.unique(paths.z)
        z = roof[np.argmin(abs(roof - target))]
        mid_z = (z + max(roof[roof < z])) / 2
        location = cam.ENTRY + mid_z if n == 3 else cam.BASE - mid_z
        points = []
        for curve in curves:
            path = curve[::flip]
            pts = np.array([np.interp(mid_z, path[:, 2], path[:, i]) for i in (0, 1)])
            points.append((pts - [x, y]) * [1, flip])
        q = paths.q[paths.layer(z)]
        rows = q[np.linalg.norm(q[:, :2] - [x, y], axis=1) < 24]
        edges = (rows[:, :4].reshape((-1, 2, 2)) - [x, y]) * [1, flip]
        sections.append((location, edges, rows[:, 4], np.array(points)))
    return {
        "wire_count": len(curves),
        "probe_count": count,
        "probe_spacing_max_mm": step,
        "wire_min_gap_by_lead_mm": np.round(gaps, 4).tolist(),
        "wire_min_gap_within_print_height_mm": round(float(min(interior)), 4),
        "wire_min_gap_including_tails_mm": round(float(min(gaps)), 4),
        "wire_to_brim_or_support_mm": round(float(min(extra)), 4),
    }


def wire_figure(out, jobs):
    """Show layer paths and the opposing pin in four registered sections."""
    from matplotlib.collections import LineCollection
    from matplotlib.figure import Figure
    from matplotlib.patches import Circle, Polygon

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
        "Four cables through a fixed guide",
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
        f"Seat bore    Ø{guide['sleeve_seat_bore_mm']:.2f} mm",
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
        half = [16.65, 15.5, 10.7, 11.8][i]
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
        "Each view has its own scale. Clearances use the full bead width. Inspect the actual wire paths and both spring seats for sag and strings.",
        fontsize=10,
        color=gray,
    )
    for suffix in ["png", "pdf"]:
        fig.savefig(out / f"cable-sections.{suffix}", dpi=160)


def inspect(job, d, root):
    # Use the original groove and lobe checks for the unchanged head.
    if {int(o["stl"][:2]) for o in job["objects"]} <= {4, 6, 7, 8, 9, 10, 11, 12}:
        first = legacy.inspect(job, d, root)
        if any(o["stl"].startswith("04_") for o in job["objects"]):
            # Track both copies separately, including their cap diameters.
            paths = legacy.Paths(list(base.paths(d / "plate_1.gcode")))
            dims = []
            for obj in job["objects"]:
                if not obj["stl"].startswith("04_"):
                    continue
                x, y = obj["center"]
                shaft = paths.radial_envelope(x, y, paths.z > 1.26, 2.1)
                cap = paths.radial_envelope(x, y, paths.z < 1.16, 3)
                dims.append(
                    [round(float(2 * max(t.values())), 4) for t in [shaft, cap]]
                )
            assert len(dims) == 2
            job["checks"]["both_pin_shaft_cap_diameters_mm"] = dims
        return first
    rows, first = direct.controls(job, d)
    checks = {}
    paths = legacy.Paths(rows)
    for obj in job["objects"]:
        n = int(obj["stl"][:2])
        x, y = obj["center"]
        mesh = tm.load_mesh(root / "stl" / obj["stl"])
        obj["bed_contacts_mm2"], obj["vertical_bores_mm"] = direct.profile_checks(
            paths, mesh, x, y
        )
        if n == 2:
            checks.update(direct.verify_thumb(paths, x, y, mesh, job["layer_mm"]))
        if n in (3, 5):
            checks.update(direct.verify_slider(paths, x, y))
            checks.update(verify_leads(paths, job, n, x, y))
        if n == 3:
            checks.update(verify_guide(paths, x, y))
            checks.update(verify_seat(paths, x, y, cam.TOP - cam.ENTRY))
        if n == 5:
            checks.update(verify_badge(paths, x, y))
            badge_figure(root / "plates", paths, x, y)
            checks.update(verify_seat(paths, x, y, cam.BASE - cam.BAR))
            checks.update(verify_splices(paths, x, y))
        if n == 1:
            checks.update(verify_rail(paths, x, y, job["layer_mm"], obj["height_mm"]))
    job["checks"] = checks
    print(job["file"], job["seconds"], job["grams"], job["checks"], flush=True)
    return first


def trial(job, root, env):
    out = root / "plates"
    with tempfile.TemporaryDirectory(dir=out, prefix=".trial-") as scratch:
        d = Path(scratch)
        base.invoke(out / job["file"], d, env)
        return inspect(job, d, root)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=DEFAULT)
    ap.add_argument(
        "--slice-env", type=Path, help="Local shell setup for trial slicing"
    )
    args = ap.parse_args()
    root = args.root.resolve()
    out = root / "plates"
    out.mkdir(parents=True, exist_ok=True)
    parts = legacy.inventory(root, PLATES)
    jobs = [generate(plate, parts, out) for plate in PLATES]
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
        with ThreadPoolExecutor(max_workers=3) as workers:
            first = list(workers.map(lambda j: trial(j, root, env), jobs))
        bypart = {int(o["stl"][:2]): j["checks"] for j in jobs for o in j["objects"]}
        dims = bypart[4]["both_pin_shaft_cap_diameters_mm"]
        shaft, cap = np.max(dims, axis=0)
        pin_margin = (
            min(
                bypart[1]["fixed_guide_pin_opening_mm"],
                bypart[1]["rail_pin_opening_mm"],
                bypart[2]["thumb_pin_clear_diameter_mm"],
                bypart[3]["guide_pin_opening_mm"],
            )
            - shaft
        )
        cap_margin = (
            min(
                bypart[2]["thumb_counterbore_clear_diameter_mm"],
                bypart[3]["pin_counterbore_clear_diameter_mm"],
            )
            - cap
        )
        assert pin_margin > 0 and cap_margin > 0, (pin_margin, cap_margin)
        total.update(
            smallest_pin_diametral_margin_mm=round(float(pin_margin), 4),
            smallest_cap_diametral_margin_mm=round(float(cap_margin), 4),
        )
        plot(out, jobs)
        wire_figure(out, jobs)
        for j in jobs:
            j.pop("_section", None)
            j.pop("_wires", None)
        base.preview(out, jobs, first)
        total.update(
            seconds=round(sum(j["seconds"] for j in jobs), 3),
            grams=round(sum(j["grams"] for j in jobs), 4),
        )
        report["mode"] = "Offline trial slices"
    (out / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(total)


if __name__ == "__main__":
    main()
