"""Generate a five-group A1 plate for Blue .3 with a screw-retained thumb loop.

Use the original screwless kit for the other 25 parts and all support paint.
The matched loop and rail replace 01 and 02. Omit 20 and 21. On the draw
version, place wedge 26 beside the axles in the black group.
"""

import argparse
import json
import math
import shutil
import tempfile
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from itertools import combinations, groupby
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import shapely as sh

from design.components.printing import bambu as bp

from .. import plates as base
from . import bolt_plate, one_plate, plates, stack
from . import one_plate_checks as check
from .lock_jobs import DIRECT

ROOT = DIRECT.root
OUT = ROOT / "full"
TITLE = "B4-Blue-03-Direct-Lock-One-Plate-A1"
STEMS = DIRECT.replacements
C = bp.CORE


def _replace(leaf, part, ref, loc, stem, stls):
    """Keep the original XY datum and put the new mesh's underside on the bed."""
    mesh = bolt_plate._read_mesh(stem, stls)
    name = stem + "-1"
    leaf.set("name", name)
    bp.set_value(part, "name", name)
    pos = check._matrix(ref)
    assert np.allclose(pos[:3, :3], np.eye(3)) and loc["rotation"] == 0
    if stem.startswith("26_"):
        # Shift the wedge away from the two long snap axles to clear their brims.
        pos[0, 3] += 3.6
        loc["x"] += 3.6
    pos[2, 3] = mesh.extents[2] / 2
    ref.set("transform", bp.translation(pos[:3, 3]))
    files = bp.project_files([(name, "#252932", [(name, mesh)])], name)
    new_mesh = ET.fromstring(files[bp.MODEL]).find(f"{C}resources/{C}object/{C}mesh")
    leaf.remove(leaf.find(C + "mesh"))
    leaf.append(new_mesh)
    box = mesh.bounds[:, :2]
    loc.update(
        name=name,
        height=round(float(mesh.extents[2]), 5),
        bounds=(box - box.mean(axis=0) + [loc["x"], loc["y"]]).ravel().tolist(),
    )


def generate(out=None, stls=None, *, variant=DIRECT):
    out = out or variant.root / "full"
    stls = stls or variant.root / "stl"
    title = f"B4-Blue-03-{variant.name}-Lock-One-Plate-A1"
    stems = variant.replacements
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        original = one_plate.generate(Path(tmp))
        with ZipFile(original) as z:
            files = {k: z.read(k) for k in z.namelist()}
        layout = json.loads((original.parent / "layout.json").read_text())
    ET.register_namespace("", C[1:-1])
    model = ET.fromstring(files[bp.MODEL])
    model.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    model.find(f"{C}metadata[@name='Title']").text = title
    model.find(f"{C}metadata[@name='Description']").text = (
        f"{variant.name}-lock thumb loop and printed axles. Use a #6-32 x 3/8 in screw "
        "with a plain hex nut. Keep the rail last. Tabletop souvenir only."
    )
    config = ET.fromstring(files[bp.MODEL_SETTINGS])
    bp.set_value(
        config.find("plate"), "plater_name", f"Blue .3 - {variant.name.lower()} lock"
    )
    res = model.find(C + "resources")
    changed = []
    for group, record in zip(config.findall("object"), layout["groups"], strict=True):
        refs = res.find(f"{C}object[@id='{group.get('id')}']/{C}components")
        originals = {q["name"]: q for q in record["parts"]}
        for part in group.findall("part"):
            i = part.get("id")
            leaf = res.find(f"{C}object[@id='{i}']")
            ref = refs.find(f"{C}component[@objectid='{i}']")
            loc = originals[leaf.get("name")]
            n = int(loc["name"][:2])
            if n in (20, 21) and n not in stems:
                refs.remove(ref)
                res.remove(leaf)
                group.remove(part)
                record["parts"].remove(loc)
            elif n in stems:
                _replace(leaf, part, ref, loc, stems[n], stls)
                if n == 2:
                    bp.set_value(part, "sparse_infill_density", "35%")
                    # Auto laid a 20.5 mm unsupported run down the socket.
                    # 180 degrees directs bridges across the narrow opening.
                    bp.set_value(part, "bridge_angle", "180")
                elif n == 20:
                    bp.set_value(part, "sparse_infill_density", "100%")
                    bp.set_value(part, "sparse_infill_pattern", "rectilinear")
            else:
                continue
            changed.append(n)
    assert sorted(changed) == [1, 2, 20, 21]
    files[bp.MODEL] = ET.tostring(model, encoding="utf-8", xml_declaration=True)
    files[bp.MODEL_SETTINGS] = ET.tostring(
        config, encoding="utf-8", xml_declaration=True
    )
    project = out / (title + ".3mf")
    bp.archive(project, files)
    parts = check._read(project)
    assert len(parts) == 25 + len(stems)
    hulls = []
    for g in layout["groups"]:
        polys = [
            sh.MultiPoint(parts[p["name"]].mesh.vertices[:, :2]).convex_hull
            for p in g["parts"]
        ]
        hull = sh.union_all(polys).convex_hull.buffer(
            float(g["settings"]["brim_width"])
        )
        assert sh.box(0, 0, 256, 256).contains(hull)
        g["bounds"] = hull.bounds
        g["part_gap"] = min(
            (a.distance(b) for a, b in combinations(polys, 2)), default=None
        )
        assert g["part_gap"] is None or g["part_gap"] > 10
        hulls.append(hull)
    layout["distances"] = [
        (i + 1, j + 1, round(a.distance(b), 3))
        for (i, a), (j, b) in combinations(enumerate(hulls), 2)
    ]
    assert min(q[2] for q in layout["distances"]) > 73
    (out / "layout.json").write_text(json.dumps(layout, indent=2) + "\n")
    return project


def _rail_checks(part, rows):
    """Check the unchanged axle bores, guide and sliding rail. The lower pin is gone."""
    path = plates.legacy.Paths(rows)
    x, y = part.center
    bores = [
        plates.legacy.horizontal_clearance(path, x + sign * stack.HALF, 4.25, 0.2)
        for sign in (-1, 1)
    ]
    pin = plates.prior.horizontal(path, y, plates.stem.ANCHOR + 4.25)
    assert min(bores) > 3.6 and pin > 2.2
    for station in (25.0, 50.0, 80.0, 100.0):
        q = path.q[path.layer(path.z[np.argmin(abs(path.z - station))])]
        high = np.max(q[:, :2] + q[:, 4:5] / 2, axis=0)
        low = np.min(q[:, :2] - q[:, 4:5] / 2, axis=0)
        assert np.allclose(high - low, [3.8, 5.4], atol=0.08)
    return {
        "axle_bores_mm": bores,
        "guide_pin_bore_mm": pin,
        "rail_height_mm": float(path.z.max()),
    }


def verify(project, stls, folder, *, variant=DIRECT):
    stems = variant.replacements
    loop_name = variant.loop + "-1"
    rail_name = variant.rail + "-1"
    parts = check._read(project)
    original = check._source(one_plate.SOURCE)
    ref = {k: v for k, v in original.items() if v.number not in (1, 2, 20, 21)}
    assert len(ref) == 25
    for n, stem in stems.items():
        part = parts[stem + "-1"]
        assert int(part.settings["extruder"]) == (3 if n == 1 else 2)
        mesh = bolt_plate._read_mesh(stem, stls)
        mesh.apply_translation(np.r_[part.center - mesh.bounds.mean(axis=0)[:2], 0])
        assert np.allclose(mesh.vertices, part.mesh.vertices, atol=1e-5, rtol=0)
        assert np.array_equal(mesh.faces, part.mesh.faces)
        ref[part.name] = replace(part, mesh=mesh, job=3 if n == 1 else 7)
    assert parts.keys() == ref.keys() and len(parts) == 25 + len(stems)
    assert parts[loop_name].settings["sparse_infill_density"] == "35%"
    if variant.wedge:
        wedge = parts[variant.wedge + "-1"]
        assert wedge.group == parts[loop_name].group
        assert wedge.settings["sparse_infill_density"] == "100%"
    assert {p.name for p in parts.values() if p.settings["bridge_angle"] == "180"} == {
        loop_name
    }
    cfg = json.loads((folder / "effective.json").read_text())
    (info,) = json.loads((folder / "result.json").read_text())["sliced_plates"]
    assert (
        cfg["print_sequence"] == "by object" and cfg["printer_model"] == "Bambu Lab A1"
    )
    assert (
        cfg["nozzle_diameter"] == ["0.4"]
        and cfg["curr_bed_type"] == "Textured PEI Plate"
    )
    assert (
        cfg["filament_colour"] == one_plate.PALETTE and cfg["enable_prime_tower"] == "0"
    )
    assert (
        not info["warning_message"]
        and info["filament_change_times"] == 2
        and not info["layer_filament_change"]
    )
    group_names = list(dict.fromkeys(p.group for p in parts.values()))
    assert [o["name"] for o in info["objects"]] == group_names
    assert parts[rail_name].group == group_names[-1]
    assert all(
        o["bbox"]["height"] < float(cfg["extruder_clearance_height_to_rod"])
        for o in info["objects"][:-1]
    )
    gcode = folder / "plate_1.gcode"
    with gcode.open() as stream:
        labels = (
            line.split(":")[-1].strip()
            for line in stream
            if line.startswith("; OBJECT_ID: ")
        )
        assert [int(k) for k, _ in groupby(labels)] == list(range(1, 6))
    rows = list(base.paths(gcode))
    by_job, summary, gaps = check._recover(parts, ref, rows)
    assert (
        gaps["group_gap_mm"] >= float(cfg["extruder_clearance_max_radius"])
        and gaps["part_gap_mm"] >= 4
    )
    rail = _rail_checks(parts[rail_name], by_job.pop(3))
    del by_job[7]
    features = check._features(ref, by_job)
    features["bridge"] = rail
    assert all(b["first_layer_islands"] == 1 for b in features["snap"]["bed"].values())
    materials = info["filaments"]
    assert (
        len(materials) == 3
        and len(set(cfg["filament_density"])) == 1
        and len(set(cfg["filament_diameter"])) == 1
    )
    grams = (
        math.pi
        * (float(cfg["filament_diameter"][0]) / 2) ** 2
        * float(cfg["filament_density"][0])
        / 1000
    )
    weight = Counter()
    for _, feature, _, _, _, e in rows:
        weight[feature] += grams * e
    quantity = "two" if len(stems) == 2 else "three"
    return {
        "project_sha256": sha256(project.read_bytes()).hexdigest(),
        "scope": f"25 original meshes and {quantity} new {variant.name.lower()}-lock meshes. Original head, stem slide, spiral and toolpath checks. No physical fit or strength test.",
        "seconds": info["total_predication"],
        "total_g": sum(f["total_used_g"] for f in materials),
        "changes": info["filament_change_times"],
        "flush_g": sum(f["total_used_g"] - f["main_used_g"] for f in materials),
        "support_g": sum(v for k, v in weight.items() if k.startswith("Support")),
        "brim_g": weight["Brim"],
        "groups": group_names,
        "parts": summary,
        "projected_spacing": gaps,
        "features": features,
    }


def main(variant=DIRECT):
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=variant.root / "full")
    p.add_argument("--stls", type=Path, default=variant.root / "stl")
    p.add_argument("--slice-env", type=Path)
    p.add_argument("--keep", type=Path)
    args = p.parse_args()
    project = generate(args.out, args.stls, variant=variant)
    if args.slice_env:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            result = base.invoke(project.resolve(), d, args.slice_env.resolve())
            if args.keep:
                args.keep.mkdir(exist_ok=True, parents=True)
                for file in ("result.json", "effective.json", "plate_1.gcode"):
                    shutil.copyfile(d / file, args.keep / file)
                shutil.copyfile(
                    project.parent / "layout.json", args.keep / "layout.json"
                )
            print(
                project,
                result["total_predication"],
                result["filament_change_times"],
                flush=True,
            )
            stats = verify(project, args.stls, d, variant=variant)
            (project.parent / "verification.json").write_text(
                json.dumps(stats, indent=2) + "\n"
            )
            print(stats["projected_spacing"], stats["total_g"], stats["flush_g"])


if __name__ == "__main__":
    main()
