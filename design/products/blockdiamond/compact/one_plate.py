"""Build a single sequential A1 plate from the verified Blue .3 screwless kit."""

import argparse
import json
import shutil
import tempfile
from hashlib import sha256
from io import BytesIO
from itertools import combinations
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import shapely as sh

from design.components.printing import bambu as bp
from design.components.printing.profiles import a1_petg, add_third_slot

from .. import plates as base
from . import print_axle as snap

ROOT = snap.OUT.parent / "one-plate"
TITLE = "B4-Blue-03-Screwless-One-Plate-A1"
SOURCE = snap.OUT / "B4-Blue-03-Screwless-A1.zip"
C = bp.CORE
PALETTE = ["#1555B4", "#252932", "#E9EDF3"]
# Directional volumes from the MildCountry Bambu PETG Basic profile in Blue/Black/White order.
FLUSH = ["0", "201", "570", "382", "0", "576", "272", "121", "0"]


def profile(src):
    # Use three identical material presets, preserving the A1 machine's axis arrays.
    cfg = a1_petg()
    add_third_slot(cfg)
    for k, v in src.items():
        if k in (
            "filament_colour",
            "extruder_colour",
            "default_filament_colour",
            "different_settings_to_system",
            "inherits_group",
            "flush_volumes_matrix",
            "filament_self_index",
        ):
            continue
        if (
            isinstance(cfg.get(k), list)
            and isinstance(v, list)
            and len(cfg[k]) != len(v)
        ):
            continue
        cfg[k] = v
    changes = {
        "print_sequence": "by object",
        "enable_prime_tower": "0",
        "flush_into_support": "0",
        "flush_into_infill": "0",
        "flush_into_objects": "0",
        "support_filament": "0",
        "support_interface_filament": "0",
    }
    cfg.update(
        changes,
        filament_colour=PALETTE,
        default_filament_colour=PALETTE,
        extruder_colour=PALETTE[:1],
        flush_volumes_matrix=FLUSH,
    )
    cfg["different_settings_to_system"][0] = ";".join(
        sorted(set(src["different_settings_to_system"][0].split(";")).union(changes))
    )
    return cfg


def layout():
    # The original per-part top layers become shared Z steps in a group.
    # 0.20 + 32 x 0.09 reaches the 3.08 mm axle. 0.20 + 28 x 0.095
    # reaches the 2.86 mm spacer without increasing axial stack thickness.
    bush = [
        (n, x, y, 0)
        for n, y in [(8, 11.75), (9, 28.85), (10, 45.95)]
        for x in (187, 204.2, 221.4, 238.6)
    ]
    blue = [
        (6, 22.5, 195, 0),
        (6, 61, 195, 0),
        (7, 22.5, 233.5, 0),
        (7, 61, 233.5, 0),
        (3, 91.5, 214, 0),
    ]
    black = [
        (2, 29, 51, 0),
        (24, 62, 27, 0),
        (24, 76, 27, 0),
        (20, 91.25, 22, 0),
        (25, 69, 60, 0),
        (25, 69, 78.5, 0),
        (21, 91, 58, 0),
        (4, 91.5, 83.5, 0),
        (4, 61, 95, 0),
    ]
    return [
        ("Blue lobes and guide", 1, 1, blue, {}),
        (
            "Black loop and axles",
            2,
            4,
            black,
            {"brim_object_gap": "0.10", "layer_height": "0.09"},
        ),
        (
            "Black trigger and spiral",
            2,
            5,
            [(5, 203, 234, 90), (13, 245, 234.5, 90)],
            {"brim_type": "no_brim", "brim_width": "0"},
        ),
        ("White bushings and spacers", 3, 2, bush, {"layer_height": "0.095"}),
        ("White upright rail", 3, 3, [(1, 213, 135.35, 0)], {}),
    ]


def mats(path):
    inventory = {}
    profiles = {}
    with ZipFile(path) as src:
        manifest = json.loads(src.read("projects.json"))
        for i, job in enumerate(manifest, 1):
            data = src.read(job["file"])
            assert sha256(data).hexdigest() == job["sha256"]
            z = ZipFile(BytesIO(data))
            model = ET.fromstring(z.read(bp.MODEL))
            settings = ET.fromstring(z.read(bp.MODEL_SETTINGS))
            profiles[i] = json.loads(z.read(bp.SETTINGS))
            leaves = {
                obj.get("id"): obj
                for obj in model.find(C + "resources")
                if obj.find(C + "mesh") is not None
            }
            for group in settings.findall("object"):
                part = group.find("part")
                leaf = leaves[part.get("id")]
                name = leaf.get("name")
                points = np.array(
                    [
                        [float(v.get(k)) for k in "xyz"]
                        for v in leaf.find(C + "mesh/" + C + "vertices")
                    ]
                )
                assert np.allclose((points.min(0) + points.max(0)) / 2, 0, atol=0.0001)
                inventory.setdefault(int(name[:2]), []).append(
                    (i, name, points, leaf, group)
                )
        assert sum(map(len, inventory.values())) == 29
    return inventory, profiles


def transform(angle, xyz):
    return " ".join(f"{k:.7f}" for k in [*rotation(angle).ravel(), *xyz])


def rotation(angle):
    return np.linalg.matrix_power(
        np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]), angle // 90
    )


SETTINGS = [
    "layer_height",
    "brim_type",
    "brim_width",
    "brim_object_gap",
    "enable_support",
    "elefant_foot_compensation",
    "wall_loops",
    "outer_wall_speed",
    "inner_wall_speed",
    "bridge_speed",
    "sparse_infill_pattern",
    "bottom_shell_layers",
    "top_shell_layers",
    "seam_position",
]


def opt(cfg, keys):
    return {k: cfg[k][0] if isinstance(cfg[k], list) else cfg[k] for k in keys}


def generate(folder, path=SOURCE):
    inventory, profiles = mats(path)
    cfg = profile(profiles[1])
    folder.mkdir(parents=True, exist_ok=True)
    files = bp.project_files([("B4", "#1555B4", [])], TITLE, profile=cfg)
    ET.register_namespace("", C[1:-1])
    root = ET.fromstring(files[bp.MODEL])
    root.set("xmlns:BambuStudio", "http://schemas.bambulab.com/package/2021")
    root.find(
        f"{C}metadata[@name='Description']"
    ).text = "B4 Blue .3 screwless. Keep the five groups in order and print the tall rail last. Tabletop souvenir only. Never use for climbing."
    res = root.find(C + "resources")
    bases = res.find(C + "basematerials")
    bases.clear()
    bases.set("id", "1")
    for name, color in zip(["Blue", "Black", "White"], PALETTE, strict=True):
        ET.SubElement(bases, C + "base", name=name, displaycolor=color + "FF")
    build = root.find(C + "build")
    config = ET.Element("config")
    plate = ET.Element("plate")
    bp.metadata(
        plate, plater_id=1, plater_name="Blue .3 - complete cam", locked="false"
    )
    serial = 0
    report = []
    hulls = []
    for idx, (title, slot, source, positions, custom) in enumerate(layout(), 1):
        title = f"{idx} - {title}"
        center = np.mean([(x, y, 0) for n, x, y, t in positions], axis=0)
        item = str(100 + idx)
        group = ET.Element(C + "object", id=item, name=title, type="model")
        refs = ET.SubElement(group, C + "components")
        ET.SubElement(
            build, C + "item", objectid=item, transform=bp.translation(center)
        )
        record = ET.SubElement(config, "object", id=item)
        opts = opt(profiles[source], SETTINGS)
        opts.update(custom)
        bp.metadata(record, name=title, extruder=slot, **opts)
        bp.metadata(
            ET.SubElement(plate, "model_instance"),
            object_id=item,
            instance_id=0,
            identify_id=idx,
        )
        parts = []
        polys = []
        for n, x, y, turn in positions:
            i, name, points, leaf, orig = inventory[n].pop(0)
            assert profiles[i]["filament_colour"][0].upper() == PALETTE[slot - 1]
            xyz = np.array([x, y, -points[:, 2].min()])
            v = points @ rotation(turn) + xyz
            poly = sh.MultiPoint(v[:, :2]).convex_hull
            # The trigger needs supports but the moving spiral beside it must
            # remain clear. Keep the trigger's original painted regions.
            if n == 13:
                for face in leaf.iter(C + "triangle"):
                    face.set("paint_supports", "8")
            serial += 1
            key = str(serial + 1)
            leaf.set("id", key)
            leaf.set("pindex", str(slot - 1))
            res.append(leaf)
            ET.SubElement(
                refs,
                C + "component",
                objectid=key,
                transform=transform(turn, xyz - center),
            )
            part = orig.find("part")
            part.set("id", key)
            bp.set_value(part, "extruder", slot)
            for k, u in bp.values(orig).items():
                if k not in ("name", "extruder", "brim_object_gap", "enable_support"):
                    bp.set_value(part, k, u)
            if i != source:
                for k, u in opt(profiles[i], SETTINGS).items():
                    if opts[k] != u and k not in (
                        "layer_height",
                        "brim_type",
                        "brim_width",
                        "brim_object_gap",
                        "enable_support",
                    ):
                        bp.set_value(part, k, u)
            record.append(part)
            parts.append(
                {
                    "name": name,
                    "x": x,
                    "y": y,
                    "rotation": turn,
                    "height": round(float(v[:, 2].max()), 5),
                    "job": i,
                    "bounds": poly.bounds,
                }
            )
            polys.append(poly)
        hull = sh.union_all(polys).convex_hull.buffer(float(opts["brim_width"]))
        hulls.append(hull)
        gap = min((a.distance(b) for a, b in combinations(polys, 2)), default=None)
        report.append(
            {
                "id": idx,
                "title": title,
                "bounds": hull.bounds,
                "slot": slot,
                "part_gap": gap,
                "parts": parts,
                "settings": opts,
            }
        )
        res.append(group)
    assert not any(inventory.values())
    config.append(plate)
    distances = [
        (i + 1, j + 1, round(a.distance(b), 3))
        for (i, a), (j, b) in combinations(enumerate(hulls), 2)
    ]
    assert min(gap for _, _, gap in distances) > float(
        cfg["extruder_clearance_max_radius"]
    )
    assert min(row["part_gap"] for row in report if row["part_gap"] is not None) > 10
    assert all(
        max(p["height"] for p in row["parts"])
        < float(cfg["extruder_clearance_height_to_rod"])
        for row in report[:-1]
    )
    assert all(sh.box(0, 0, 256, 256).contains(h) for h in hulls)
    files[bp.MODEL] = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    files[bp.MODEL_SETTINGS] = ET.tostring(
        config, encoding="utf-8", xml_declaration=True
    )
    files[bp.SETTINGS] = json.dumps(cfg, sort_keys=True, ensure_ascii=False)
    dest = folder / (TITLE + ".3mf")
    bp.archive(dest, files)
    (folder / "layout.json").write_text(
        json.dumps({"groups": report, "distances": distances}, indent=2)
    )
    print("Gaps:", distances, "internal:", [x["part_gap"] for x in report], flush=True)
    return dest


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--slice-env", type=Path)
    p.add_argument("--out", type=Path, default=ROOT)
    args = p.parse_args()
    project = generate(args.out.resolve())
    if args.slice_env:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            try:
                data = base.invoke(project, d, args.slice_env.resolve())
                print(
                    data["total_predication"],
                    data["filament_change_times"],
                    data["filaments"],
                    data["warning_message"],
                )
            finally:
                for f in d.iterdir():
                    if f.is_file():
                        shutil.copyfile(f, project.parent / f.name)
