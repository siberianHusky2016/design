"""Make and verify the Blue .3 plate with two horizontal guide pins.

The input is the existing draw-lock project plus its matching layout. Pass a
Bambu Studio export wrapper as --slicer. It takes PROJECT and DIRECTORY,
retains the saved positions, and writes qa.gcode.3mf and the slice files.
"""

import argparse
import json
import math
import shutil
import subprocess
import tempfile
from collections import Counter
from dataclasses import replace
from hashlib import md5, sha256
from itertools import combinations, groupby
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import shapely as sh
import trimesh as tm

from design.components.printing import bambu as bp

from ...mildcountry.printing import AXLE_SETTINGS
from .. import plates as base
from . import cam, lock_plate, one_plate, plates, snap_paths
from . import one_plate_checks as checks
from .draw_jobs import DRAW

C = bp.CORE
ROOT = cam.OUT.parent / "snap-guide"
TITLE = "B4-Blue-03-Snap-Guide-A1"
SOURCE = DRAW.root / "full" / "B4-Blue-03-Draw-Lock-One-Plate-A1.3mf"
STEMS = {1: "01_snap_rail", 3: "03_snap_guide", 4: "04_snap_pin"}
PINS = [(95.0, 60.0), (95.0, 80.0)]
SLOTS = {1: 3, 3: 1, 4: 2}


def read_mesh(number, stls):
    copies = 2 if number == 4 else 1
    mesh = tm.load_mesh(stls / f"{STEMS[number]}_x{copies}.stl")
    assert mesh.is_volume and mesh.is_watertight and mesh.body_count == 1
    assert np.allclose(mesh.bounds[0], 0, atol=1e-5)
    return mesh


def _layout(layout, parts):
    hulls = []
    for g in layout["groups"]:
        paths = [
            sh.MultiPoint(parts[p["name"]].mesh.vertices[:, :2]).convex_hull
            for p in g["parts"]
        ]
        poly = sh.union_all(paths).convex_hull.buffer(
            float(g["settings"]["brim_width"])
        )
        assert sh.box(0, 0, 256, 256).contains(poly)
        g["bounds"] = poly.bounds
        g["part_gap"] = min(
            (a.distance(b) for a, b in combinations(paths, 2)), default=None
        )
        assert g["part_gap"] is None or g["part_gap"] > 10, (g["title"], g["part_gap"])
        hulls.append(poly)
    layout["distances"] = [
        (i + 1, j + 1, round(a.distance(b), 3))
        for (i, a), (j, b) in combinations(enumerate(hulls), 2)
    ]
    assert min(q[2] for q in layout["distances"]) > 73


def generate(out=ROOT / "full", stls=ROOT / "stl", source=SOURCE):
    out.mkdir(parents=True, exist_ok=True)
    with ZipFile(source) as z:
        files = {k: z.read(k) for k in z.namelist()}
    layout = json.loads((source.parent / "layout.json").read_text())
    ET.register_namespace("", C[1:-1])
    model = ET.fromstring(files[bp.MODEL])
    model.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    model.find(f"{C}metadata[@name='Title']").text = TITLE
    model.find(f"{C}metadata[@name='Description']").text = (
        "Printed guide pin 04 plus a spare. Keep the five groups intact and the stem last. "
        "The thumb loop uses wedge 26, one #6-32 x 3/8 in screw and a plain nut. Tabletop souvenir only."
    )
    config = ET.fromstring(files[bp.MODEL_SETTINGS])
    bp.set_value(config.find("plate"), "plater_name", "Blue .3 - snap guide")
    res = model.find(C + "resources")
    changed = Counter()
    for group, record in zip(config.findall("object"), layout["groups"], strict=True):
        refs = res.find(f"{C}object[@id='{group.get('id')}']/{C}components")
        originals = {q["name"]: q for q in record["parts"]}
        for part in group.findall("part"):
            i = part.get("id")
            leaf = res.find(f"{C}object[@id='{i}']")
            loc = originals[leaf.get("name")]
            n = int(loc["name"][:2])
            if n not in STEMS:
                continue
            ref = refs.find(f"{C}component[@objectid='{i}']")
            mat = checks._matrix(ref)
            assert np.allclose(mat[:3, :3], np.eye(3)) and loc["rotation"] == 0
            assert SLOTS[n] == record["slot"] == int(bp.values(part)["extruder"])
            if n == 4:
                # Both pins lie flat, with the split vertical through the layers.
                # The axle settings keep the thin split arms solid.
                xy = PINS[changed[n]]
                mat[:2, 3] += np.array(xy) - [loc["x"], loc["y"]]
                loc["x"], loc["y"] = xy
                for k, v in AXLE_SETTINGS.items():
                    bp.set_value(part, k, v)
            mesh = read_mesh(n, stls)
            changed[n] += 1
            name = f"{STEMS[n]}-{changed[n]}"
            leaf.set("name", name)
            bp.set_value(part, "name", name)
            mat[2, 3] = mesh.extents[2] / 2
            ref.set("transform", bp.translation(mat[:3, 3]))
            payload = bp.project_files(
                [(name, one_plate.PALETTE[SLOTS[n] - 1], [(name, mesh)])], name
            )
            leaf.remove(leaf.find(C + "mesh"))
            leaf.append(
                ET.fromstring(payload[bp.MODEL]).find(f"{C}resources/{C}object/{C}mesh")
            )
            box = mesh.bounds[:, :2]
            loc.update(
                name=name,
                height=round(float(mesh.extents[2]), 5),
                bounds=(box - box.mean(axis=0) + [loc["x"], loc["y"]]).ravel().tolist(),
            )
    assert changed == {1: 1, 3: 1, 4: 2}
    files[bp.MODEL] = ET.tostring(model, encoding="utf-8", xml_declaration=True)
    files[bp.MODEL_SETTINGS] = ET.tostring(
        config, encoding="utf-8", xml_declaration=True
    )
    project = out / (TITLE + ".3mf")
    bp.archive(project, files)
    parts = checks._read(project)
    assert len(parts) == 28
    _layout(layout, parts)
    (out / "layout.json").write_text(json.dumps(layout, indent=2) + "\n")
    return project


def _sources(parts, source, stls):
    before = checks._read(source)
    assert len(before) == len(parts) == 28
    ref = checks._source(one_plate.SOURCE)
    # The original seven plates supply the local coordinates for the old
    # lobe, axle, support and spiral gauges. The new guide and pins use
    # separate gauges in the full plate coordinates.
    result = {}
    same = 0
    for name, p in parts.items():
        n = p.number
        if n not in STEMS:
            prior = before[name]
            assert np.array_equal(prior.mesh.faces, p.mesh.faces)
            assert np.array_equal(prior.mesh.vertices, p.mesh.vertices)
            assert prior.paint == p.paint and prior.settings == p.settings
            assert prior.group == p.group
            same += 1
            result[name] = ref[name] if name in ref else replace(prior, job=7)
            continue
        mesh = read_mesh(n, stls)
        mesh.apply_translation(np.r_[p.center - mesh.bounds.mean(axis=0)[:2], 0])
        assert np.allclose(mesh.vertices, p.mesh.vertices, atol=1e-5, rtol=0)
        assert np.array_equal(mesh.faces, p.mesh.faces)
        assert int(p.settings["extruder"]) == SLOTS[n]
        if n == 4:
            assert all(p.settings[k] == v for k, v in AXLE_SETTINGS.items())
            assert p.mesh.extents[0] > p.mesh.extents[1] > p.mesh.extents[2]
            assert (
                float(p.settings["brim_width"]) == 3
                and float(p.settings["brim_object_gap"]) == 0.10
            )
        result[name] = replace(p, mesh=mesh, job=3 if n == 1 else 7)
    assert same == 24
    return result


def _guide(parts, rows):
    part = parts["03_snap_guide-1"]
    x, y = part.center
    # Preserve the original guide datum for the cable and cuff gauges.
    dx, dy = part.mesh.extents[:2] / 2 + 4
    paths = plates.legacy.Paths(
        [r for r in rows if abs(r[3][0] - x) < dx and abs(r[3][1] - y) < dy]
    )
    info = {}
    info.update(plates.wire_paths(paths, info, 3, x, y, cam.SIZES["blue"]))
    info.update(plates.fit.slider(paths, 3, x, y))
    info.update(plates.fit.seat(paths, 3, x, y))
    assert info["wire_count"] == 4 and info["inlet_poses"] == 47
    return info


def _pins(parts, rows):
    beds = {}
    for p in parts.values():
        if p.number != 4:
            continue
        x, y = p.center
        dx, dy = p.mesh.extents[:2] / 2 + 4
        local = plates.legacy.Paths(
            [r for r in rows if abs(r[3][0] - x) < dx and abs(r[3][1] - y) < dy]
        )
        bed = snap_paths._bed(local, None, False)
        assert bed["first_layer_islands"] == 1 and not local.support.any(), (
            p.name,
            bed,
        )
        beds[p.name] = bed
    assert len(beds) == 2
    return beds


def _validate_native(folder, project):
    native = folder / "qa.gcode.3mf"
    with ZipFile(native) as z, ZipFile(project) as orig:
        assert z.testzip() is None
        assert [n for n in z.namelist() if n.endswith(".gcode")] == [
            "Metadata/plate_1.gcode"
        ]
        payload = z.read("Metadata/plate_1.gcode")
        assert payload == (folder / "plate_1.gcode").read_bytes()
        assert (
            z.read("Metadata/plate_1.gcode.md5").decode().strip().lower()
            == md5(payload).hexdigest()
        )
        assert all(
            z.read(f"Metadata/{n}.png").startswith(b"\x89PNG")
            for n in ("plate_1", "top_1", "plate_no_light_1")
        )
        profile = json.loads(z.read(bp.SETTINGS))
        previous = json.loads(orig.read(bp.SETTINGS))
        for key in (
            "printer_model",
            "nozzle_diameter",
            "curr_bed_type",
            "print_sequence",
            "filament_type",
            "filament_colour",
            "filament_settings_id",
            "flush_volumes_matrix",
            "nozzle_temperature",
            "textured_plate_temp",
            "enable_prime_tower",
        ):
            assert profile[key] == previous[key], key
        (plate,) = ET.fromstring(z.read("Metadata/slice_info.config")).findall("plate")
        props = {i.get("key"): i.get("value") for i in plate.findall("metadata")}
        assert (
            props["outside"] == "false"
            and props["pause_count"] == "0"
            and props["support_used"] == "true"
        )
        assert 0 <= float(props["first_layer_time"]) < float(props["prediction"])
        assert all("timelapse" in i.get("msg") for i in plate.findall("warning"))
        assert props["timelapse_type"] == "-1"
        assert all(i.get("skipped") == "false" for i in plate.findall("object"))
        assert json.loads(z.read("Metadata/filament_sequence.json"))["plate_1"][
            "sequence"
        ] == [1, 2, 3]
        mats = plate.findall("filament")
        assert [f.get("color") for f in mats] == one_plate.PALETTE
        assert all(
            f.get("tray_info_idx") == "GFG00" and f.get("type") == "PETG" for f in mats
        )
        assert [f.get("used_for_support") for f in mats] == ["false", "true", "false"]
        return [i.get("name") for i in plate.findall("object")]


def verify(project, folder, stls=ROOT / "stl", source=SOURCE):
    parts = checks._read(project)
    ref = _sources(parts, source, stls)
    groups = list(dict.fromkeys(p.group for p in parts.values()))
    assert _validate_native(folder, project) == groups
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
    assert [o["name"] for o in info["objects"]] == groups and len(groups) == 5
    assert parts["01_snap_rail-1"].group == groups[-1]
    assert all(
        o["bbox"]["height"] < float(cfg["extruder_clearance_height_to_rod"])
        for o in info["objects"][:-1]
    )
    gcode = folder / "plate_1.gcode"
    with gcode.open() as f:
        labels = (
            line.split(":")[-1].strip()
            for line in f
            if line.startswith("; OBJECT_ID: ")
        )
        assert [int(k) for k, _ in groupby(labels)] == list(range(1, 6))
    rows = list(base.paths(gcode))
    by_job, summary, gaps = checks._recover(parts, ref, rows)
    # Bucket 7 holds all parts probed in the current bed coordinates.
    # In the report retain the original job numbers from the layout.
    for name, part in parts.items():
        if part.number in (3, 4):
            summary[name]["source_job"] = 1 if part.number == 3 else 4
    assert (
        gaps["group_gap_mm"] >= float(cfg["extruder_clearance_max_radius"])
        and gaps["part_gap_mm"] >= 4
    )
    rail = lock_plate._rail_checks(parts["01_snap_rail-1"], by_job.pop(3))
    other = by_job.pop(7)
    guide = _guide(parts, other)
    pin_beds = _pins(parts, other)
    features = checks._features(ref, by_job)
    features["bridge"] = rail
    features["guide"] = guide
    features["pin_beds"] = pin_beds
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
    return {
        "project_sha256": sha256(project.read_bytes()).hexdigest(),
        "job_sha256": sha256((folder / "qa.gcode.3mf").read_bytes()).hexdigest(),
        "gcode_sha256": sha256(gcode.read_bytes()).hexdigest(),
        "scope": "24 unchanged draw-lock meshes and four updated volumes including one spare pin. Offline A1 path checks. No physical fit or strength test.",
        "seconds": info["total_predication"],
        "total_g": sum(f["total_used_g"] for f in materials),
        "changes": info["filament_change_times"],
        "flush_g": sum(f["total_used_g"] - f["main_used_g"] for f in materials),
        "support_g": sum(v for k, v in weight.items() if k.startswith("Support")),
        "brim_g": weight["Brim"],
        "groups": groups,
        "parts": summary,
        "projected_spacing": gaps,
        "features": features,
    }


def _export(slicer, project, folder, scratch):
    # Studio's command-line exporter occasionally writes a first-layer
    # duration larger than the total job. A fresh export under a different
    # basename avoids publishing an impossible thumbnail time. Never repair
    # or copy G-code metadata by hand.
    for attempt in range(4):
        candidate = project
        if attempt:
            candidate = scratch / f"Blue-03-{attempt}.3mf"
            shutil.copyfile(project, candidate)
        subprocess.run(
            [str(slicer.resolve()), str(candidate.resolve()), str(folder.resolve())],
            check=True,
        )
        with ZipFile(folder / "qa.gcode.3mf") as z:
            (plate,) = ET.fromstring(z.read("Metadata/slice_info.config")).findall(
                "plate"
            )
            meta = {e.get("key"): e.get("value") for e in plate.findall("metadata")}
            if 0 <= float(meta["first_layer_time"]) < float(meta["prediction"]):
                return
    raise RuntimeError("Studio did not export a valid first-layer time")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "full")
    ap.add_argument("--stls", type=Path, default=ROOT / "stl")
    ap.add_argument("--source", type=Path, default=SOURCE)
    ap.add_argument("--slicer", type=Path)
    ap.add_argument("--keep", type=Path)
    args = ap.parse_args()
    project = generate(args.out, args.stls, args.source)
    print(project, flush=True)
    if not args.slicer:
        return
    with tempfile.TemporaryDirectory() as tmp:
        folder = args.keep or Path(tmp)
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(project.parent / "layout.json", folder / "layout.json")
        _export(args.slicer, project, folder, Path(tmp))
        print("Slice ready", folder, flush=True)
        report = verify(project, folder, args.stls, args.source)
        shutil.copyfile(folder / "qa.gcode.3mf", project.with_suffix(".gcode.3mf"))
        (project.parent / "verification.json").write_text(
            json.dumps(report, indent=2) + "\n"
        )
        print(report["projected_spacing"], report["total_g"], report["flush_g"])


if __name__ == "__main__":
    main()
