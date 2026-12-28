"""Create the single-color A1 projects for the O-ring B4 from the checked parts list.

Run python -m design.products.blockdiamond.rings.plates --slice-env /path/to/bambu-env.sh.
The setup file defines BS, the local Bambu Studio executable. No printer is used.
The unchanged spring sleeve has its own A1 project. Print that part once.
"""

import argparse
import itertools
import json
import math
import re
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import manifold3d as md
import numpy as np
import shapely as sh
import trimesh as tm

from design.components.hardware import screw, wire
from design.components.printing.profiles import a1_petg

from .. import plates as base
from ..model import BORE, COLORS, HALF
from ..plates import Plate
from . import cam, head

DEFAULT = base.DEFAULT / "rings"
PLATES = (
    Plate("R01-frame", "white", ((1,),), brim=6, slow=True),
    Plate("R02-grip", "black", ((2, 5),), brim=4, support=True),
    Plate("R03-shoulder", "blue", ((3,),), brim=3, slow=True),
    Plate("R04-lobes", "blue", ((6, 6), (7, 7)), layer=0.1),
    Plate(
        "R05-bushings",
        "white",
        ((4,), (8,) * 4, (9,) * 4, (10,) * 4),
        layer=0.1,
        brim=3,
        slow=True,
    ),
    Plate("R06-caps", "black", ((11, 12),), layer=0.1),
)


def inventory(root, plates=PLATES):
    source = json.loads((root / "parts.json").read_text())
    parts = {}
    for name, desc in source.items():
        number, qty = map(int, re.fullmatch(r"(\d+)_\w+_x(\d+)\.stl", name).groups())
        assert number not in parts and qty == desc["qty"]
        path = root / "stl" / name
        mesh = tm.load_mesh(path)
        assert (
            mesh.is_volume
            and mesh.is_watertight
            and mesh.body_count == 1
            and mesh.is_winding_consistent
        ), name
        assert desc["faces"] == len(mesh.faces) and np.allclose(
            desc["size_mm"], mesh.extents, atol=0.001
        )
        assert abs(desc["solid_mm3"] - mesh.volume) < 0.003
        parts[number] = (path, desc, mesh)
    counts = Counter(n for plate in plates for row in plate.rows for n in row)
    assert counts == Counter({n: d["qty"] for n, (_, d, _) in parts.items()}), (
        counts,
        source,
    )
    return parts


def open_profiles(m, solid):
    """Return model projection holes. Only uninterrupted through-bores appear here."""
    assert solid.status() == md.Error.NoError
    regions = solid.project().simplify(0.005).to_polygons()
    for pts in regions:
        hole = sh.Polygon(pts)
        if sh.is_ccw(hole.exterior) or hole.area < 0.4:
            continue
        p = sh.maximum_inscribed_circle(hole, tolerance=0.002)
        cx, cy = p.coords[0]
        yield (
            cx - m.bounds.mean(axis=0)[0],
            cy - m.bounds.mean(axis=0)[1],
            p.length,
            hole,
        )


class Paths:
    """Projected beads include the full nominal line width. They omit sag and shrinkage."""

    def __init__(self, rows):
        self.q = np.asarray([[*a, *b, w, z] for z, _, w, a, b, _ in rows])
        self.model = np.asarray(
            [k != "Brim" and not k.startswith("Support") for _, k, *_ in rows]
        )
        self.support = np.asarray([k.startswith("Support") for _, k, *_ in rows])
        self.bridge = np.asarray([k == "Bridge" for _, k, *_ in rows])
        self.z = self.q[:, 5]
        self.lines = sh.linestrings(self.q[:, :4].reshape(-1, 2, 2))

    def clearance(self, gauge, mask=None):
        if mask is None:
            mask = self.model
        if not np.any(mask):
            return None
        return float(
            (sh.distance(self.lines[mask], gauge) - self.q[mask, 4] * 0.5).min()
        )

    def layer(self, z):
        return self.model & np.isclose(self.z, z)

    def distances(self, x, y):
        # Signed distance of the projected bead, including its extrusion width.
        start = self.q[:, :2] - [x, y]
        delta = self.q[:, 2:4] - self.q[:, :2]
        t = -np.sum(start * delta, axis=1) / np.maximum(1e-10, np.sum(delta**2, axis=1))
        return (
            np.linalg.norm(start + np.clip(t, 0, 1)[:, None] * delta, axis=1)
            - self.q[:, 4] / 2
        )

    def radius(self, x, y, mask=None):
        return self.distances(x, y)[self.model if mask is None else mask].min()

    def radial_envelope(self, x, y, zone, max_r):
        q = self.q[self.model & zone]
        a = q[:, :2] - [x, y]
        dist = np.linalg.norm(a, axis=1)
        near = dist < max_r
        levels = q[near, 5]
        outer = dist[near] + q[near, 4] * 0.5
        return {float(k): float(outer[levels == k].max()) for k in np.unique(levels)}


def section(job, p, key, region, x, y, R, z):
    if key in job.get("_section", {}):
        return
    rows = p.q[p.model & region]
    radius = np.linalg.norm(rows[:, :2] - [x, y], axis=1)
    near = radius < 4.0
    heights = np.unique(rows[near, 5])
    outer = []
    inner = []
    for h in heights:
        keep = near & (rows[:, 5] == h)
        outer.append(float((radius[keep] + rows[keep, 4] / 2).max()))
        inner.append(
            float(max(0.0, (radius[keep] - rows[keep, 4] / 2).min()))
            if key != "06"
            else 0.0
        )
    job.setdefault("_section", {})[key] = (heights, outer, inner, R, z)


def studs(job, p):
    """Find the stud shoulders in the deposited lines at four independent locations."""
    stem = []
    lip = []
    for obj in job["objects"]:
        n = int(obj["stl"][:2])
        if n not in (6, 7):
            continue
        cx, cy = obj["center"]
        # The highest layer is the circular retaining lip. Pair its center
        # with the printed coordinates, allowing for mirrored lobe outlines.
        offset = np.asarray(head.lobe().bounding_box()).reshape(2, 3).mean(axis=0)[:2]
        x, y = head.stud(0) - offset
        radii = p.radial_envelope(
            cx + (x if n == 6 else -x), cy + y, p.z > head.THICK + 0.001, 3.0
        )
        if n == 6:
            section(
                job,
                p,
                "06",
                p.z > head.THICK + 0.001,
                cx + x,
                cy + y,
                (head.STUD_D + head.RING_D) / 2,
                head.THICK + head.SEAT,
            )
        neck = [
            2 * r for h, r in radii.items() if head.THICK + 0.36 < h < head.THICK + 1.81
        ]
        rim = [2 * r for h, r in radii.items() if h > head.THICK + head.STUD_H - 0.16]
        assert len(neck) >= 12 and rim and min(rim) - max(neck) > 0.72, (n, radii)
        assert min(neck) > head.STUD_D - 0.15 and max(neck) < head.STUD_D + 0.15
        assert abs(max(radii) - obj["height_mm"]) < 0.011
        stem.extend(neck)
        lip.extend(rim)
    return {
        "minimum_stud_diameter_mm": round(min(stem), 3),
        "minimum_lip_diameter_mm": round(min(lip), 3),
        "minimum_lip_overhang_mm": round((min(lip) - max(stem)) / 2, 3),
    }


def groove_seats(job, p):
    """Sample the midpoint of each thin annular wall at 72 angles per groove layer."""
    radius = (head.GROOVE_D + BORE) / 4
    theta = np.deg2rad(np.arange(0, 360, 5))
    probes = radius * np.column_stack([np.cos(theta), np.sin(theta)])
    widths = []
    diameters = []
    layers = 0
    worse = []
    for obj in job["objects"]:
        n = int(obj["stl"][:2])
        if n not in (8, 10):
            continue
        x, y = obj["center"]
        z0 = head.GROOVES[-1] - head.BRIDGE if n == 8 else head.CAP - head.GROOVES[1]
        section(
            job, p, f"{n:02d}", p.model, x, y, (head.GROOVE_D + head.RING_D) / 2, z0
        )
        # Keep only complete 0.1 mm layers inside the flat part of the groove.
        local = p.model & (abs(p.q[:, 0] - x) < 4) & (abs(p.q[:, 1] - y) < 4)
        local &= abs(p.z - job["layer_mm"] / 2 - z0) < 0.3001
        zs = np.unique(p.z[local])
        assert len(zs) >= 5
        for h in zs:
            q = p.q[local & (p.z == h)]
            points = probes + [x, y]
            off = points[:, None, :] - q[None, :, :2]
            vector = q[:, 2:4] - q[:, :2]
            u = np.sum(off * vector, axis=2) / np.maximum(
                1.0e-12, np.sum(vector**2, axis=1)
            )
            d = (
                np.linalg.norm(off - u.clip(0, 1)[:, :, None] * vector, axis=2)
                - q[None, :, 4] / 2
            )
            worse.append(float(d.min(axis=1).max()))
            widths.extend(q[:, 4])
            diameters.append(
                (np.linalg.norm(q[:, :2] - [x, y], axis=1) + q[:, 4] / 2).max() * 2
            )
            layers += 1
    assert max(worse) < 0, (job["file"], max(worse))
    assert (
        min(diameters) > head.GROOVE_D - 0.15 and max(diameters) < head.GROOVE_D + 0.15
    )
    return {
        "groove_min_diameter_mm": round(float(min(diameters)), 3),
        "groove_max_diameter_mm": round(float(max(diameters)), 3),
        "groove_layer_count_all_bushings": layers,
        "groove_samples": layers * len(probes),
        "groove_line_width_mm": [
            round(float(min(widths)), 3),
            round(float(max(widths)), 3),
        ],
    }


def horizontal_clearance(p, x, z, layer, direction=0):
    # Horizontal cylinders are checked in a side projection. Include the whole
    # layer thickness and half the extrusion width, even for bridge paths.
    a = p.q[:, direction]
    b = p.q[:, direction + 2]
    du = np.maximum(
        np.maximum(np.minimum(a, b) - x, x - np.maximum(a, b)) - p.q[:, 4] / 2, 0.0
    )
    dz = np.maximum(np.maximum(z - p.z, p.z - layer - z), 0.0)
    return float(2 * np.hypot(du, dz).min())


def sliding_parts(job, paths, n, x, y, checks):
    # Rounding the corners matters. The CAD gauge models the actual stem.
    spindle = sh.affinity.translate(cam.rail_profile(), xoff=x, yoff=y)
    distance = paths.clearance(spindle)
    clean = paths.clearance(spindle, ~paths.model)
    assert distance > 0.1 and (clean is None or clean > 0.04), (n, distance, clean)
    checks["rail_margin_mm"] = round(distance, 4)
    checks["rail_to_brim_or_support_mm"] = (
        round(clean, 4) if clean is not None else None
    )
    channels = [paths.radius(x + s * cam.LANE, y) for s in (-1, 1)]
    assert min(channels) * 2 > wire.WIRE
    checks["stem_wire_bore_mm"] = round(float(2 * min(channels)), 4)
    top = next(o["height_mm"] for o in job["objects"] if int(o["stl"][:2]) == n)
    # Mouth of the spring socket is on the final 1.50 mm of both parts.
    seat_d = 2 * paths.radius(x, y, paths.model & (paths.z > top - 1.39))
    checks["spring_seat_bore_mm"] = round(float(seat_d), 4)
    assert seat_d > cam.spring.OD
    # The 03 collector prints head end down, so +Z becomes +Y on the bed.
    # The 05 trigger prints thumb end down and instead maps +Z to -Y.
    if n == 3:
        path = cam.loop()[0][28:82, ::2]
        gauge = sh.LineString(path + [x, y])
        depth = 1.0
        margin = (
            paths.clearance(gauge, paths.model & (paths.z <= depth)) - wire.WIRE / 2
        )
    else:
        # At the pocket mouth the round tube projects a chord, not its full
        # diameter. Round the chord out to 2.13 mm for the clearance probe.
        gauge = sh.box(x - 1.30, y - 5.35 - 1.065, x + 1.30, y - 5.35 + 1.065)
        depth = 0.60
        margin = paths.clearance(gauge, paths.model & (paths.z <= depth))
    assert margin > 0.20, (n, margin)
    assert paths.clearance(gauge, ~paths.model) > 0
    over = paths.bridge & paths.layer(depth + 0.20)
    spans = int(np.count_nonzero(sh.intersects(paths.lines[over], gauge.buffer(0.25))))
    assert spans > 0, (n, spans)
    checks.update(
        loop_seat_bead_margin_mm=round(margin, 4),
        loop_seat_depth_mm=depth,
        loop_seat_roof_bridge_segments=spans,
    )
    if n == 5:
        # Single-color deboss on the vertical face. Probe each character.
        d = [
            paths.radius(x + 8.60, y + dx, paths.model & (abs(paths.z - z) < 0.18))
            for dx, z in [(-3.47, 6.0), (-1.1, 7.0), (3.42, 6.0)]
        ]
        assert min(d) > 0.25, d
        checks["toy_minimum_stroke_clearance_mm"] = round(float(min(d)), 4)


def verify_paths(job, rows, root):
    p = Paths(rows)
    checks = {}
    openings = []
    for o in job["objects"]:
        x, y = o["center"]
        n = int(o["stl"][:2])
        src = root / "stl" / o["stl"]
        m = tm.load_mesh(src)
        solid = md.Manifold(md.Mesh(m.vertices.astype("f4"), m.faces.astype("u4")))
        for u, v, radius, _shape in open_profiles(m, solid):
            diameter = 2 * radius
            if diameter > 20:
                continue
            d = p.distances(x + u, y + v)
            model = 2 * d[p.model].min()
            # Tree supports below an overhanging cable port are expected.
            # Reject supports that reach into a through bore at its own height.
            bore = p.model & (d < radius + 0.18)
            obstructed = (d < radius - 0.2) & ~p.model
            if np.any(bore) and np.any(obstructed):
                assert (
                    p.z[obstructed].max() < p.z[bore].min() - job["layer_mm"] + 0.0001
                ), (o["object"], "support in opening", diameter)
            openings.append([n, diameter, model])
        o["bed_contacts_mm2"] = round(solid.slice(0.1).area(), 3)
        if n in (3, 5):
            sliding_parts(job, p, n, x, y, checks)
        if n == 1:
            through = [
                horizontal_clearance(p, x + sign * HALF, 4.8, job["layer_mm"])
                for sign in [-1, 1]
            ]
            assert min(through) > screw.THREAD, (o["object"], through)
            checks["axle_screw_bore_mm"] = round(min(through), 4)
            passage = horizontal_clearance(
                p, y, cam.DOWEL + 4.8, job["layer_mm"], direction=1
            )
            assert passage > 2.48, passage
            checks["rail_pin_opening_mm"] = round(passage, 4)
            axis = []
            for level in (20, 50, 80, 100, 119):
                q = p.q[p.layer(level)]
                dims = np.max(q[:, :2] + q[:, 4:5] / 2, axis=0) - np.min(
                    q[:, :2] - q[:, 4:5] / 2, axis=0
                )
                assert np.allclose(dims, [5.0, 6.2], atol=0.08), dims
                axis.append(dims)
            checks["rail_width_depth_max_mm"] = np.max(axis, axis=0).round(4).tolist()
        if n == 4:
            shaft = p.radial_envelope(x, y, p.z > 1.26, 2.1)
            assert min(shaft.values()) * 2 > 2.35 and max(shaft.values()) * 2 < 2.55
            checks["dowel_max_diameter_mm"] = round(2 * max(shaft.values()), 4)
        if n == 2:
            support_segments = int(
                np.sum(p.support & (p.q[:, 0] < x + m.extents[0] / 2 + 2))
            )
            assert not support_segments
            checks["thumb_support_segments"] = support_segments
            mark_y = y - cam.STOP - 19 - np.mean(cam.thumb().bounding_box()[1::3])
            for u, v in (
                (-2.18, -1.7),
                (0.55, 2.25),
                (1.68, 1),
                (0.75, 0),
                (0.55, -2.25),
            ):
                assert p.radius(x + u, mark_y + v, p.layer(11.0)) < 0.1
                assert p.radius(x + u, mark_y + v, p.model & (p.z > 11.01)) > 0.28
            checks["size_mark_recess_mm"] = 0.6
    for label, num, lo, hi, threshold in [
        ("screw", [8, 9, 10, 11, 12], 3.8, 4.3, screw.THREAD),
        ("thumb_pin", [2], 2.55, 3.05, 2.20),
        ("wire", [3, 4, 5, 6, 7], 0.95, 1.8, wire.WIRE),
        ("axle", [6, 7], 6.25, 6.75, 6.0),
    ]:
        hits = [b for n, a, b in openings if n in num and lo < a < hi]
        if hits:
            checks[label + "_count"] = len(hits)
            checks[label + "_clear_diameter_mm"] = round(float(min(hits)), 4)
            assert min(hits) > threshold, (job["file"], label, hits)
    ids = {int(o["stl"][:2]) for o in job["objects"]}
    if 3 in ids:
        assert checks["wire_count"] == 10
    if 5 in ids:
        assert checks["wire_count"] == 2
        assert (
            checks["thumb_pin_count"] == 1
            and checks["thumb_pin_clear_diameter_mm"] > 2.48
        )
    if 11 in ids:
        assert checks["screw_count"] == 4
    if 8 in ids:
        assert checks["screw_count"] >= 12
        checks.update(groove_seats(job, p))
    if 6 in ids:
        assert checks["wire_count"] == 8 and checks["axle_count"] == 8
        checks.update(studs(job, p))
    job["checks"] = checks


def inspect(job, d, root):
    result = json.loads((d / "result.json").read_text())
    assert result["return_code"] == 0 and result["error_string"] == "Success."
    [data] = result["sliced_plates"]
    cfg = json.loads((d / "effective.json").read_text())
    assert cfg["printer_model"] == "Bambu Lab A1" and cfg["nozzle_diameter"] == ["0.4"]
    assert (
        cfg["filament_type"][0] == "PETG"
        and cfg["filament_colour"][0] == COLORS[job["color"]]
    )
    assert (
        cfg["curr_bed_type"] == "Textured PEI Plate"
        and cfg["print_sequence"] == "by layer"
    )
    assert (
        float(cfg["layer_height"]) == job["layer_mm"]
        and float(cfg["brim_width"]) == job["brim_mm"]
    )
    assert (cfg["enable_support"] == "1") == job["supports"]
    [filament] = data["filaments"]
    assert filament["id"] == 1 and data["filament_change_times"] == 0
    assert not data["warning_message"], (job["file"], data["warning_message"])
    for want, got in zip(job["objects"], data["objects"], strict=True):
        assert want["object"] == got["name"] and want["faces"] == got["triangle_count"]
    gcode = d / "plate_1.gcode"
    with gcode.open() as stream:
        header = "".join(itertools.islice(stream, 15))
    heights = re.search(r"; (?:object max height|max_z_height): ([0-9.,]+)", header)[
        1
    ].split(",")
    for obj, h in zip(job["objects"], heights, strict=True):
        obj["toolpath_height_mm"] = float(h)
        assert abs(obj["height_mm"] - float(h)) <= 0.011, (job["file"], obj)
    rows = list(base.paths(gcode))
    mass = Counter()
    first = []
    for z, k, w, a, b, e in rows:
        mass[k] += e * math.pi * (1.75 / 2) ** 2 * 1.25 / 1000
        if z <= 0.201:
            first.append((k, w, a, b))
    brim = mass["Brim"]
    support = sum(v for k, v in mass.items() if k.startswith("Support"))
    assert first and mass["Outer wall"] and (brim > 0) == (job["brim_mm"] > 0)
    assert (support > 0) == job["supports"], (support, job["file"])
    job.update(
        seconds=round(data["total_predication"], 3),
        grams=round(filament["total_used_g"], 4),
        warnings=data["warning_message"],
        brim_g=round(brim, 4),
        support_g=round(support, 4),
        model_g=round(sum(mass.values()) - support - brim, 4),
    )
    verify_paths(job, rows, root)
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
        "--slice-env", type=Path, help="Bash setup file for local Bambu Studio"
    )
    args = ap.parse_args()
    root = args.root.resolve()
    out = root / "plates"
    out.mkdir(parents=True, exist_ok=True)
    parts = inventory(root)
    jobs = [base.generate(plate, parts, out) for plate in PLATES]
    total = {"objects": sum(len(job["objects"]) for job in jobs), "projects": len(jobs)}
    report = {
        "slicer": "Bambu Studio " + a1_petg()["version"],
        "machine": "Bambu A1 / 0.4 mm / textured PEI / PETG Basic",
        "mode": "Project checks only",
        "jobs": jobs,
        "total": total,
    }
    if args.slice_env:
        env = args.slice_env.resolve(strict=True)
        with ThreadPoolExecutor(max_workers=3) as pool:
            first = list(pool.map(lambda j: trial(j, root, env), jobs))
        from .plate_figure import plot

        plot(out, jobs)
        for job in jobs:
            job.pop("_section", None)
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
