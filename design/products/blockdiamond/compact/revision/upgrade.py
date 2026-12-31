"""Build just loop 02 from the latest Study 12 Grip project and matching STL.

Run the printing module first. Pass the same --slicer to check the one-part
plate, its support-free socket and the roof bridges in Bambu Studio.
"""

import argparse
import json
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
import shapely as sh
import trimesh as tm

from design.components.printing import bambu

from ... import plates
from ...fit import cam as stem
from . import body, checks, model, printing

OUT = model.OUT
PLATE = replace(
    printing.JOBS["grip"], name="Blue-03-S12-Loop-A1", rows=((2,),), support=False
)


def project():
    grip = json.loads((OUT / "jobs.json").read_text())["grip"]
    (loop,) = [obj for obj in grip["objects"] if obj["stl"].startswith("02_")]
    stl = OUT / "stl" / loop["stl"]
    assert sha256(stl.read_bytes()).hexdigest() == loop["source_sha256"]
    info = json.loads((OUT / "parts.json").read_text())[stl.name]
    mesh = tm.load_mesh(stl)
    assert mesh.is_volume and mesh.body_count == 1 and mesh.is_watertight
    assert len(mesh.faces) == loop["faces"] and info["qty"] == 1
    shape = body.loop().rotate(model.LOOP_BED)
    assert np.allclose(
        np.ptp(np.array(shape.bounding_box()).reshape(2, 3), axis=0),
        mesh.extents,
        atol=0.001,
    )
    assert abs(shape.volume() - mesh.volume) < 0.01, "Regenerate the Grip plate first"
    folder = OUT / "plates"
    source = folder / grip["file"]
    assert sha256(source.read_bytes()).hexdigest() == grip["sha256"]
    with ZipFile(source) as archive:
        profile = json.loads(archive.read(bambu.SETTINGS))

    # Match the actual grip profile, including the gap to its 3 mm brim.
    # The trigger uses supports on Grip. The loop prints alone without them.
    job = plates.generate(PLATE, {2: (stl, info, mesh)}, folder)
    path = folder / job["file"]
    with ZipFile(path) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    settings = ET.fromstring(files[bambu.MODEL_SETTINGS])
    (obj,) = settings.findall("object")
    assert bambu.values(obj)["enable_support"] == "0"
    # With Auto, Studio spans 12.9 mm along the collar. The saved angle
    # sends those strands across the short dimension of the aperture.
    bambu.set_value(obj, "bridge_angle", "180")
    files[bambu.MODEL_SETTINGS] = ET.tostring(
        settings, encoding="utf-8", xml_declaration=True
    )
    profile["enable_support"] = "0"
    files[bambu.SETTINGS] = json.dumps(profile, sort_keys=True, ensure_ascii=False)
    bambu.archive(path, files)
    job.update(sha256=sha256(path.read_bytes()).hexdigest(), material="PETG")
    assert job["objects"][0]["center"] == [128.0, 128.0]
    return job


def collar(paths, origin):
    """Gauge the extra free-running entry and its two narrow side walls."""
    x, y, z = origin
    margins, widths = [], []
    levels = np.unique(paths.z[paths.model])
    for bottom, top in zip(np.r_[0, levels[:-1]], levels, strict=True):
        chord = stem.slide() & sh.box(bottom - z, -5, top - z, 5)
        if chord.is_empty:
            continue
        span = chord.bounds[3]
        zone = sh.box(x - span, y - body.MOUTH + 0.65, x + span, y - body.CONTACT + 1)
        layer = paths.layer(top)
        margins.append(paths.clearance(zone, layer))
        if abs(top - z) > 0.45:
            continue
        lines = paths.q[
            layer & (np.maximum(paths.q[:, 1], paths.q[:, 3]) > y - body.CONTACT - 3)
        ]
        bead = sh.union_all(
            sh.buffer(sh.linestrings(lines[:, :4].reshape(-1, 2, 2)), lines[:, 4] / 2)
        )
        for side in (-1, 1):
            # The crimp window occupies the first 1.95 mm. Start behind
            # the rounded end of that window and test both thin side walls.
            for offset in (2.30, 2.45, 2.60, 3.0):
                line_y = y - body.CONTACT - offset
                gauge = sh.LineString(
                    [(x + side * 1.5, line_y), (x + side * 4.5, line_y)]
                )
                widths.append((bead & gauge).length)
    assert min(margins) > 0.10 and min(widths) > 0.40
    return {
        "collar_seating_length_mm": round(body.MOUTH - body.CONTACT, 4),
        "collar_clearance_mm": round(min(margins), 4),
        "minimum_sampled_collar_wall_mm": round(min(widths), 4),
        "wall_probes": len(widths),
    }


def bore(name, number):
    gap = checks.socket_paths(name, number)
    paths, (x, y, z), _, _ = checks.placed(name, number)
    # Longitudinal bridges along the full socket could sag into the rail.
    # Include off-center runs parallel to the bore. A centerline-only
    # check would miss these completely.
    q = paths.q
    roof = q[
        paths.bridge
        # Test the line itself. Diagonal fill behind the blind end crosses
        # the bore's bounding box while missing its actual footprint.
        & sh.intersects(
            paths.lines, sh.box(x - 3.3, y - body.TIP, x + 3.3, y - body.CONTACT)
        )
        & (q[:, 5] > z + 1.8)
        & (q[:, 5] < z + 2.45)
    ]
    assert len(roof) > 0 and np.max(abs(roof[:, 3] - roof[:, 1])) < 0.5
    transverse = roof[
        (np.minimum(roof[:, 0], roof[:, 2]) < x)
        & (np.maximum(roof[:, 0], roof[:, 2]) > x)
    ]
    assert np.any(transverse[:, 1] > y - body.MOUTH) and np.any(
        transverse[:, 1] < y - body.MOUTH
    )
    return {
        **collar(paths, (x, y, z)),
        "total_insertion_mm": round(body.TIP - body.CONTACT, 4),
        "glue_seat_depth_mm": round(body.TIP - body.MOUTH, 3),
        "minimum_socket_path_clearance_mm": gap,
        "transverse_roof_lines": len(transverse),
        "maximum_roof_line_axial_drift_mm": round(
            float(np.abs(roof[:, 3] - roof[:, 1]).max()), 4
        ),
        "scope": "Nominal bead envelopes only. Check for sag and test the joint by hand before gluing.",
    }


def inspect():
    checks.toolpaths.cache_clear()
    job, rows = checks.toolpaths("upgrade")
    assert any(feature == "Brim" for _, feature, *_ in rows)
    assert not job["supports"] and job["support_g"] == 0
    cfg = json.loads((OUT / "slices" / "upgrade" / "effective.json").read_text())
    assert cfg["brim_type"] == "outer_only" and float(cfg["brim_width"]) == PLATE.brim
    assert cfg["enable_support"] == "0" and len(cfg["filament_type"]) == 1
    assert cfg["filament_colour"] == [plates.COLORS["black"]]
    return bore("upgrade", 2)


def run(slicer):
    job = project()
    if slicer:
        job = printing.slice_job(slicer, "upgrade", job)
        job["checks"] = inspect()
        (OUT / "slices/upgrade/job.json").write_text(json.dumps(job, indent=2) + "\n")
    destination = OUT / "upgrade"
    destination.mkdir(exist_ok=True)
    path = destination / job["file"]
    copyfile(OUT / "plates" / path.name, path)
    assert sha256(path.read_bytes()).hexdigest() == job["sha256"]
    (destination / "job.json").write_text(json.dumps(job, indent=2) + "\n")
    print(path)
    return job


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--slicer", type=Path, help="Studio wrapper taking PROJECT and OUTPUT_DIR"
    )
    print(json.dumps(run(parser.parse_args().slicer), indent=2))
