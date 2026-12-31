"""Build editable single-color A1 projects, with optional local Studio verification."""

import argparse
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import trimesh as tm

from design.components.printing import bambu
from design.core.geometry import mesh_of

from ... import plates as base
from .. import pin_plate
from . import model, protector

OUT = model.OUT
JOBS = {
    "fit": base.Plate("Blue-03-S12-Fit-A1", "black", ((21, 22),), 0.10, 3, True, True),
    "frame": base.Plate(
        "Blue-03-S12-Frame-A1", "white", ((1, 8, 8, 8, 8),), 0.10, 3, True, True
    ),
    "lobes": base.Plate(
        "Blue-03-S12-Lobes-A1", "blue", ((6, 6), (7, 7)), 0.10, 3, False, True
    ),
    "grip": base.Plate(
        "Blue-03-S12-Grip-A1", "black", ((2, 5, 11, 12),), 0.10, 3, True, True
    ),
    "guard": base.Plate("Blue-03-S12-Guard-A1", "black", ((13,),)),
}
SUPPORT = {1, 5, 21}


def write_parts():
    folder = OUT / "stl"
    folder.mkdir(exist_ok=True, parents=True)
    parts = {}
    inventory = {}
    for key, p in {**model.designs(), **model.samples()}.items():
        n = int(key[:2])
        shape = mesh_of(p.solid.rotate(p.bed))
        shape.apply_translation(-shape.bounds[0])
        path = folder / f"{key}_x{p.qty}.stl"
        # Remove vertices that coincide only after binary STL quantization.
        clean = tm.load_mesh(BytesIO(shape.export(file_type="stl")), file_type="stl")
        clean.update_faces(
            (np.diff(np.sort(clean.faces, axis=1), axis=1) != 0).all(axis=1)
        )
        clean.remove_unreferenced_vertices()
        clean.export(path)
        part = tm.load_mesh(path)
        assert part.is_volume and part.is_watertight and part.body_count == 1, key
        assert (
            abs(part.volume - shape.volume) < 0.01
            and part.euler_number == shape.euler_number
        )
        desc = {
            "color": p.color,
            "qty": p.qty,
            "size_mm": part.extents.round(4).tolist(),
            "volume_mm3": round(float(part.volume), 3),
            "sample": n >= 21,
        }
        inventory[path.name] = desc
        parts[n] = path, desc, part
    numbers = [n for job in JOBS.values() for row in job.rows for n in row]
    assert set(numbers) == parts.keys()
    assert all(numbers.count(n) == info["qty"] for n, (_, info, _) in parts.items())
    (OUT / "parts.json").write_text(json.dumps(inventory, indent=2) + "\n")
    return parts


def project(name, parts):
    plate = JOBS[name]
    dest = OUT / "plates"
    dest.mkdir(exist_ok=True)
    job = base.generate(plate, parts, dest)
    path = dest / job["file"]
    with ZipFile(path) as z:
        files = {k: z.read(k) for k in z.namelist()}
    cfg = json.loads(files[bambu.SETTINGS])
    settings = ET.fromstring(files[bambu.MODEL_SETTINGS])
    edits = {
        "brim_object_gap": 0.10,
        "initial_layer_speed": 12,
        "initial_layer_infill_speed": 15,
    }
    if name == "guard":
        edits = protector.settings()
    if name in ("frame", "fit"):
        # Shallow conventional supports give the long, narrow rail a continuous
        # interface. The guide rests directly on the bed. Keep the bores open.
        edits.update(
            support_type="normal(auto)",
            support_style="snug",
            support_threshold_angle=35,
            support_interface_top_layers=3,
            support_interface_spacing=0.14,
            support_top_z_distance=0.20,
            support_base_pattern_spacing=1.6,
            support_expansion=0.80,
            support_object_xy_distance=0.38,
        )
    if plate.support:
        for obj in settings.findall("object"):
            n = int(bambu.values(obj)["name"][:2])
            bambu.set_value(obj, "enable_support", str(int(n in SUPPORT)))
            if n in (2, 22):
                # Bridge across the narrow socket instead of along the collar.
                bambu.set_value(obj, "bridge_angle", "180")
        files[bambu.MODEL_SETTINGS] = ET.tostring(
            settings, encoding="utf-8", xml_declaration=True
        )
    for k, v in edits.items():
        cfg[k] = [str(v)] if isinstance(cfg[k], list) else str(v)
    edit = cfg["different_settings_to_system"]
    edit[0] = ";".join(sorted(set(edit[0].split(";")).union(edits)))
    files[bambu.SETTINGS] = json.dumps(cfg, sort_keys=True, ensure_ascii=False)
    bambu.archive(path, files)
    job["sha256"] = sha256(path.read_bytes()).hexdigest()
    job["material"] = "PETG"
    return job


def slice_job(slicer, name, job):
    path = OUT / "plates" / job["file"]
    folder = OUT / "slices" / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "job.json").write_text(json.dumps(job, indent=2) + "\n")
    with tempfile.TemporaryDirectory() as scratch:
        pin_plate._export(slicer, path, folder, Path(scratch))
    data = json.loads((folder / "result.json").read_text())
    (result,) = data["sliced_plates"]
    assert data["return_code"] == 0 and not result["warning_message"]
    assert result["filament_change_times"] == 0
    cfg = json.loads((folder / "effective.json").read_text())
    assert cfg["filament_type"] == ["PETG"] and cfg["printer_model"] == "Bambu Lab A1"
    assert (
        cfg["nozzle_diameter"] == ["0.4"]
        and cfg["curr_bed_type"] == "Textured PEI Plate"
    )
    for original, actual in zip(job["objects"], result["objects"], strict=True):
        assert (
            original["object"] == actual["name"]
            and original["faces"] == actual["triangle_count"]
        )
        assert np.allclose(
            original["center"],
            [
                actual["bbox"][a] + actual["bbox"][w] / 2
                for a, w in (("x", "width"), ("y", "depth"))
            ],
            atol=0.01,
        )
    seconds = result["total_predication"]
    (material,) = result["filaments"]
    with ZipFile(folder / "qa.gcode.3mf") as z:
        assert z.testzip() is None
        assert (
            z.read("Metadata/plate_1.gcode") == (folder / "plate_1.gcode").read_bytes()
        )
        plate = ET.fromstring(z.read("Metadata/slice_info.config")).find("plate")
        meta = bambu.values(plate)
        assert (
            meta["outside"] == "false"
            and meta["support_used"] == str(job["supports"]).lower()
        )
        assert all(obj.get("skipped") == "false" for obj in plate.findall("object"))
    # Studio rolls same-spool support into main_used_g. Integrate relative
    # extrusion per feature so that this setup never reports zero support.
    mass_per_mm = (
        np.pi
        * (float(cfg["filament_diameter"][0]) / 2) ** 2
        * float(cfg["filament_density"][0])
        / 1000
    )
    support = sum(
        e
        for _, feature, _, _, _, e in base.paths(folder / "plate_1.gcode")
        if feature.startswith("Support")
    )
    assert (support > 0) == job["supports"]
    job.update(
        seconds=round(seconds),
        grams=round(material["total_used_g"], 3),
        support_g=round(mass_per_mm * support, 3),
        gcode_sha256=sha256((folder / "plate_1.gcode").read_bytes()).hexdigest(),
    )
    (folder / "job.json").write_text(json.dumps(job, indent=2) + "\n")
    print(name, job["seconds"], "seconds", job["grams"], "g", flush=True)
    return job


def run(slicer):
    parts = write_parts()
    jobs = {key: project(key, parts) for key in JOBS}
    if slicer:
        with ThreadPoolExecutor(3) as pool:
            slices = [
                pool.submit(slice_job, slicer, key, job) for key, job in jobs.items()
            ]
            for future in slices:
                future.result()
    (OUT / "jobs.json").write_text(json.dumps(jobs, indent=2) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--slicer", type=Path, help="Studio wrapper taking PROJECT and OUTPUT_DIR"
    )
    run(ap.parse_args().slicer)
