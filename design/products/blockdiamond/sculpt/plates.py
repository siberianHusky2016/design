"""Build and offline-slice the six single-color B4 Study 06 body projects.

Use --slice-env /path/to/bambu-env.sh for the optional A1 trials.
The separate F07 project supplies the free spiral.
"""

import argparse
import itertools
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import shapely as sh
import trimesh as tm

from design.components.hardware import wire
from design.components.printing.profiles import a1_petg

from .. import plates as base
from ..direct import plates as direct
from ..extend import plates as prior
from ..rings import head
from ..rings import plates as legacy
from ..rings.plate_figure import plot
from . import cam, cover, trim

DEFAULT = base.DEFAULT / "sculpt"
PLATES = (
    *(replace(p, name="F" + p.name[1:]) for p in prior.PLATES[:4]),
    replace(prior.PLATES[4], name="F05-bushings", rows=((8,) * 4, (9,) * 4, (10,) * 4)),
    # Matching black pins hide the two ends against the dark thumb and rear guide recess.
    replace(
        prior.PLATES[5], name="F06-caps", rows=((4, 4), (11, 12)), brim=3, slow=True
    ),
)


def generate(plate, parts, out):
    # Reuse the pocket support blockers on the grip. Each other plate,
    # including the new blue guide, uses one unmodified PETG slot.
    writer = direct.generate if plate.support else base.generate
    return writer(plate, parts, out)


def beads(rows, origin):
    lines = sh.linestrings(rows[:, :4].reshape(-1, 2, 2) - origin)
    return sh.union_all(sh.buffer(lines, rows[:, 4] / 2))


def check_name(paths, x, y, mesh, job):
    """The reverse of the handle prints down. Read the first layer in rear view."""
    center = np.array([x, y + mesh.extents[1] / 2 + trim.grip.STOP - trim.BACK_MARK])
    shape = trim.back_badge()
    # The -90 degree print rotation maps +Z toward negative bed X.
    low, high = np.array(shape.bounds).reshape((2, 2))
    window = sh.box(*(low - 0.8), *(high + 0.8))
    points = (
        sh.get_coordinates(shape.buffer(-0.23).segmentize(0.125)) * [-1.0, 1.0] + center
    )
    assert len(points) > 15
    widths = []
    for h in (0.2, 0.4, 0.6):
        rows = paths.q[paths.layer(h)]
        rows = rows[
            (np.abs(rows[:, 0] - center[0]) < 18.0)
            & (np.abs(rows[:, 1] - center[1]) < 11.0)
        ]
        layer = sh.affinity.scale(beads(rows, center), xfact=-1.0, origin=(0.0, 0.0))
        widths.append(sh.distance(sh.points((points - center) * [-1, 1]), layer).min())
        if h == 0.2:
            # Restrict the illustration to channels connected to a stroke.
            # Small spaces between adjacent beads are not paint recesses.
            ink = [
                poly
                for poly in sh.get_parts(window - layer)
                if poly.intersects(shape.buffer(-0.23))
            ]
            assert len(ink) == len(sh.get_parts(shape))
            job["_back"] = sh.union_all(ink)
            islands = [r.area for r in sh.get_parts(layer) if window.contains(r)]
    assert min(widths) > 0.04 and not islands, (widths, islands)
    roof = paths.q[paths.layer(0.8)]
    floor = beads(roof[np.abs(roof[:, 0] - center[0]) < 18.0], center)
    upper = sh.distance(sh.points(points - center), floor)
    assert float(upper.max()) < 0.15, upper.max()
    return {
        "back_recess_samples": 3 * len(points),
        "back_recess_inner_stroke_margin_mm": round(float(min(widths)), 4),
        "back_recess_floor_max_gap_mm": round(float(upper.max()), 4),
        "back_recess_first_layer_islands_mm2": np.round(islands, 3).tolist(),
    }


def check_diamond(paths, x, y, job):
    """Measure the logo from deposited contours at the face of the fixed guide."""
    shape = trim.badge()
    mid = trim.BADGE - cam.ENTRY
    u = np.arange(-5.99, 6.0, 0.02)
    # In print coordinates +Y points left when looking at the front face.
    rays = sh.linestrings(
        np.stack([np.c_[u * 0 + 4.0, -u], np.c_[u * 0 + 14.0, -u]], axis=1)
    )
    levels = np.unique(paths.z)
    levels = levels[(levels > mid - 3.95) & (levels < mid + 4.05)]
    assert np.allclose(np.diff(levels), 0.2)
    samples = []
    for h in levels:
        rows = paths.q[paths.layer(h)]
        rows = rows[np.maximum(rows[:, 0], rows[:, 2]) >= x + 4.0]
        shell = beads(rows, [x, y])
        samples.append(sh.bounds(sh.intersection(shell, rays))[:, 2])
    surface = np.array(samples)
    # Flip the height axis so that the head is above the trigger in the plot.
    upright = mid + 0.1 - levels
    pattern = sh.contains_xy(shape.buffer(-0.23), u[None, :], upright[:, None])
    void = surface < trim.FLOOR + 0.25
    assert np.any(pattern) and void[pattern].all(), surface[pattern]
    assert np.abs(surface[pattern] - trim.FLOOR).max() < 0.10
    from scipy.ndimage import label

    ids, n = label(void)
    connected = np.unique(ids[pattern])
    assert 0 not in connected and n >= len(connected) == len(sh.get_parts(shape))
    mask = np.isin(ids, connected)
    job["_front"] = (
        mask[::-1],
        [u.min() - 0.01, u.max() + 0.01, upright.min() - 0.1, upright.max() + 0.1],
    )
    return {
        "guide_diamond_samples": int(pattern.sum()),
        "guide_diamond_distinct_pieces": len(connected),
        "guide_diamond_floor_error_mm": round(
            float(np.max(np.abs(surface[pattern] - trim.FLOOR))), 4
        ),
    }


def badge_figure(out, jobs):
    """Compare the CAD and the slices at the same scale in each row."""
    from matplotlib.colors import ListedColormap
    from matplotlib.figure import Figure
    from matplotlib.patches import Polygon

    fig = Figure(figsize=(11.7, 7.5), facecolor="#F8F9F6")
    navy, gray, cream = "#172C43", "#486071", "#f5f8fa"
    fig.text(
        0.04,
        0.923,
        "BlockDiamond    /    Mark placement",
        size=20,
        color=navy,
        weight="bold",
    )
    fig.text(
        0.04,
        0.87,
        "White shows recessed areas for optional paint. Compare the design with the 0.20 mm A1 layer paths.",
        size=11,
        color=gray,
    )
    front = next(j.pop("_front") for j in jobs if "_front" in j)
    back = next(j.pop("_back") for j in jobs if "_back" in j)
    for row, (cad, slice_, bg, title) in enumerate(
        [
            (trim.badge(), front, "#1555B4", "03    Guide front"),
            (trim.back_badge(), back, "#252932", "02    Thumb loop reverse"),
        ]
    ):
        bottom = 0.494 - row * 0.366
        w = max(abs(x) for x in cad.bounds) + 0.9
        aspect = 2.0
        for i, shape in enumerate([cad, slice_]):
            left = 0.04 + 0.474 * i
            fig.text(
                left,
                bottom + 0.302,
                title + ("    /    CAD" if not i else "    /    A1"),
                color=navy,
                size=11,
                weight="bold",
            )
            ax = fig.add_axes([left, bottom, 0.44, 0.28], facecolor=bg)
            ax.set_aspect("equal")
            ax.set(xlim=(-w * aspect, w * aspect), ylim=(-w, w))
            ax.set_xticks([])
            ax.set_yticks([])
            for spine in ax.spines.values():
                spine.set_visible(False)
            if isinstance(shape, tuple):
                mask, extent = shape
                ax.imshow(
                    mask,
                    origin="lower",
                    extent=extent,
                    interpolation="nearest",
                    cmap=ListedColormap([bg, cream]),
                )
            else:
                for poly in sh.get_parts(shape):
                    if not isinstance(poly, sh.Polygon):
                        continue
                    ax.add_patch(Polygon(np.array(poly.exterior.coords), fc=cream))
                    for hole in poly.interiors:
                        ax.add_patch(Polygon(np.array(hole.coords), fc=bg))
    fig.text(
        0.04,
        0.064,
        "The guide view follows the outer bead on each layer. The reverse view shows first-layer channels connected to the B4 strokes.",
        size=10,
        color=gray,
    )
    for ext in ("png", "pdf"):
        fig.savefig(out / f"badge.{ext}", dpi=155)


def verify_seat(paths, x, y, z):
    """Probe the seat opening and three circles on the actual bonded face."""
    mask = paths.model & (paths.z > z + 0.01)
    bore = 2 * paths.radius(x, y, mask)
    assert bore > cover.OD, bore
    levels = np.unique(paths.z)
    floor = levels[abs(levels - z).argmin()]
    rows = paths.q[paths.layer(floor)]
    angles = np.radians(np.arange(0, 360, 5))
    # Stay within the flat and the roof of the free spiral section.
    radii = np.linspace(max(cover.ROOF, cover.ID / 2) + 0.3, cover.BED_FLAT - 0.2, 3)
    points = (radii[:, None, None] * np.c_[np.cos(angles), np.sin(angles)]).reshape(
        -1, 2
    ) + [x, y]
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


def cap_coverage(job, paths, out):
    """Check both shield silhouettes against the projected 1 mm ring."""
    from matplotlib.figure import Figure
    from matplotlib.patches import Polygon

    fig = Figure(figsize=(11.4, 5.75), facecolor="#F8F9F6")
    navy, gray = "#172C43", "#486071"
    fig.text(
        0.04,
        0.905,
        "Triangular guards    /    Outer O-ring coverage",
        color=navy,
        size=19,
        weight="bold",
    )
    fig.text(
        0.04,
        0.84,
        "Black shows the first layer. Blue shows the ring at rest. Orange shows the ring at full pull.",
        color=gray,
        size=11,
    )
    layers = paths.q[paths.layer(0.2)]
    margins = []
    caps = [o for o in job["objects"] if int(o["stl"][:2]) in (11, 12)]
    assert len(caps) == 2
    for i, obj in enumerate(caps):
        n = int(obj["stl"][:2])
        part = next(v for k, v in cam.designs().items() if int(k[:2]) == n)
        bb = np.array(part.solid.rotate(part.bed).bounding_box()).reshape(2, 3)[:, :2]
        origin = obj["center"] - bb.mean(0)
        lo, hi = bb + origin
        area = layers[
            ((layers[:, :2] > lo - 1.0) & (layers[:, :2] < hi + 1.0)).all(axis=1)
        ]
        envelope = beads(area, origin)
        sheet = max(sh.get_parts(envelope), key=lambda p: p.area)
        # Ignore the two screw bores, which have their own fit tests.
        plate = sh.Polygon(sheet.exterior)
        left = 0.04 + i * 0.48
        ax = fig.add_axes((left, 0.185, 0.43, 0.565), facecolor="none")
        ax.set_aspect("equal")
        ax.set(xlim=(-14, 14), ylim=(-21, 7))
        ax.set_axis_off()
        ax.add_patch(Polygon(np.asarray(plate.exterior.coords), facecolor="#283643"))
        for hole in sheet.interiors:
            if sh.Polygon(hole).area > 3:
                ax.add_patch(Polygon(np.asarray(hole.coords), facecolor="#f8f9f6"))
        spans = []
        for j, t in enumerate(np.linspace(0.0, 1.0, 47)):
            xy = head.ring_path(t, 1, 1)[:, :2] * (
                [1.0, 1.0] if n == 11 else [-1.0, 1.0]
            )
            band = sh.LineString(xy).buffer(head.RING_D / 2)
            assert plate.covers(band), (n, t, "ring outside the sliced guard")
            spans.append(band.distance(plate.exterior))
            if j % 2 == 0:
                edge = "#74b3ec" if j == 0 else "#ffb456" if j == 46 else "#647484"
                ax.plot(
                    *xy.T,
                    color=edge,
                    lw=1.5 if j in [0, 46] else 0.5,
                    zorder=5 if j in [0, 46] else 3,
                )
        title = "11    Screw side" if n == 11 else "12    Nut side"
        fig.text(left, 0.768, title, size=12.5, color=navy, weight="bold")
        fig.text(
            left,
            0.142,
            f"Minimum edge margin    {min(spans):.2f} mm",
            size=11,
            color=navy,
            weight="bold",
        )
        margins.append(round(float(min(spans)), 4))
    fig.text(
        0.04,
        0.055,
        "Margins include the 0.5 mm ring radius in 47 positions per side. A physical test must check the fit and lateral play.",
        size=10,
        color=gray,
    )
    for ext in ("png", "pdf"):
        fig.savefig(out / f"guard-sections.{ext}", dpi=155)
    return {
        "outer_ring_poses_per_cap": 47,
        "first_layer_outer_ring_edge_margin_mm": margins,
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
                # Preserve any bend at the entrance, not just the last tangent.
                segment = direct.resample(path[max(k - 24, 0) : k + 1], step)
                segment = segment[segment[:, 1] < -cam.ENTRY + 1.4]
                approach.extend(segment)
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


def inspect(job, d, root):
    numbers = {int(o["stl"][:2]) for o in job["objects"]}
    if numbers.isdisjoint({2, 3, 5}):
        first = prior.inspect(job, d, root)
        if numbers == {4, 11, 12}:
            paths = legacy.Paths(list(base.paths(d / "plate_1.gcode")))
            job["checks"].update(cap_coverage(job, paths, root / "plates"))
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
            checks.update(check_name(paths, x, y, mesh, job))
        if n in (3, 5):
            checks.update(direct.verify_slider(paths, x, y))
            checks.update(verify_leads(paths, job, n, x, y))
        if n == 3:
            checks.update(prior.verify_guide(paths, x, y))
            checks.update(check_diamond(paths, x, y, job))
            checks.update(verify_seat(paths, x, y, cam.TOP - cam.ENTRY))
        if n == 5:
            checks.update(verify_seat(paths, x, y, cam.BASE - cam.BAR))
            checks.update(prior.verify_splices(paths, x, y))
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
        prior.wire_figure(out, jobs)
        badge_figure(out, jobs)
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
