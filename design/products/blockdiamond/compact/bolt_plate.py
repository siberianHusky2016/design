"""Blue .3 A1 plate with printed axles and a bolted thumb-spring heel.

Run after generating the standard compact screwless kit and bolt-loop STLs.
Only parts 02 and 20 change. The cross screw and nut replace printed key 21.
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
import trimesh as tm

from design.components.printing import bambu as bp

from .. import plates as base
from . import cam, one_plate
from . import one_plate_checks as check

FOLDER = cam.OUT.parent / "bolt-loop"
OUT = FOLDER / "full"
TITLE = "B4-Blue-03-Bolt-Loop-One-Plate-A1"
C = bp.CORE
REPLACEMENTS = {2: "02_bolt_loop", 20: "20_bolt_leaf"}


def _read_mesh(stem, stls):
    obj = tm.load_mesh(stls / (stem + "_x1.stl"))
    assert obj.is_volume and obj.is_watertight and obj.body_count == 1
    assert abs(obj.bounds[0, 2]) < 1e-5
    return obj


def generate(out=OUT, stls=FOLDER / "stl"):
    """Reuse the five checked groups and all per-volume settings and support paint."""
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch:
        original = one_plate.generate(Path(scratch))
        layout = json.loads((original.parent / "layout.json").read_text())
        with ZipFile(original) as z:
            files = {k: z.read(k) for k in z.namelist()}
    ET.register_namespace("", C[1:-1])
    model = ET.fromstring(files[bp.MODEL])
    model.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    model.find(f"{C}metadata[@name='Title']").text = TITLE
    model.find(f"{C}metadata[@name='Description']").text = (
        "Blue .3 with printed axles. Fit one #6-32 x 3/8 in round-head screw and hex nut "
        "to the thumb loop. Preserve all five groups in order. Tabletop toy only."
    )
    config = ET.fromstring(files[bp.MODEL_SETTINGS])
    bp.set_value(config.find("plate"), "plater_name", "Blue .3 - bolt loop")
    group = config.findall("object")[1]
    assert bp.values(group)["layer_height"] == "0.09"
    record = layout["groups"][1]
    res = model.find(C + "resources")
    node = res.find(f"{C}object[@id='{group.get('id')}']")
    refs = node.find(C + "components")
    reference = {ob.get("objectid"): ob for ob in refs}
    originals = {obj["name"]: obj for obj in record["parts"]}
    changed = []
    for part in group.findall("part"):
        id_ = part.get("id")
        leaf = res.find(f"{C}object[@id='{id_}']")
        name = leaf.get("name")
        number = int(name[:2])
        if number not in (*REPLACEMENTS, 21):
            continue
        loc = originals[name]
        ref = reference[id_]
        changed.append(number)
        if number == 21:
            refs.remove(ref)
            res.remove(leaf)
            group.remove(part)
            record["parts"].remove(loc)
            continue
        if number == 2:
            # Keep the pocket roofs anchored without altering the thin snap axles.
            bp.set_value(part, "sparse_infill_density", "35%")
            bp.set_value(part, "bridge_angle", "45")
        stem = REPLACEMENTS[number]
        obj = _read_mesh(stem, stls)
        name = stem + "-1"
        leaf.set("name", name)
        bp.set_value(part, "name", name)
        # The part's local origin is its box center. Compensate a different
        # thickness here so the underside stays on the bed.
        height = float(obj.extents[2])
        transform = check._matrix(ref)
        assert np.allclose(transform[:3, :3], np.eye(3))
        transform[2, 3] = height / 2
        ref.set("transform", bp.translation(transform[:3, 3]))
        axis = obj.bounds.mean(axis=0)
        m = leaf.find(C + "mesh")
        m.clear()
        vv = ET.SubElement(m, C + "vertices")
        for x, y, z in obj.vertices - axis:
            ET.SubElement(vv, C + "vertex", x=f"{x:.7f}", y=f"{y:.7f}", z=f"{z:.7f}")
        ff = ET.SubElement(m, C + "triangles")
        for x, y, z in obj.faces:
            ET.SubElement(ff, C + "triangle", v1=str(x), v2=str(y), v3=str(z))
        loc.update(
            name=name,
            height=round(height, 5),
            bounds=(obj.bounds[:, :2] - axis[:2] + [loc["x"], loc["y"]])
            .ravel()
            .tolist(),
        )
    assert sorted(changed) == [2, 20, 21] and len(refs) == 8
    files[bp.MODEL] = ET.tostring(model, encoding="utf-8", xml_declaration=True)
    files[bp.MODEL_SETTINGS] = ET.tostring(
        config, encoding="utf-8", xml_declaration=True
    )
    project = out / (TITLE + ".3mf")
    bp.archive(project, files)
    objects = check._read(project)
    actual = []
    for g in layout["groups"]:
        polys = [
            sh.MultiPoint(objects[q["name"]].mesh.vertices[:, :2]).convex_hull
            for q in g["parts"]
        ]
        region = sh.union_all(polys).convex_hull.buffer(
            float(g["settings"]["brim_width"])
        )
        g["bounds"] = region.bounds
        g["part_gap"] = min(
            (v.distance(w) for v, w in combinations(polys, 2)), default=None
        )
        assert g["part_gap"] is None or g["part_gap"] > 10
        actual.append(region)
    layout["distances"] = [
        (i + 1, j + 1, round(v.distance(w), 3))
        for (i, v), (j, w) in combinations(enumerate(actual), 2)
    ]
    assert min(z for _, _, z in layout["distances"]) > 73
    (out / "layout.json").write_text(json.dumps(layout, indent=2))
    return project


def verify(project, stls, folder):
    ref = check._source(one_plate.SOURCE)
    parts = check._read(project)
    # The first six source jobs contain the 26 parts that do not change.
    ref = {k: v for k, v in ref.items() if v.job != 7}
    assert len(ref) == 26
    for stem in REPLACEMENTS.values():
        part = parts[stem + "-1"]
        shape = _read_mesh(stem, stls)
        shape.apply_translation(np.r_[part.center - shape.bounds.mean(axis=0)[:2], 0])
        assert int(part.settings["extruder"]) == 2
        if part.number == 2:
            assert part.settings["sparse_infill_density"] == "35%"
            assert part.settings["bridge_angle"] == "45"
        else:
            assert part.settings["bridge_angle"] == "0"
        assert np.allclose(shape.vertices, part.mesh.vertices, atol=1e-5, rtol=0)
        ref[part.name] = replace(part, mesh=shape, job=7)
    assert parts.keys() == ref.keys() and len(parts) == 28
    assert {p.name for p in parts.values() if p.settings["bridge_angle"] == "45"} == {
        "02_bolt_loop-1"
    }
    cfg = json.loads((folder / "effective.json").read_text())
    [plate] = json.loads((folder / "result.json").read_text())["sliced_plates"]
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
        not plate["warning_message"]
        and plate["filament_change_times"] == 2
        and not plate["layer_filament_change"]
    )
    group_names = list(dict.fromkeys(p.group for p in parts.values()))
    assert [obj["name"] for obj in plate["objects"]] == group_names
    assert next(x.group for x in parts.values() if x.number == 1) == group_names[-1]
    assert all(
        o["bbox"]["height"] < float(cfg["extruder_clearance_height_to_rod"])
        for o in plate["objects"][:-1]
    )
    gc = folder / "plate_1.gcode"
    with gc.open() as stream:
        order = [
            int(key)
            for key, _ in groupby(
                line.split(":")[-1].strip()
                for line in stream
                if line.startswith("; OBJECT_ID: ")
            )
        ]
    assert order == list(range(1, 6))
    rows = list(base.paths(gc))
    by_job, summary, gaps = check._recover(parts, ref, rows)
    assert gaps["group_gap_mm"] >= float(cfg["extruder_clearance_max_radius"])
    assert gaps["part_gap_mm"] >= 4
    # The original job 7 key probes apply only to the plastic slide-key version.
    del by_job[7]
    features = check._features(ref, by_job)
    assert all(b["first_layer_islands"] == 1 for b in features["snap"]["bed"].values())
    materials = plate["filaments"]
    assert len(materials) == 3 and len(set(cfg["filament_density"])) == 1
    assert len(set(cfg["filament_diameter"])) == 1
    grams_per_mm = (
        math.pi
        * (float(cfg["filament_diameter"][0]) / 2) ** 2
        * float(cfg["filament_density"][0])
        / 1000
    )
    weight = Counter()
    for _, kind, _, _, _, e in rows:
        weight[kind] += e * grams_per_mm
    return {
        "project_sha256": sha256(project.read_bytes()).hexdigest(),
        "scope": "Original 26 meshes plus two new latch STLs. Group spacing, order, support, printed head, stem and spiral checked in Studio paths. No physical fit or strength test.",
        "seconds": plate["total_predication"],
        "total_g": sum(v["total_used_g"] for v in materials),
        "changes": plate["filament_change_times"],
        "flush_g": sum(v["total_used_g"] - v["main_used_g"] for v in materials),
        "support_g": sum(v for k, v in weight.items() if k.startswith("Support")),
        "brim_g": weight["Brim"],
        "groups": group_names,
        "parts": summary,
        "projected_spacing": gaps,
        "features": features,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--stls", type=Path, default=FOLDER / "stl")
    parser.add_argument("--slice-env", type=Path)
    parser.add_argument("--keep", type=Path)
    args = parser.parse_args()
    project = generate(args.out, args.stls)
    if args.slice_env:
        with tempfile.TemporaryDirectory() as scratch:
            d = Path(scratch)
            result = base.invoke(project.resolve(), d, args.slice_env.resolve())
            if args.keep:
                args.keep.mkdir(exist_ok=True, parents=True)
                for fn in ("result.json", "effective.json", "plate_1.gcode"):
                    shutil.copyfile(d / fn, args.keep / fn)
                shutil.copyfile(
                    project.parent / "layout.json", args.keep / "layout.json"
                )
            print(
                project,
                result["total_predication"],
                result["filament_change_times"],
                flush=True,
            )
            stats = verify(project, args.stls, d)
            (project.parent / "verification.json").write_text(
                json.dumps(stats, indent=2) + "\n"
            )
            print(stats["projected_spacing"], stats["total_g"], stats["flush_g"])
