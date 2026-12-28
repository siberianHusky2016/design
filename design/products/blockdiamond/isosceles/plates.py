"""Generate and optionally slice G02 and G06, the changed plates in Study 07.

Run python -m design.products.blockdiamond.isosceles.plates --slice-env "$BAMBU_ENV".
The five unchanged projects keep their existing Study 06 identifiers.
"""

import argparse
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import manifold3d as md
import numpy as np
import shapely as sh
import trimesh as tm
from matplotlib.figure import Figure
from matplotlib.patches import Polygon

from design.components.printing.profiles import a1_petg

from .. import plates as base
from ..direct import plates as direct
from ..extend import plates as prior
from ..rings import head
from ..rings import plates as legacy
from ..sculpt import plates as previous

DEFAULT = base.DEFAULT / "isosceles"
PLATES = tuple(
    replace(previous.PLATES[i], name="G" + previous.PLATES[i].name[1:]) for i in (1, 5)
)
NAVY, SLATE, PAPER, BLACK = "#132d46", "#486173", "#f8f9f6", "#273745"


def inventory(root):
    """Allow either a full or a changed-parts-only inventory."""
    data = json.loads((root / "parts.json").read_text())
    parts = {}
    for name, desc in data.items():
        n = int(name[:2])
        if n not in {2, 4, 5, 11, 12}:
            continue
        source = root / "stl" / name
        mesh = tm.load_mesh(source)
        assert mesh.is_volume and mesh.is_watertight and mesh.body_count == 1
        assert len(mesh.faces) == desc["faces"]
        assert abs(mesh.volume - desc["solid_mm3"]) < 0.003
        assert np.allclose(mesh.extents, desc["size_mm"], atol=0.001)
        assert (
            int(name.rsplit("_x", 1)[1].split(".")[0])
            == desc["qty"]
            == (2 if n == 4 else 1)
        )
        parts[n] = (source, desc, mesh)
    assert sorted(parts) == [2, 4, 5, 11, 12]
    return parts


def solid(mesh):
    return md.Manifold(md.Mesh(mesh.vertices.astype("f4"), mesh.faces.astype("u4")))


def draw(ax, g, color, cutout=PAPER):
    for poly in sh.get_parts(g):
        if not isinstance(poly, sh.Polygon):
            continue
        ax.add_patch(Polygon(np.asarray(poly.exterior.coords), facecolor=color))
        for hole in poly.interiors:
            ax.add_patch(Polygon(np.asarray(hole.coords), facecolor=cutout))


def local_slice(paths, height, origin, half):
    rows = paths.q[paths.layer(height)]
    # Select all tracks whose bounding box overlaps the local window.
    q = rows[:, :4].reshape(-1, 2, 2) - origin
    take = ((q.min(axis=1) < half + 1) & (q.max(axis=1) > -half - 1)).all(axis=1)
    return previous.beads(rows[take], origin)


def save(fig, out, name):
    for ext in ("png", "pdf"):
        fig.savefig(out / f"{name}.{ext}", dpi=160)


def cap_coverage(job, paths, out, parts):
    """Register the actual first-layer outline to the midpoint of its axle bores."""
    fig = Figure(figsize=(11.3, 6.4), facecolor=PAPER)
    fig.text(
        0.04,
        0.914,
        "Centered guards   /   O-ring coverage",
        size=20,
        color=NAVY,
        weight="bold",
    )
    fig.text(
        0.04,
        0.854,
        "The dashed axis bisects the axle pair. Blue shows the released ring. Orange shows the ring at full pull.",
        size=11,
        color=SLATE,
    )
    margins = []
    symmetry = []
    offsets = []
    for i, n in enumerate([11, 12]):
        obj = next(o for o in job["objects"] if o["stl"].startswith(str(n)))
        mesh = parts[n][2]
        xy = mesh.bounds.mean(axis=0)[:2]
        loops = [sh.Polygon(r - xy) for r in solid(mesh).slice(0.1).to_polygons()]
        holes = [p for p in loops if 11 < p.area < 15]
        assert len(holes) == 2
        centers = np.array(sorted((p.centroid.x, p.centroid.y) for p in holes))
        origin = centers.mean(axis=0)
        assert np.allclose(centers - origin, [[-6.6, 0], [6.6, 0]], atol=0.001)
        outlines = max(loops, key=lambda x: x.area)
        cad = sh.affinity.translate(outlines, -origin[0], -origin[1])
        mirror = sh.affinity.scale(cad, xfact=-1, origin=(0, 0))
        assert cad.symmetric_difference(mirror).area < 0.002
        raw = local_slice(
            paths, 0.20, np.asarray(obj["center"]), mesh.extents[:2] * 0.5
        )
        sheet = max(sh.get_parts(raw), key=lambda p: p.area)
        sheet = sh.affinity.translate(sheet, -origin[0], -origin[1])
        plate = sh.Polygon(sheet.exterior)
        mirror = sh.affinity.scale(plate, xfact=-1, origin=(0, 0))
        sym = sh.hausdorff_distance(mirror.exterior, plate.exterior)
        assert sym < 0.35, (sym, n)
        symmetry.append(round(float(sym), 4))
        lo, tip, hi, top = plate.bounds
        line = plate.intersection(sh.LineString([(-40, tip + 0.45), (40, tip + 0.45)]))
        offsets.append(round(float(line.centroid.x), 4))
        assert abs(line.centroid.x) < 0.25, offsets
        left = 0.04 + i * 0.48
        ax = fig.add_axes([left, 0.177, 0.438, 0.563], facecolor="none")
        ax.set_aspect("equal")
        ax.set_axis_off()
        extent = max(abs(lo), hi)
        ax.set(xlim=(-extent - 4, extent + 4), ylim=(tip - 1.8, top + 1.8))
        draw(ax, plate, BLACK)
        for hole in sheet.interiors:
            if sh.Polygon(hole).area > 4:
                draw(ax, sh.Polygon(hole), PAPER)
        spans = []
        for t in np.linspace(0.0, 1.0, 47):
            xy = head.ring_path(t, 1, 1)[:, :2] * ([1, 1] if n == 11 else [-1, 1])
            band = sh.LineString(xy).buffer(0.5 * head.RING_D)
            assert plate.covers(band), (n, t)
            spans.append(plate.exterior.distance(band))
            if t in (0, 1):
                ax.plot(*xy.T, color="#88ceff" if t == 0 else "#ffad50", lw=2.0)
        ax.plot([0, 0], [tip, top], color="#d5e3ec", lw=1.0, ls=(0, (4, 3)))
        ax.plot([-6.6, 6.6], [0, 0], color="#88a4b7", lw=1.0)
        ax.scatter([-6.6, 6.6], [0, 0], s=10, c=SLATE, zorder=3)
        title = "11   /   Screw side" if n == 11 else "12   /   Nut side"
        fig.text(left, 0.76, title, color=NAVY, size=13, weight="bold")
        fig.text(
            left,
            0.128,
            f"Minimum ring margin   {min(spans):.2f} mm",
            size=11.5,
            color=NAVY,
            weight="bold",
        )
        margins.append(round(float(min(spans)), 4))
    fig.text(
        0.04,
        0.05,
        "Both first-layer outlines cover the full 1 mm ring in 47 positions per side. The check excludes print shrinkage and lateral play.",
        color=SLATE,
        size=10.2,
    )
    save(fig, out, "guard-sections")
    return {
        "outer_ring_poses_per_cap": 47,
        "first_layer_outer_ring_edge_margin_mm": margins,
        "first_layer_mirror_hausdorff_mm": symmetry,
        "first_layer_center_offset_0p45_above_tip_mm": offsets,
    }


def inspect(job, d, root, parts):
    out = root / "plates"
    if not job["supports"]:
        first = prior.inspect(job, d, root)
        paths = legacy.Paths(list(base.paths(d / "plate_1.gcode")))
        job["checks"].update(cap_coverage(job, paths, out, parts))
        return first
    rows, first = direct.controls(job, d)
    paths = legacy.Paths(rows)
    checks = {}
    for obj in job["objects"]:
        n = int(obj["stl"][:2])
        x, y = obj["center"]
        mesh = parts[n][2]
        obj["bed_contacts_mm2"], obj["vertical_bores_mm"] = direct.profile_checks(
            paths, mesh, x, y
        )
        if n == 2:
            checks.update(direct.verify_thumb(paths, x, y, mesh, job["layer_mm"]))
            checks.update(check_back(paths, x, y, mesh, out))
        else:
            assert n == 5
            checks.update(direct.verify_slider(paths, x, y))
            checks.update(previous.verify_leads(paths, job, n, x, y))
            job.pop("_wires", None)
            checks.update(previous.verify_seat(paths, x, y, 12.0))
            checks.update(prior.verify_splices(paths, x, y))
    job["checks"] = checks
    return first


def trial(job, root, env, parts):
    out = root / "plates"
    with tempfile.TemporaryDirectory(dir=out, prefix=".trial-") as scratch:
        d = Path(scratch)
        base.invoke(out / job["file"], d, env)
        return inspect(job, d, root, parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=DEFAULT)
    ap.add_argument(
        "--slice-env", type=Path, help="Local Bambu Studio runtime shell setup"
    )
    args = ap.parse_args()
    root = args.root.resolve()
    out = root / "plates"
    out.mkdir(parents=True, exist_ok=True)
    parts = inventory(root)
    jobs = [previous.generate(plate, parts, out) for plate in PLATES]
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
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = list(pool.map(lambda job: trial(job, root, env, parts), jobs))
        thumb, caps = [job["checks"] for job in jobs]
        shaft, cap = np.max(caps["both_pin_shaft_cap_diameters_mm"], axis=0)
        diam = thumb["thumb_pin_clear_diameter_mm"] - shaft
        head_gap = thumb["thumb_counterbore_clear_diameter_mm"] - cap
        assert min(diam, head_gap) > 0
        total.update(
            seconds=round(sum(j["seconds"] for j in jobs), 3),
            grams=round(sum(j["grams"] for j in jobs), 4),
            thumb_pin_diametral_margin_mm=round(float(diam), 4),
            thumb_counterbore_diametral_margin_mm=round(float(head_gap), 4),
        )
        report["mode"] = "Offline trial slices"
        preview(out, jobs, first)
    for job in jobs:
        assert sha256((out / job["file"]).read_bytes()).hexdigest() == job["sha256"]
        for obj in job["objects"]:
            assert (
                sha256((root / "stl" / obj["stl"]).read_bytes()).hexdigest()
                == obj["source_sha256"]
            )
    (out / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(total)


def check_back(paths, x, y, mesh, out):
    """Probe both diamond halves and the inset frame on the bed-facing surface."""
    from ..direct import grip
    from . import trim

    center = np.array([x, y + mesh.extents[1] / 2 + grip.STOP - trim.BACK_MARK])
    halves = trim.back_badge()
    rim = trim.rear_rim()
    assert len(sh.get_parts(halves)) == 2 and not rim.intersects(halves)
    features = [*sh.get_parts(halves), rim]
    tested = 0
    margins = []
    floors = []
    samples = []
    for shape in features:
        # Stay clear of perimeter faceting while sampling the interior of each stroke.
        probe = sh.get_coordinates(shape.buffer(-0.245).segmentize(0.10))
        assert len(probe) > 16
        samples.append(sh.points(probe))
    half = np.array([17.0, 12.0])
    for h in (0.2, 0.4, 0.6, 0.8):
        # The part lies on its reverse. Bed X runs in the opposite direction to
        # the rear sketch. The mirror only affects what the plot shows.
        deposited = local_slice(paths, h, center, half)
        layer = sh.affinity.scale(deposited, xfact=-1.0, origin=(0, 0))
        for i, probes in enumerate(samples):
            recess = 0.6 if i < 2 else 0.4
            if h > recess + 0.201:
                continue
            dist = sh.distance(probes, layer)
            if h <= recess + 0.001:
                assert min(dist) > 0.035, (h, i, "stroke", min(dist))
                margins.append(float(min(dist)))
                tested += len(dist)
            else:
                assert max(dist) < 0.16, (h, i, "roof", max(dist))
                floors.append(float(max(dist)))
        if h == 0.2:
            window = sh.box(-10, -8, 10, 9)
            slots = [
                part
                for part in sh.get_parts(window - layer)
                if any(part.intersects(f.buffer(-0.245)) for f in features)
            ]
            assert len(slots) == 3, len(slots)
            islands = sorted(
                r.area
                for r in sh.get_parts(layer)
                if window.covers(r) and r.area > 1.0e-3
            )
            assert len(islands) == 1 and islands[0] > 15, islands
            print_shape = sh.union_all(slots)
    badge_figure(out, halves, rim, print_shape)
    return {
        "back_diamond_distinct_halves": 2,
        "back_recess_samples": tested,
        "back_recess_inner_stroke_margin_mm": round(min(margins), 4),
        "back_recess_floor_max_gap_mm": round(max(floors), 4),
        "back_recess_first_layer_islands_mm2": np.round(islands, 3).tolist(),
        "back_diamond_depth_mm": 0.60,
        "back_triangle_depth_mm": 0.40,
    }


def badge_figure(out, halves, rim, print_shape):
    fig = Figure(figsize=(11.3, 5.65), facecolor=PAPER)
    fig.text(
        0.04, 0.904, "Thumb rest   /   Reverse face", size=20, color=NAVY, weight="bold"
    )
    fig.text(
        0.04,
        0.837,
        "The black part prints face down. The light areas show the open channels at the bed.",
        size=11,
        color=SLATE,
    )
    for i, (data, title) in enumerate(
        [(halves | rim, "CAD recesses"), (print_shape, "A1 first layer")]
    ):
        left = 0.04 + 0.48 * i
        fig.text(left, 0.749, title, color=NAVY, size=13, weight="bold")
        ax = fig.add_axes((left, 0.205, 0.438, 0.49), facecolor="#263444")
        ax.set_aspect("equal")
        ax.set(xlim=(-14.5, 14.5), ylim=(-6.1, 10.3))
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_visible(False)
        for p in sorted(
            sh.get_parts(data), key=lambda a: sh.Polygon(a.exterior).area, reverse=True
        ):
            draw(ax, p, PAPER, "#263444")
    fig.text(
        0.04,
        0.106,
        "Two separate diamond recesses, 0.60 mm deep    /    Triangular outline, 0.40 mm deep",
        color=NAVY,
        size=11.25,
        weight="bold",
    )
    fig.text(
        0.04,
        0.048,
        "The plate uses black PETG. White paint is optional. Inspect the narrow grooves and their bridges after printing.",
        color=SLATE,
        size=10.25,
    )
    save(fig, out, "badge")


def preview(out, jobs, first):
    """Show only the two replacement projects. The unchanged jobs retain F numbers."""
    from matplotlib.collections import LineCollection

    fig = Figure(figsize=(11.3, 6.25), facecolor=PAPER)
    fig.text(
        0.04,
        0.913,
        "Study 07   /   Two replacement plates",
        color=NAVY,
        size=19,
        weight="bold",
    )
    fig.text(
        0.04,
        0.858,
        "Black PETG   /   Orange marks supports and tan marks the brim. Both drawings show actual first-layer paths.",
        size=10.5,
        color=SLATE,
    )
    for i, (job, paths) in enumerate(zip(jobs, first, strict=True)):
        left = 0.04 + 0.48 * i
        title = (
            "G02    Thumb rest and trigger"
            if not i
            else "G06    Two guards and two pins"
        )
        fig.text(left, 0.775, title, color=NAVY, size=13, weight="bold")
        fig.text(
            left,
            0.727,
            f"{round(job['seconds'] / 60)} min    /    {job['grams']:.2f} g    /    {job['layer_mm']:.2f} mm layers",
            size=10.6,
            color=SLATE,
        )
        ax = fig.add_axes([left, 0.114, 0.43, 0.56])
        ax.set_aspect("equal")
        ax.set_axis_off()
        lines = np.asarray([[a, b] for _, _, a, b in paths])
        lo = lines.min(axis=(0, 1)) - 2
        hi = lines.max(axis=(0, 1)) + 2
        ax.set(xlim=(lo[0], hi[0]), ylim=(lo[1], hi[1]))
        dots = (
            min(
                ax.get_position().width * fig.get_figwidth() / (hi[0] - lo[0]),
                ax.get_position().height * fig.get_figheight() / (hi[1] - lo[1]),
            )
            * 72
        )
        colors = [
            "#d6742c"
            if k.startswith("Support")
            else "#c49f5b"
            if k == "Brim"
            else BLACK
            for k, *_ in paths
        ]
        ax.add_collection(
            LineCollection(
                lines,
                colors=colors,
                linewidths=[w * dots for _, w, *_ in paths],
                capstyle="round",
            )
        )
    fig.text(
        0.04,
        0.049,
        "Keep F01, F03, F04, F05 and F07 for the rest of the assembly. Unprinted souvenir only.",
        size=10.1,
        color=SLATE,
    )
    fig.savefig(out / "first-layers.png", dpi=155)


if __name__ == "__main__":
    main()
