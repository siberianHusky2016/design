"""Build editable single-color A1 projects, with optional local Studio verification."""

import argparse
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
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
from .. import plates as compact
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
SHARED = {
    name: replace(plate, name=plate.name.removeprefix("Blue-03-"))
    for name, plate in JOBS.items()
    if name != "lobes"
}
SHARED["upgrade"] = replace(
    SHARED["grip"], name="S12-Loop-A1", rows=((2,),), support=False
)


def size_id(spec):
    return f"{spec.label}-{spec.size.replace('.', '0')}"


def lobe_plate(spec):
    return replace(JOBS["lobes"], name=f"{size_id(spec)}-S12-Lobes-A1", color=spec.key)


def write_parts():
    return _parts(OUT, {**model.designs(), **model.samples()}, JOBS)


def _parts(output, designs, jobs):
    folder = output / "stl"
    folder.mkdir(exist_ok=True, parents=True)
    parts = {}
    inventory = {}
    for key, p in designs.items():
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
    # A loop-only replacement uses the very same STL as the Grip plate.
    numbers = [
        n
        for name, job in jobs.items()
        if name != "upgrade"
        for row in job.rows
        for n in row
    ]
    assert set(numbers) == parts.keys()
    assert all(numbers.count(n) == info["qty"] for n, (_, info, _) in parts.items())
    (output / "parts.json").write_text(json.dumps(inventory, indent=2) + "\n")
    return parts


def project(name, parts, *, output=OUT, plate=None):
    if plate is None:
        plate = JOBS[name]
    dest = output / "plates"
    dest.mkdir(exist_ok=True, parents=True)
    if name == "lobes" and plate.color != "blue":
        # Study 11 already maps Red to A1 Basic PETG and Orange to Basic PLA.
        # This manifest is relative to plates/, unlike the Study 11 index.
        job = compact.generate(plate, parts, dest)
        job["file"] = Path(job["file"]).name
        job.pop("source")
        for obj in job["objects"]:
            obj.pop("source")
    else:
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
    if plate.support or name == "upgrade":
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
    (job["material"],) = cfg["filament_type"]
    assert job["material"] == ("PLA" if plate.color == "orange" else "PETG")
    assert cfg["filament_colour"] == [compact.COLORS[plate.color]]
    assert cfg["filament_settings_id"] == [f"Bambu {job['material']} Basic @BBL A1"]
    return job


def slice_job(slicer, name, job, *, output=OUT):
    path = output / "plates" / job["file"]
    assert sha256(path.read_bytes()).hexdigest() == job["sha256"]
    folder = output / "slices" / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "job.json").write_text(json.dumps(job, indent=2) + "\n")
    with tempfile.TemporaryDirectory() as scratch:
        try:
            pin_plate._export(slicer, path, folder, Path(scratch))
        except RuntimeError as exc:
            if str(exc) != "Studio did not export a valid first-layer time":
                raise
            # Studio can emit an uninitialized first_layer_time even after
            # the standard retries. Export again from an identical project
            # under a fresh basename. Never patch machine instructions.
            retry = Path(scratch) / f"{Path(scratch).name}-{name}.3mf"
            retry.write_bytes(path.read_bytes())
            pin_plate._export(slicer, retry, folder, Path(scratch))
    data = json.loads((folder / "result.json").read_text())
    (result,) = data["sliced_plates"]
    assert data["return_code"] == 0 and not result["warning_message"]
    assert result["filament_change_times"] == 0
    cfg = json.loads((folder / "effective.json").read_text())
    assert (
        cfg["filament_type"] == [job["material"]]
        and cfg["printer_model"] == "Bambu Lab A1"
    )
    assert cfg["filament_colour"] == [compact.COLORS[job["color"]]]
    ref = compact.PLA if job["material"] == "PLA" else base.settings(JOBS["frame"])
    for key in ("filament_settings_id", "textured_plate_temp", "nozzle_temperature"):
        assert cfg[key] == ref[key], (name, key, cfg[key], ref[key])
    assert float(cfg["layer_height"]) == job["layer_mm"]
    assert float(cfg["brim_width"]) == job["brim_mm"]
    assert (cfg["enable_support"] == "1") == job["supports"]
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
    support = 0.0
    brim = False
    for _, feature, _, _, _, e in base.paths(folder / "plate_1.gcode"):
        if feature.startswith("Support"):
            support += e
        if feature == "Brim":
            brim = True
    assert brim == bool(job["brim_mm"]), (name, "brim", brim)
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


def _build(output, designs, jobs):
    parts = _parts(output, designs, jobs)
    return {
        name: project(name, parts, output=output, plate=plate)
        for name, plate in jobs.items()
    }


def _finish(trees, slicer):
    if slicer:
        with ThreadPoolExecutor(3) as pool:
            slices = [
                pool.submit(slice_job, Path(slicer), name, job, output=folder)
                for folder, jobs in trees.items()
                for name, job in jobs.items()
            ]
            for future in slices:
                future.result()
    for folder, jobs in trees.items():
        if slicer and "upgrade" in jobs:
            from . import upgrade

            jobs["upgrade"]["checks"] = upgrade.inspect(output=folder)
            (folder / "slices/upgrade/job.json").write_text(
                json.dumps(jobs["upgrade"], indent=2) + "\n"
            )
        (folder / "jobs.json").write_text(json.dumps(jobs, indent=2) + "\n")


def _common_signature(parts):
    """Check colors, quantities, poses and full CAD meshes before sharing a plate."""
    return {key: model.signature(p) for key, p in parts.items()}


def run_family(output, specs, slicer=None):
    """Export ten common pieces once, then four lobes per requested size."""
    output = Path(output)
    trees = {}
    common = None
    for spec in specs:
        parts = model.designs(spec)
        assert {int(k[:2]) for k in parts} == model.SHARED | model.SIZED
        lobes = {k: v for k, v in parts.items() if int(k[:2]) in model.SIZED}
        rest = {k: v for k, v in parts.items() if int(k[:2]) in model.SHARED}
        assert sum(p.qty for p in rest.values()) == 10
        assert sum(p.qty for p in lobes.values()) == 4
        if common is None:
            common = _common_signature(rest)
            shared = output / "shared"
            trees[shared] = _build(shared, {**rest, **model.samples()}, SHARED)
        else:
            assert _common_signature(rest) == common, (
                spec.key,
                "shared geometry differs",
            )
        root = output / spec.key
        assert root not in trees, spec.key
        trees[root] = _build(root, lobes, {"lobes": lobe_plate(spec)})
    if not trees:
        raise ValueError("Select at least one cam size.")
    _finish(trees, slicer)
    return {root.name: jobs for root, jobs in trees.items()}


def run(slicer):
    jobs = _build(OUT, {**model.designs(), **model.samples()}, JOBS)
    _finish({OUT: jobs}, slicer)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--family", type=Path, help="Build all sizes under this folder")
    ap.add_argument(
        "--slicer", type=Path, help="Studio wrapper taking PROJECT and OUTPUT_DIR"
    )
    args = ap.parse_args()
    if args.family:
        from .specs import SIZES

        run_family(args.family, SIZES.values(), args.slicer)
    else:
        run(args.slicer)
