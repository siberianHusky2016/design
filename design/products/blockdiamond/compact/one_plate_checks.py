"""Verify the grouped Blue .3 plate against the seven source jobs and real G-code.

Run from the repository root with the CAD environment:
    python -m design.products.blockdiamond.compact.one_plate_checks PROJECT SLICE_FOLDER
"""

import argparse
import json
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from itertools import combinations, groupby
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import shapely as sh
import trimesh as tm

from design.components.printing import bambu

from .. import plates as base
from ..fit import cover_print
from . import click_plates, one_plate, plates, snap_paths

C = bambu.CORE


@dataclass
class Part:
    name: str
    group: str
    mesh: tm.Trimesh
    settings: dict
    paint: dict
    job: int

    @property
    def number(self):
        return int(self.name[:2])

    @property
    def center(self):
        return self.mesh.bounds.mean(axis=0)[:2]


def _matrix(item):
    mat = np.eye(4)
    if "transform" in item.attrib:
        mat[:3] = np.fromstring(item.get("transform"), sep=" ").reshape(4, 3).T
    return mat


def _read(project, job=0):
    """Read both the component and the assembly placement of each Bambu volume."""
    with ZipFile(project) as z:
        assert z.testzip() is None
        cfg = json.loads(z.read(bambu.SETTINGS))
        meta = ET.fromstring(z.read(bambu.MODEL_SETTINGS))
        doc = ET.fromstring(z.read(bambu.MODEL))
    assert len(meta.findall("plate")) == 1
    obj = {o.get("id"): o for o in doc.findall(f"{C}resources/{C}object")}
    groups = {o.get("id"): o for o in meta.findall("object")}
    records = {}
    for item in doc.find(C + "build"):
        parent = item.get("objectid")
        group = groups[parent]
        settings = bambu.values(group)
        local = {p.get("id"): bambu.values(p) for p in group.findall("part")}
        for component in obj[parent].find(C + "components"):
            ident = component.get("objectid")
            leaf = obj[ident]
            name = leaf.get("name")
            mesh = leaf.find(C + "mesh")
            vertices = np.asarray(
                [[float(v.get(k)) for k in "xyz"] for v in mesh.find(C + "vertices")]
            )
            triangles = mesh.find(C + "triangles")
            faces = np.asarray(
                [[int(f.get(k)) for k in ("v1", "v2", "v3")] for f in triangles]
            )
            paint = {
                i: f.get("paint_supports")
                for i, f in enumerate(triangles)
                if "paint_supports" in f.attrib
            }
            placed = tm.Trimesh(vertices=vertices, faces=faces, process=False)
            placed.apply_transform(_matrix(item) @ _matrix(component))
            options = {**cfg, **settings, **local[ident]}
            slot = int(options["extruder"])
            assert (
                int(leaf.get("pindex")) + 1 == slot
                and cfg["filament_type"][slot - 1] == "PETG"
            )
            assert name not in records and local[ident]["name"] == name
            records[name] = Part(name, settings["name"], placed, options, paint, job)
    return records


def _source(kit):
    source = {}
    with ZipFile(kit) as z:
        for n, row in enumerate(json.loads(z.read("projects.json")), 1):
            data = z.read(row["file"])
            assert sha256(data).hexdigest() == row["sha256"]
            parts = _read(BytesIO(data), n)
            assert not source.keys() & parts.keys()
            source.update(parts)
    assert len(source) == 29
    return source


def _to_original(part, ref):
    """Allow only translations on the bed and planar quarter turns."""

    def color(p):
        return p.settings["filament_colour"][int(p.settings["extruder"]) - 1].upper()

    assert color(part) == color(ref), part.name
    assert abs(part.mesh.bounds[0, 2]) < 1e-4 and np.array_equal(
        part.mesh.faces, ref.mesh.faces
    ), part.name
    if part.number == 13 and part.paint:
        assert len(part.paint) == len(part.mesh.faces) and set(part.paint.values()) == {
            "8"
        }
    else:
        assert part.paint == ref.paint, part.name
    if part.number == 24:
        assert part.settings["wall_loops"] == "8"
        assert part.settings["sparse_infill_density"] == "100%"
        assert part.settings["sparse_infill_pattern"] == "rectilinear"
        assert float(part.settings["brim_object_gap"]) == 0.10
    a = part.mesh.vertices - np.r_[part.center, 0]
    b = ref.mesh.vertices - np.r_[ref.center, 0]
    for angle in range(4):
        r = np.linalg.matrix_power(np.array([[0, -1], [1, 0]]), angle)
        if np.allclose(a[:, :2] @ r, b[:, :2], rtol=0, atol=1e-5) and np.allclose(
            a[:, 2], b[:, 2], rtol=0, atol=1e-5
        ):
            return r
    raise AssertionError(f"Geometry or orientation changed on {part.name}")


def _hull(rows):
    # A hull expanded by the largest bead radius gives a conservative gap.
    xy = np.asarray([row[3] for row in rows] + [row[4] for row in rows])
    return sh.convex_hull(sh.multipoints(xy)).buffer(
        max(q[2] for q in rows) / 2, quad_segs=32
    )


def _recover(parts, source, rows):
    """Attribute paths by spatial separation. Check every model move has a home."""
    start = np.asarray([row[3] for row in rows])
    end = np.asarray([row[4] for row in rows])
    mid = (start + end) / 2
    best = np.full(len(rows), np.inf)
    which = np.full(len(rows), -1)
    for i, part in enumerate(parts.values()):
        distance = np.maximum(abs(mid - part.center) - part.mesh.extents[:2] / 2, 0)
        squared = np.sum(distance**2, axis=1)
        closer = squared < best
        best[closer] = squared[closer]
        which[closer] = i
    support = np.array([r[1].startswith("Support") for r in rows])
    brim = np.array([r[1] == "Brim" for r in rows])
    assert np.all(best <= np.where(support, 12, np.where(brim, 7, 1.3)) ** 2)
    by_job = {i: [] for i in range(1, 8)}
    summary = {}
    footprints = {}
    support_hull = _hull([rows[i] for i in np.flatnonzero(support)])
    for i, (name, part) in enumerate(parts.items()):
        ref = source[name]
        rotation = _to_original(part, ref)
        indexes = np.flatnonzero(which == i)
        assert len(indexes) > 0, name
        a = (start[indexes] - part.center) @ rotation + ref.center
        b = (end[indexes] - part.center) @ rotation + ref.center
        normalized = [
            (rows[j][0], rows[j][1], rows[j][2], x, y, rows[j][5])
            for j, x, y in zip(indexes, a, b, strict=True)
        ]
        by_job[ref.job].extend(normalized)
        footprints[name] = _hull([rows[j] for j in indexes])
        assert bool(support[indexes].any()) == (part.number == 5), name
        assert bool(brim[indexes].any()) == (float(part.settings["brim_width"]) > 0), (
            name
        )
        heights = np.unique(
            [
                h
                for h, feature, *_ in normalized
                if feature != "Brim" and not feature.startswith("Support")
            ]
        )
        step = Counter(np.round(np.diff(heights), 4)).most_common(1)[0][0]
        assert abs(heights[0] - 0.20) < 0.001
        assert abs(step - float(part.settings["layer_height"])) < 0.001, name
        assert abs(heights[-1] - part.mesh.extents[2]) <= step / 2 + 0.001, name
        summary[name] = {
            "group": part.group,
            "source_job": ref.job,
            "layer_mm": float(step),
            "layers": len(heights),
            "model_height_mm": round(float(part.mesh.extents[2]), 5),
            "sliced_height_mm": float(heights[-1]),
            "blocked_faces": len(part.paint),
            "support": bool(support[indexes].any()),
            "brim": bool(brim[indexes].any()),
        }
    groups = {}
    for group in dict.fromkeys(p.group for p in parts.values()):
        groups[group] = sh.union_all(
            [footprints[n] for n, p in parts.items() if p.group == group]
        ).convex_hull
    group_gap = min(a.distance(b) for a, b in combinations(groups.values(), 2))
    edge_gap = min(
        min(x, y, 256 - u, 256 - v)
        for x, y, u, v in (g.bounds for g in groups.values())
    )
    part_gap = min(a.distance(b) for a, b in combinations(footprints.values(), 2))
    spiral = next(footprints[n] for n, p in parts.items() if p.number == 13)
    assert min(edge_gap, part_gap) > 0 and support_hull.distance(spiral) >= 4
    return (
        by_job,
        summary,
        {
            "group_gap_mm": round(group_gap, 3),
            "edge_gap_mm": round(edge_gap, 3),
            "part_gap_mm": round(part_gap, 3),
            "spiral_to_support_mm": round(support_hull.distance(spiral), 3),
        },
    )


def _spiral(rows):
    """Check both cuffs, winding continuity, bridge spans and first layer."""
    levels = np.unique([r[0] for r in rows])
    steps = dict(zip(levels, np.diff(levels, prepend=0), strict=True))
    seg = [
        (a[0] - 128, a[1] - 128, b[0] - 128, b[1] - 128, z, steps[z], width, e, kind)
        for z, kind, width, a, b, e in rows
    ]
    data = np.asarray([s[:7] for s in seg])
    points = []
    for x, y, u, v, z, h, w in data:
        n = max(1, int(np.ceil(np.hypot(u - x, v - y) / 0.08)))
        points.extend(
            (x + (u - x) * i / n, y + (v - y) * i / n, z, h, w) for i in range(n + 1)
        )
    return {
        "cuffs": cover_print.seat_fit(seg),
        "second_layer": cover_print.second_layer(data),
        **cover_print.wall_checks(data, np.asarray(points)),
    }


def _features(source, by_job):
    results = {}
    for job_id, rows in by_job.items():
        parts = {}
        objects = []
        for part in source.values():
            if part.job != job_id:
                continue
            n = part.number
            mesh = part.mesh.copy()
            mesh.apply_translation(-mesh.bounds[0])
            parts[n] = (None, None, mesh)
            objects.append(
                {
                    "stl": part.name.split("-")[0] + "_x1.stl",
                    "object": part.name,
                    "center": part.center.tolist(),
                    "height_mm": float(mesh.extents[2]),
                    "faces": len(mesh.faces),
                }
            )
            cfg = part.settings
        assert objects and rows
        if job_id == 6:
            results["spiral"] = _spiral(rows)
            continue
        job = {
            "source": "blue",
            "brim_mm": float(cfg["brim_width"]),
            "layer_mm": float(cfg["layer_height"]),
            "supports": cfg["enable_support"] == "1",
            "objects": objects,
            "file": f"Source job {job_id}",
            "seconds": "-",
            "grams": "-",
        }
        if job_id == 4:
            results["snap"] = snap_paths.inspect(job, rows)
        elif job_id == 7:
            results["click"] = click_plates.inspect(rows, job, parts)
        else:
            checked = plates.inspect_rows(job, rows, parts)
            results[{1: "head", 2: "bushings", 3: "bridge", 5: "trigger"}[job_id]] = {
                "checks": checked["checks"],
                "objects": checked["objects"],
            }
    journal = max(
        o.get("journal_max_diameter_mm", 0) for o in results["bushings"]["objects"]
    )
    slot = min(
        o["slot_radial_margin_mm"]
        for o in results["head"]["objects"]
        if "slot_radial_margin_mm" in o
    )
    results["slot_margin_with_sliced_journal_mm"] = round(slot + 3 - journal / 2, 4)
    assert results["slot_margin_with_sliced_journal_mm"] > 0
    return results


def inspect(project, folder, source=one_plate.SOURCE):
    """Return JSON-ready verification of the actual sequential slice."""
    project, folder = Path(project), Path(folder)
    original = _source(source)
    parts = _read(project)
    assert original.keys() == parts.keys()
    (plate,) = json.loads((folder / "result.json").read_text())["sliced_plates"]
    cfg = json.loads((folder / "effective.json").read_text())
    assert (
        cfg["print_sequence"] == "by object" and cfg["printer_model"] == "Bambu Lab A1"
    )
    assert cfg["enable_prime_tower"] == "0" and not plate["warning_message"]
    assert plate["filament_change_times"] == 2 and not plate["layer_filament_change"]
    assert cfg["filament_colour"] == one_plate.PALETTE
    assert (
        cfg["nozzle_diameter"] == ["0.4"]
        and cfg["curr_bed_type"] == "Textured PEI Plate"
    )
    assert all(
        o["bbox"]["height"] < float(cfg["extruder_clearance_height_to_rod"])
        for o in plate["objects"][:-1]
    )
    groups = list(dict.fromkeys(p.group for p in parts.values()))
    assert [o["name"] for o in plate["objects"]] == groups
    assert next(p.group for p in parts.values() if p.number == 1) == groups[-1]
    path = folder / "plate_1.gcode"
    with path.open() as stream:
        order = [
            int(k)
            for k, _ in groupby(
                line.split(":")[-1].strip()
                for line in stream
                if line.startswith("; OBJECT_ID: ")
            )
        ]
    assert order == list(range(1, len(groups) + 1)), order
    by_job, summary, gaps = _recover(parts, original, list(base.paths(path)))
    assert gaps["group_gap_mm"] >= float(cfg["extruder_clearance_max_radius"]), gaps
    assert gaps["part_gap_mm"] >= 4.0, gaps
    features = _features(original, by_job)
    for name, bed in features["snap"]["bed"].items():
        if name.startswith("24_"):
            assert bed["first_layer_islands"] == 1, name
    return {
        "project_sha256": sha256(project.read_bytes()).hexdigest(),
        "scope": "Source triangles and bed transforms, offline G-code bead projections and nominal deflection. No physical fit, adhesion or strength test.",
        "groups": groups,
        "order": order,
        "changes": plate["filament_change_times"],
        "parts": summary,
        "projected_spacing": gaps,
        "features": features,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("project", type=Path)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--source", type=Path, default=one_plate.SOURCE)
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()
    result = inspect(args.project, args.folder, args.source)
    dest = args.output or args.folder / "verification.json"
    dest.write_text(json.dumps(result, indent=2) + "\n")
    print(dest, result["projected_spacing"])
