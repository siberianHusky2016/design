"""Build the F07 horizontal PETG protector and inspect one offline A1 slice."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import trimesh

from design.components.printing import bambu

from .. import plates
from ..model import BLACK
from ..spring.paths import bands, paths
from . import cover as c

OUT = plates.DEFAULT / "sculpt" / "cover"
TITLE = "B4-F07-protector-black"
OBJECT = "13_protector-1"
STL = "13_protector_x1.stl"
PROJECT = TITLE + ".3mf"


def project(out):
    """Use the same single-filament setup as F01–F06 and the original cover speeds."""
    m = c.bed_mesh()
    m.apply_translation([0, 0, -m.bounds[0, 2]])
    m.export(out / STL)
    check = trimesh.load_mesh(out / STL)
    assert check.is_volume and check.body_count == 1 and check.is_watertight
    assert np.allclose(check.extents, [c.FREE, c.OD, c.OD / 2 + c.BED_FLAT])
    assert abs(check.volume - m.volume) < 0.001
    placed = [(OBJECT, check.apply_translation([128, 128, 0]))]
    cfg = plates.settings(plates.Plate("F07-protector", "black", ((13,),)))
    changes = {
        "wall_loops": "4",
        "bottom_shell_layers": "8",
        "top_shell_layers": "8",
        "sparse_infill_pattern": "rectilinear",
        "elefant_foot_compensation": "0.12",
        "outer_wall_speed": ["35"],
        "inner_wall_speed": ["45"],
        "bridge_speed": ["20"],
    }
    cfg.update(changes)
    edits = cfg["different_settings_to_system"]
    edits[0] = ";".join(sorted(set(edits[0].split(";")).union(changes)))
    project = out / PROJECT
    bambu.archive(
        project, bambu.project_files([(TITLE, BLACK, placed)], TITLE, profile=cfg)
    )
    plates.validate_archive(project, placed)
    return project


def inspect(d, plate):
    cfg = json.loads((d / "effective.json").read_text())
    expected = {
        "printer_settings_id": "Bambu Lab A1 0.4 nozzle",
        "nozzle_diameter": ["0.4"],
        "filament_type": ["PETG"],
        "extruder_colour": [BLACK],
        "curr_bed_type": "Textured PEI Plate",
        "layer_height": "0.2",
        "brim_type": "no_brim",
        "enable_support": "0",
        "enable_arc_fitting": "0",
        "wall_loops": "4",
        "bridge_speed": ["20"],
        "wall_generator": "arachne",
    }
    for k, value in expected.items():
        assert cfg[k] == value, (k, cfg[k], value)
    [obj] = plate["objects"]
    [filament] = plate["filaments"]
    assert not plate["warning_message"] and obj["name"] == OBJECT
    assert not plate["filament_change_times"] and obj["triangle_count"] == len(
        c.bed_mesh().faces
    )
    seg = paths(d)
    modes = sorted({s[-1] for s in seg})
    assert not set(modes) & {
        "Sparse infill",
        "Support",
        "Support interface",
        "Brim",
        "Skirt",
    }
    # Project every full-width extrusion segment onto a plane normal to the bore.
    # The closest corner of each rectangle bounds its clearance to the central cable envelope.
    _, y0, _, y1, top, height, width = np.array([s[:7] for s in seg]).T
    lateral = np.maximum(
        0, np.maximum(np.minimum(y0, y1), -np.maximum(y0, y1)) - width / 2
    )
    vertical = np.maximum(0, np.abs(top - height / 2 - c.BED_FLAT) - height / 2)
    clear = float(np.hypot(lateral, vertical).min())
    assert clear > c.cable_radius() + 0.25, clear
    outer = np.hypot(
        np.maximum(np.abs(y0), np.abs(y1)) + width / 2,
        np.abs(top - height / 2 - c.BED_FLAT) + height / 2,
    )
    extent = float(outer.max())
    assert extent < c.OD / 2 + 0.25
    with (d / "plate_1.gcode").open() as fp:
        next(fp)
        header = next(fp).strip()
    assert header.startswith("; BambuStudio ")
    points = []
    for x0, y0, x1, y1, z, h, w, _, _ in seg:
        n = max(1, int(np.ceil(np.hypot(x1 - x0, y1 - y0) / 0.08)))
        points.extend(
            (x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, z, h, w)
            for i in range(n + 1)
        )
    track = np.asarray(points)
    first = bands(track, 0.2)
    bridge = bands(track, c.BED_FLAT + c.ROOF + 0.2)
    assert len(first) == len(bridge) == c.TURNS + 1
    assert len(np.unique(top)) == round((c.BED_FLAT + c.OD / 2) / 0.2)
    # Measure the distance from the extrusion envelope to the helical slot center.
    x, y, z, h, w = track.T
    rise = z - h / 2 - c.BED_FLAT
    a = c.turns(np.arctan2(rise, y)) % 1
    pitch = c.BAND + c.GAP_FREE
    start = c.RIM + c.GAP_FREE / 2 + a * pitch
    turn = np.clip(np.rint((x + c.FREE / 2 - start) / pitch), 0, c.TURNS - 1)
    e = np.abs(x + c.FREE / 2 - start - turn * pitch) - w / 2
    margin = e - (1 + c.FLATTEN) * pitch / (2 * np.pi) * np.arcsin(
        np.hypot(w / 2, h / 2) / clear
    )
    assert margin.min() > 0.30, margin.min()
    return {
        "studio_version": header.split()[-1],
        "enveloping_diameter_mm": round(2 * extent, 4),
        "one_part": obj["name"],
        "estimate_seconds": round(plate["total_predication"], 2),
        "estimate_g": round(filament["total_used_g"], 3),
        "layers": len(np.unique(top)),
        "plate_warning": plate["warning_message"],
        "extrusion_features": modes,
        "first_layer_runs_at_center_mm": first,
        "roof_layer_runs_at_center_mm": bridge,
        "sampled_bore_clear_diameter_mm": round(2 * clear, 4),
        "gap_to_cable_envelope_mm": round(clear - c.cable_radius(), 4),
        "sampled_half_gap_to_slot_center_mm": round(float(margin.min()), 4),
    }, seg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument(
        "--slice-env", type=Path, help="Offline Bambu Studio runtime shell setup."
    )
    arg = parser.parse_args()
    out = arg.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    report = c.checks()
    path = project(out)
    report["sha256"] = {
        n: sha256((out / n).read_bytes()).hexdigest() for n in [PROJECT, STL]
    }
    if arg.slice_env:
        with TemporaryDirectory(dir=out) as tmp:
            d = Path(tmp)
            plate = plates.invoke(path, d, arg.slice_env.resolve())
            report["slice"], seg = inspect(d, plate)
        from .cover_guide import guide

        guide(out, report, seg)
    summary = json.dumps(report, indent=2)
    (out / "checks.json").write_text(summary + "\n")
    print(summary)
