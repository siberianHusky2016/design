"""Generate single-filament test socket and replacement loop projects for the A1."""

import argparse
import json
import shutil
import tempfile
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import trimesh as tm

from design.components.printing import bambu as bp

from .. import plates as base
from . import bolt_loop as b
from . import plates

JOBS = {
    "loop": base.Plate("Bolt-Blue-03-A1", "black", ((2, 20),), 0.10, 3, slow=True),
    "sample": base.Plate("Bolt-fit-A1", "black", ((22, 20, 23),), 0.10, 3, slow=True),
}


def run(name, env, keep):
    plan = JOBS[name]
    parts = {}
    for n in plan.rows[0]:
        (path,) = (b.OUT / "stl").glob(f"{n:02}_*.stl")
        m = tm.load_mesh(path)
        assert m.is_volume and m.is_watertight and m.body_count == 1
        parts[n] = (path, {"color": "black"}, m)
    job = base.generate(plan, parts, b.OUT)
    # Bridge across the heel pocket, with denser infill under the badge.
    project = b.OUT / job["file"]
    with ZipFile(project) as z:
        files = {k: z.read(k) for k in z.namelist()}
    meta = ET.fromstring(files[bp.MODEL_SETTINGS])
    holder = meta.find("object")
    assert bp.values(holder)["name"].startswith(("02_", "22_"))
    bp.set_value(holder, "sparse_infill_density", "35%")
    bp.set_value(holder, "bridge_angle", "45")
    files[bp.MODEL_SETTINGS] = ET.tostring(meta, encoding="utf-8", xml_declaration=True)
    bp.archive(project, files)
    job.update(
        material="PETG", source="blue", sha256=sha256(project.read_bytes()).hexdigest()
    )
    if env:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            info = base.invoke(b.OUT / job["file"], d, env)
            plates.controls(job, d)
            job.update(
                changes=info["filament_change_times"],
                startup_flush_s=info["feature_type_times"]["Flush"],
            )
            if keep:
                dest = keep / name
                dest.mkdir(parents=True, exist_ok=True)
                for f in ["plate_1.gcode", "effective.json", "result.json"]:
                    shutil.copyfile(d / f, dest / f)
    (b.OUT / "checks" / f"{name}.json").write_text(json.dumps(job, indent=2) + "\n")
    print(job["file"], job.get("seconds"), job.get("grams"), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--slice-env", type=Path)
    parser.add_argument("--keep", type=Path)
    args = parser.parse_args()
    for name in JOBS:
        run(name, args.slice_env.resolve() if args.slice_env else None, args.keep)
