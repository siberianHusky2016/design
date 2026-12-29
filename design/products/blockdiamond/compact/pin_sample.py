"""One-spool A1 test of the serviceable guide before printing the full cam."""

import argparse
import json
import shutil
import tempfile
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np

from design.components.printing import bambu as bp
from design.core.geometry import mesh_of

from .. import model as m
from .. import plates as base
from . import one_plate, pin_plate
from . import one_plate_checks as check
from . import snap_guide as j

TITLE = "B4-Snap-Guide-Fit-A1"


def coupon():
    # Start on the same 0.20 mm stem layer grid. This integral foot
    # holds the test rail upright without changing the guide seat.
    g = (
        j.rail()
        .trim_by_plane((0, -1, 0), j.SAMPLE_START)
        .trim_by_plane((0, 1, 0), -j.SAMPLE_END)
    )
    return g + m.rail(m.rr(9, 10, 1.5), j.SAMPLE_START, j.SAMPLE_START + 2)


def build():
    path = j.OUT / "fit"
    path.mkdir(parents=True, exist_ok=True)
    source = check._read(j.OUT / "full" / (pin_plate.TITLE + ".3mf"))
    records = []
    cfg = base.settings(base.Plate(TITLE, "black", (), 0.1, 3, slow=True))
    cfg.update(print_sequence="by object")
    bodies = []
    for name, x, y in [
        ("03_snap_guide-1", 61, 174),
        ("04_snap_pin-1", 61, 61),
        ("04_snap_pin-2", 182, 61),
        ("01_snap_rail-1", 182, 174),
    ]:
        part = source[name]
        if part.number == 1:
            name = "01_sample_rail-1"
            obj = mesh_of(coupon().rotate((-90, 0, 0)))
        else:
            obj = part.mesh.copy()
        obj.apply_translation(
            [x, y, 0] - np.r_[obj.bounds.mean(axis=0)[:2], obj.bounds[0, 2]]
        )
        bodies.append((name, obj))
        rec = {
            "name": name,
            "x": x,
            "y": y,
            "rotation": 0,
            "height": float(obj.extents[2]),
            "bounds": obj.bounds[:, :2].ravel().tolist(),
        }
        if part.number == 1:
            rec["station_start"] = j.SAMPLE_START
        records.append({"title": name, "parts": [rec]})
    files = bp.project_files([(TITLE, m.COLORS["black"], bodies)], TITLE, profile=cfg)
    meta = ET.fromstring(files[bp.MODEL_SETTINGS])
    for o, (name, _) in zip(meta.findall("object"), bodies, strict=True):
        src = source["01_snap_rail-1" if name.startswith("01") else name]
        for key in sorted(set(one_plate.SETTINGS) | set(pin_plate.AXLE_SETTINGS)):
            if key in src.settings and isinstance(src.settings[key], str):
                bp.set_value(o, key, src.settings[key])
        if src.number == 1:
            bp.set_value(o, "brim_width", "3")
    files[bp.MODEL_SETTINGS] = ET.tostring(meta, encoding="utf-8", xml_declaration=True)
    dest = path / (TITLE + ".3mf")
    bp.archive(dest, files)
    (path / "layout.json").write_text(json.dumps({"groups": records}, indent=2) + "\n")
    loaded = check._read(dest)
    for name, obj in bodies:
        assert np.allclose(loaded[name].mesh.vertices, obj.vertices, atol=1e-5, rtol=0)
    return dest


def check_slice(project, folder, slicer):
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pin_plate._export(slicer, project, folder, Path(tmp))
    shutil.copyfile(project.parent / "layout.json", folder / "layout.json")
    cfg = json.loads((folder / "effective.json").read_text())
    assert cfg["print_sequence"] == "by object" and cfg["filament_type"] == ["PETG"]
    info = json.loads((folder / "result.json").read_text())
    (session,) = info["sliced_plates"]
    assert (
        not info["return_code"]
        and not session["warning_message"]
        and not session["filament_change_times"]
    )
    assert [o["name"][:2] for o in session["objects"]] == ["03", "04", "04", "01"]
    rows = list(base.paths(folder / "plate_1.gcode"))
    assert not any(p[1].startswith("Support") for p in rows)
    groups = []
    for x, y in [(61, 174), (61, 61), (182, 61), (182, 174)]:
        tracks = [p for p in rows if abs(p[3][0] - x) < 21 and abs(p[3][1] - y) < 21]
        groups.append(check._hull(tracks))
    gap = min(a.distance(b) for a, b in combinations(groups, 2))
    assert gap > float(cfg["extruder_clearance_max_radius"])
    pack = folder / "qa.gcode.3mf"
    with ZipFile(pack) as z:
        assert (
            z.testzip() is None
            and z.read("Metadata/plate_1.gcode")
            == (folder / "plate_1.gcode").read_bytes()
        )
    shutil.copyfile(pack, project.with_suffix(".gcode.3mf"))
    result = {
        "seconds": session["total_predication"],
        "grams": session["filaments"][0]["total_used_g"],
        "changes": 0,
        "support_g": 0,
        "gap_mm": gap,
        "project_sha256": sha256(project.read_bytes()).hexdigest(),
        "job_sha256": sha256(pack.read_bytes()).hexdigest(),
        "gcode_sha256": sha256((folder / "plate_1.gcode").read_bytes()).hexdigest(),
    }
    (project.parent / "verification.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )
    print(result)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--slicer", type=Path)
    ap.add_argument("--keep", type=Path)
    args = ap.parse_args()
    project = build()
    if args.slicer:
        with tempfile.TemporaryDirectory() as tmp:
            check_slice(project, args.keep or Path(tmp), args.slicer)
